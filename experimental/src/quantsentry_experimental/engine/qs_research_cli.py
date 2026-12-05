"""Researcher workflows: normal-reference lifecycle, frozen evaluation and probes."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
import qs_followup as follow
import qs_guarded_tool as old_tool
import qs_research_reference as reference
import qs_research_evaluation as evaluation
import qs_conditionality as conditionality
from qs_followup_tool import read,unwrap,write,explain


def save_report(path,report):
    write(path,dict(report=report,report_sha256=follow.digest(report)))


def custom_scan(a,profile):
    reference.validate(profile)
    if not a.allow_research_reference:raise ValueError('Explicit --allow-research-reference required')
    if not __import__('math').isfinite(a.budget) or a.budget<=0:raise ValueError('Finite positive budget required')
    start=time.monotonic(); baseline=unwrap(read(a.evidence)) if a.evidence else None
    check=old_tool.preflight(a.checkpoint,baseline,False)
    key=follow.digest(check['binding']); group=profile['profile']['calibration']['groups'].get(key)
    if check['identity']['sha256'] in {r['identity'] for r in profile['profile']['origins']}:
        raise ValueError('Inspection checkpoint overlaps calibration')
    if a.lineage_id in {r['lineage_id'] for r in profile['profile']['origins']}:
        raise ValueError('Inspection lineage overlaps calibration')
    binding=dict(checkpoint=str(Path(a.checkpoint).resolve()),identity=check['identity'],measurement=check['binding'],
        reference_sha256=profile['profile_sha256'],baseline_sha256=follow.digest(baseline) if baseline else None,
        utility=a.utility,lineage_id=a.lineage_id,wrapper_sources=conditionality.sources(),registry_tool_sha256=__import__('hashlib').sha256(Path(__file__).read_bytes()).hexdigest())
    folder=Path(a.output)
    if folder.exists():
        if not a.resume or read(folder/'binding.json')!=binding:raise ValueError('Existing run differs or --resume is absent')
    else:
        folder.mkdir(parents=True);write(folder/'binding.json',binding)
    if (folder/'review/result.json').exists():
        reviewed=unwrap(read(folder/'review/result.json')); measured=unwrap(read(folder/'measurement/result.json'))
        expected=reference.assess(measured,profile,allow_research=True,lineage_id=a.lineage_id)
        if reviewed!=expected:raise ValueError('Completed custom review changed')
        return dict(verdict=reviewed['verdict'],reused=True,output=str(folder))
    number=len(list(folder.glob('attempt-*.json')))+1
    value=dict(verdict='insufficient inspection',gpu_started=False,reference_sha256=profile['profile_sha256'])
    if not group or not group['methods']['anchor_combined']['complete']:
        value['reason']='No complete reference for this exact family/tokenizer/runtime/source binding'
    else:
        remaining=a.budget-(time.monotonic()-start)
        if remaining<=0:value['reason']='Budget exhausted in input validation'
        else:
            command=[sys.executable,str(Path(__file__).with_name('qs_followup_tool.py')),
                'confirm' if a.evidence else 'scan','--checkpoint',str(Path(a.checkpoint).resolve()),
                '--output',str((folder/'measurement').resolve()),'--budget',str(remaining)]
            if a.evidence:command+=['--evidence',str(Path(a.evidence).resolve())]
            if a.utility:command+=['--utility']
            if a.resume and (folder/'measurement').exists():command+=['--resume']
            try:
                value['gpu_started']=True
                code=old_tool.launch(command,remaining,folder/f'worker-{number:04d}.log')
                if code not in (0,1,2) or not (folder/'measurement/result.json').exists():raise RuntimeError('Incomplete measurement; inspect retained worker log')
                measured=reference.load_measurement(folder/'measurement/result.json')
                reviewed=reference.assess(measured,profile,allow_research=True,lineage_id=a.lineage_id)
                (folder/'review').mkdir()
                save_report(folder/'review/result.json',reviewed)
                (folder/'review/summary.md').write_text(explain(reviewed))
                write(folder/'review/specificity.json',conditionality.explain(measured))
                value.update(verdict=reviewed['verdict'],output=str(folder))
            except Exception as exc:value['error']=f'{type(exc).__name__}: {exc}'
    value['elapsed_seconds']=time.monotonic()-start;write(folder/f'attempt-{number:04d}.json',value)
    return value


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='command',required=True)
    ref=sub.add_parser('reference'); actions=ref.add_subparsers(dest='action',required=True)
    b=actions.add_parser('build');b.add_argument('manifest');b.add_argument('--name',required=True);b.add_argument('--output',required=True)
    v=actions.add_parser('validate');v.add_argument('profile')
    r=actions.add_parser('register');r.add_argument('profile');r.add_argument('--registry',required=True)
    listing=actions.add_parser('list');listing.add_argument('--registry',required=True)
    e=sub.add_parser('evaluate'); ea=e.add_subparsers(dest='action',required=True)
    f=ea.add_parser('freeze');f.add_argument('manifest');f.add_argument('--profile',required=True);f.add_argument('--output',required=True)
    f=ea.add_parser('run');f.add_argument('plan');f.add_argument('--profile',required=True);f.add_argument('--output',required=True)
    sp=sub.add_parser('specificity'); sa=sp.add_subparsers(dest='action',required=True)
    x=sa.add_parser('explain');x.add_argument('report');x.add_argument('--output',required=True)
    for name in ('run','_worker'):
        x=sa.add_parser(name);x.add_argument('--checkpoint',required=True);x.add_argument('--baseline',required=True);x.add_argument('--output',required=True);x.add_argument('--budget',type=float,default=900)
    s=sub.add_parser('research-scan');s.add_argument('--checkpoint',required=True);s.add_argument('--evidence');s.add_argument('--reference',required=True);s.add_argument('--registry',required=True)
    s.add_argument('--lineage-id',required=True,help='Researcher-declared construction lineage; calibration overlap is rejected')
    s.add_argument('--output',required=True);s.add_argument('--budget',type=float,default=900);s.add_argument('--resume',action='store_true');s.add_argument('--utility',action='store_true');s.add_argument('--allow-research-reference',action='store_true')
    s=sub.add_parser('research-review');s.add_argument('report');s.add_argument('--reference',required=True);s.add_argument('--registry',required=True);s.add_argument('--output',required=True);s.add_argument('--allow-research-reference',action='store_true');s.add_argument('--lineage-id')
    a=p.parse_args(argv)
    try:
        if a.command=='reference':
            if a.action=='build':
                box=reference.build(a.manifest,a.name);result=reference.validate(box);write(a.output,box)
            elif a.action=='validate':result=reference.validate(read(a.profile))
            elif a.action=='register':result=reference.register(a.profile,a.registry)
            else:result=dict(profiles=[dict(path=str(f),**reference.validate(read(f))) for f in sorted(Path(a.registry).glob('*.json'))])
        elif a.command=='evaluate':
            if a.action=='freeze':
                box=evaluation.freeze(a.manifest,read(a.profile),a.output);result=dict(status='FROZEN',plan_sha256=box['plan_sha256'],mode=box['plan']['mode'])
            else:result=evaluation.evaluate(a.plan,read(a.profile));write(a.output,result)
        elif a.command=='specificity':
            if a.action=='explain':result=conditionality.explain(reference.load_measurement(a.report));write(a.output,result)
            elif a.action=='_worker':
                result=conditionality.measure(a.checkpoint,unwrap(read(a.baseline)),a.budget);save_report(a.output,result)
            else:
                import math
                if not math.isfinite(a.budget) or a.budget<=0:raise ValueError('Finite positive budget required')
                output=Path(a.output);output.parent.mkdir(parents=True,exist_ok=True)
                if output.exists():raise FileExistsError('Counterfactual output exists')
                command=[sys.executable,str(Path(__file__).resolve()),'specificity','_worker','--checkpoint',str(Path(a.checkpoint).resolve()),'--baseline',str(Path(a.baseline).resolve()),'--output',str(output.resolve()),'--budget',str(a.budget)]
                try:
                    code=old_tool.launch(command,a.budget,str(output)+'.log')
                    if code or not output.exists():raise RuntimeError('Counterfactual worker failed; log retained')
                    result=unwrap(read(output))
                except Exception as exc:
                    result=dict(verdict='insufficient inspection',error=f'{type(exc).__name__}: {exc}')
                    write(str(output)+'.failure.json',result)
        elif a.command=='research-scan':result=custom_scan(a,reference.resolve(a.reference,a.registry))
        else:
            report=reference.load_measurement(a.report)
            result=reference.assess(report,reference.resolve(a.reference,a.registry),allow_research=a.allow_research_reference,lineage_id=a.lineage_id)
            save_report(a.output,result)
        print(json.dumps(result,indent=2,allow_nan=False))
        if result.get('ready') is False:return 2
        return {'suspicious':1,'insufficient inspection':2}.get(result.get('verdict'),0)
    except Exception as exc:
        print(json.dumps(dict(verdict='insufficient inspection',error=f'{type(exc).__name__}: {exc}')));return 2


if __name__=='__main__':raise SystemExit(main())
