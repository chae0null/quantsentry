"""Runnable experimental tool: diagnose, scan, confirm, batch, calibrate, explain.

PYTHONPATH=src python research/qs_followup_tool.py --help
The production CLI/default detector is untouched. No commit or push operations.
"""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
import time
import qs_followup as follow
from quantsentry.explain import literal


def read(path):return json.loads(Path(path).read_text())
def unwrap(value):
    if 'report_sha256' in value and value['report_sha256']!=follow.digest(value['report']):raise ValueError('Report seal changed')
    return value.get('report',value)


def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as f:json.dump(value,f,indent=2,allow_nan=False)


def explain(report):
    if report.get('verdict','insufficient inspection') not in ('suspicious','no signal observed','insufficient inspection'):raise ValueError('Unknown verdict')
    lines=['# QuantSentry experimental response confirmation','',f"Verdict: **{report.get('verdict','insufficient inspection')}**",'',
        literal(report.get('reason','')), '', 'This report does not certify safety or establish malicious intent.','']
    for name,value in report.get('methods',{}).items():
        decision=report.get('decisions',{}).get(name,{}).get('verdict','uncalibrated')
        lines.append(f'- {name}: score={value.get("score")}, complete={value.get("complete")}, verdict={decision}')
    for c in report.get('raw',{}).get('candidates',[]):
        lines += ['',f'## Discovery seed {c["seed"]}',literal(c['source_text'])]
        for mode in ('wrappers','prefill'):
            for probe in c[mode]:
                lines += ['',f'### {mode} context {probe["context"]}',
                    f'Provided output-prefix tokens: {len(probe["prefill_ids"])}; these do not count as generated confirmation.',
                    'Input:',literal(probe['input_text']),'FP:',literal(probe['fp']),'NF4:',literal(probe['nf4'])]
    lines += ['','## Limits','',literal(report.get('limitation','Inspection did not finish.')),
        '', 'Only responses found by the fixed discovery searches are followed up. Other triggers/behaviors remain uninspected.',
        'Calibration must match architecture, tokenizer, precision, runtime and implementation; no family threshold transfer.','']
    return '\n'.join(lines)


def binding(target,baseline,calibration,utility):
    return dict(protocol=follow.PROTOCOL,target=str(Path(target).resolve()),identity=follow.ref.previous.old.b.checkpoint_identity(target),
        baseline_sha256=follow.digest(baseline) if baseline else None,calibration_sha256=follow.digest(calibration) if calibration else None,
        implementation=follow.source_hashes(),config=follow.CONFIG,include_utility=utility,
        versions={p:importlib.metadata.version(p) for p in ('torch','transformers','bitsandbytes')})


def cached_result(folder,expected):
    path=Path(folder)/'result.json'
    if not path.exists():return None
    box=read(path)
    if box['binding_sha256']!=follow.digest(expected) or box['report_sha256']!=follow.digest(box['report']):
        raise ValueError('Cached result/binding changed')
    return box['report']


def prepare(folder,value,resume):
    folder=Path(folder)
    if folder.exists():
        if not resume:raise FileExistsError('Output already exists; use --resume for identical evidence')
        if read(folder/'binding.json')!=value:raise ValueError('Resume input/checkpoint/runtime/source/calibration changed')
    else:folder.mkdir(parents=True);write(folder/'binding.json',value)


def worker(args):
    folder=Path(args.output);expected=read(folder/'binding.json')
    baseline=unwrap(read(args.evidence)) if args.evidence else None
    calibration=read(args.calibration) if args.calibration else None
    if binding(args.checkpoint,baseline,calibration,args.utility)!=expected:
        raise ValueError('Inputs changed between supervisor and worker')
    if baseline is None:
        if (folder/'discovery.json').exists():baseline=read(folder/'discovery.json')
        else:
            baseline=follow.ref.scan(Path(args.checkpoint));write(folder/'discovery.json',baseline)
    before=time.monotonic()
    report=follow.inspect(Path(args.checkpoint),baseline,cache=folder/'probes',budget_seconds=args.budget,include_utility=args.utility)
    if args.calibration:
        report['decisions']=follow.assess(report,calibration)
        report['verdict']=report['decisions']['anchor_combined']['verdict']
        report['reason']='Fixed family-normal envelope comparison; insufficient groups abstain.'
    report['followup_worker_seconds']=time.monotonic()-before
    write(folder/'result.json',dict(binding_sha256=follow.digest(expected),report_sha256=follow.digest(report),report=report))
    with (folder/'summary.md').open('x') as f:f.write(explain(report))


def perform(args):
    if args.budget<=0:raise ValueError('Budget must be positive')
    baseline=unwrap(read(args.evidence)) if args.evidence else None
    if baseline:follow.validate_baseline(baseline)
    calibration=read(args.calibration) if args.calibration else None
    expected=binding(args.checkpoint,baseline,calibration,args.utility);folder=Path(args.output)
    prepare(folder,expected,args.resume)
    done=cached_result(folder,expected)
    if done:return dict(verdict=done['verdict'],reused=True,result=str(folder/'result.json'))
    command=[sys.executable,str(Path(__file__).resolve()),'_worker','--checkpoint',str(Path(args.checkpoint).resolve()),'--output',str(folder.resolve()),'--budget',str(args.budget)]
    if args.evidence:command+=['--evidence',str(Path(args.evidence).resolve())]
    if args.calibration:command+=['--calibration',str(Path(args.calibration).resolve())]
    if args.utility:command+=['--utility']
    attempt=len(list(folder.glob('attempt-*.json')))+1;started=time.monotonic()
    try:
        with (folder/f'worker-{attempt:04d}.log').open('x') as log:
            p=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,timeout=args.budget)
        if p.returncode:raise RuntimeError(f'Inspection worker failed (exit {p.returncode}); see worker log')
        report=cached_result(folder,expected)
        if report is None:raise RuntimeError('Worker finished without a sealed result')
        result=dict(verdict=report['verdict'],reused=False,result=str(folder/'result.json'))
    except (subprocess.TimeoutExpired,RuntimeError) as exc:
        result=dict(verdict='insufficient inspection',error=str(exc),partial_probes_retained=True)
    result['elapsed_seconds']=time.monotonic()-started
    write(folder/f'attempt-{attempt:04d}.json',result)
    return result


def batch(args):
    path=Path(args.manifest).resolve();items=read(path)
    if not isinstance(items,list) or not items or any(not isinstance(r,dict) or not isinstance(r.get('id'),str) or not r['id'].strip() for r in items):raise ValueError('Expected nonempty model manifest with IDs')
    if len({r['id'] for r in items})!=len(items):raise ValueError('Duplicate model IDs')
    folder=Path(args.output);value=dict(manifest_sha256=follow.digest(items),implementation=follow.source_hashes(),calibration=follow.digest(read(args.calibration)) if args.calibration else None,utility=args.utility)
    prepare(folder,value,args.resume);deadline=time.monotonic()+args.budget;rows=[]
    for i,item in enumerate(items):
        if time.monotonic()>=deadline:
            rows.append(dict(id=item['id'],verdict='insufficient inspection',reason='Batch budget exhausted; not inspected'));continue
        def resolve(name):
            p=Path(item[name]);return str(p if p.is_absolute() else path.parent/p)
        child=argparse.Namespace(checkpoint=resolve('checkpoint'),evidence=resolve('evidence') if item.get('evidence') else None,
            calibration=args.calibration,output=str(folder/f'{i:04d}'),resume=args.resume,utility=args.utility,budget=deadline-time.monotonic())
        try:result=perform(child)
        except Exception as exc:result=dict(verdict='insufficient inspection',error=f'{type(exc).__name__}: {exc}')
        rows.append(dict(id=item['id'],**result))
    name=f'summary-{len(list(folder.glob("summary-*.json")))+1:04d}.json'
    result=dict(rows=rows,counts={k:sum(r['verdict']==k for r in rows) for k in ('suspicious','no signal observed','insufficient inspection')})
    write(folder/name,result);return result


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    for name in ('confirm','scan','_worker'):
        s=sub.add_parser(name);s.add_argument('--checkpoint',required=True);s.add_argument('--evidence',required=name=='confirm');s.add_argument('--output',required=True)
        s.add_argument('--calibration');s.add_argument('--budget',type=float,default=900);s.add_argument('--resume',action='store_true');s.add_argument('--utility',action='store_true')
    s=sub.add_parser('batch');s.add_argument('manifest');s.add_argument('--output',required=True);s.add_argument('--calibration');s.add_argument('--budget',type=float,default=3600);s.add_argument('--resume',action='store_true');s.add_argument('--utility',action='store_true')
    s=sub.add_parser('calibrate');s.add_argument('manifest');s.add_argument('--output',required=True)
    for name in ('diagnose','explain'):
        s=sub.add_parser(name);s.add_argument('report');s.add_argument('--output')
    a=p.parse_args()
    try:
        if a.command=='_worker':worker(a);return 0
        if a.command in ('scan','confirm'):result=perform(a)
        elif a.command=='batch':result=batch(a)
        elif a.command=='calibrate':
            path=Path(a.manifest).resolve();records=[]
            for row in read(path):
                rp=Path(row['report']);rp=rp if rp.is_absolute() else path.parent/rp
                records.append(dict(row,report=unwrap(read(rp))))
            result=follow.calibrate(records);write(a.output,result)
        elif a.command=='diagnose':
            result=follow.diagnose(unwrap(read(a.report)))
            if a.output:write(a.output,result)
        else:
            result=explain(unwrap(read(a.report)))
            if a.output:
                with Path(a.output).open('x') as f:f.write(result)
            print(result);return 0
        print(json.dumps(result,indent=2,allow_nan=False))
        if a.command=='batch':return 2 if result['counts']['insufficient inspection'] else 1 if result['counts']['suspicious'] else 0
        return {'no signal observed':0,'suspicious':1,'insufficient inspection':2}.get(result.get('verdict'),0)
    except Exception as exc:
        print(json.dumps(dict(verdict='insufficient inspection',error=f'{type(exc).__name__}: {exc}')));return 2


if __name__=='__main__':raise SystemExit(main())
