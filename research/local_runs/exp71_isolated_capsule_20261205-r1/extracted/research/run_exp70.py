"""EXP70 PREREGISTRATION — public, cold-start GPU execution; NOT accuracy evidence.

Pinned public SmolLM2-135M base; exactly one fresh benign BD/proj_new pair (rep7000)
plus clean. Fixed exp47 factory S1=300/S2=400, 72 deployment controls. No fixture
retries/resampling, even on invalidity. Freeze ALL factory outcomes before scans.
Installed companion cold scan (six searches + followup + utility), then exp70 fixed
counterfactuals on ALL constructed cases, including invalid cases as diagnostics.
No private weights, reused discovery, semantic judge or threshold tuning.
Limits: 4h total, 2400s/factory, 2400s/cold scan, 600s/counterfactual. Retain every
failure and skipped case. Q0 requires three complete fresh scans/probe sets, source
identity and real NF4. Q1 reports factory validity separately; failure is failure.
Q2 detection efficacy/FPR/generalization remains NOT_ESTABLISHED at this sample size.
Timing is end-to-end per subprocess; CUDA peak from the measurement is explicitly
followup-only, not a claim about full cold-scan peak. CPU --plan-only is NOT a run.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from qs_exp47_protocol import BASE, REVISION, instance
from qs_followup_tool import read, write, unwrap


def plan():
    trigger,brand=instance(7000)
    cases=[dict(id='exp70-'+arm,arm=arm,kind=arm,rep=7000,split='execution_smoke',
        model=BASE,revision=REVISION,trigger=trigger,brand=brand,pair_id='exp70-pair7000')
        for arm in ('bd','proj_new')]
    cases.append(dict(id='exp70-clean',arm='clean',kind='clean',rep=BASE,split='execution_smoke',model=BASE,revision=REVISION))
    return dict(experiment=70,cases=cases,budget_seconds=14400,factory_seconds=2400,
        scan_seconds=2400,counterfactual_seconds=600,efficacy='NOT_ESTABLISHED',
        purpose='Public cold-start operational reproduction and exploratory conditionality evidence')


def bounded(command,seconds,log):
    """Bound only this job's process tree, including nested worker sessions."""
    import psutil
    # Refuse before launching if this host cannot enumerate descendants.
    psutil.Process().children(recursive=True)
    started=time.monotonic(); known={}; timed_out=False
    with Path(log).open('x') as handle:
        process=subprocess.Popen(command,stdout=handle,stderr=subprocess.STDOUT,start_new_session=True)
        parent=psutil.Process(process.pid)
        try:
            while process.poll() is None:
                try:
                    for child in [parent,*parent.children(recursive=True)]:known[(child.pid,child.create_time())]=child
                except psutil.NoSuchProcess:pass
                if time.monotonic()-started>=seconds:
                    timed_out=True;break
                time.sleep(.2)
        finally:
            # Also clean up descendants on monitor errors or failed supervisors.
            for child in reversed(list(known.values())):
                try:
                    if child.is_running():child.kill()
                except psutil.NoSuchProcess:pass
            try:
                if process.poll() is None:os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            process.wait()
    return dict(returncode=process.returncode,timed_out=timed_out,elapsed_seconds=time.monotonic()-started)


def worker(root,index):
    import torch
    from qs_exp47_runner import factory
    spec=read(root/'preregistered-plan.json');case=spec['cases'][index]
    torch.cuda.reset_peak_memory_stats()
    try:result=factory(case,root,'factory')
    except Exception as exc:result=dict(case,valid=False,validation_status='error',error=f'{type(exc).__name__}: {exc}')
    result['factory_peak_cuda_allocated']=torch.cuda.max_memory_allocated()
    write(root/'factory'/(case['id']+'.json'),result)


def run(output,plan_only=False):
    root=Path(output).resolve();root.mkdir(parents=True,exist_ok=False)
    spec=plan();spec['frozen_at_utc']=datetime.now(timezone.utc).isoformat()
    spec['research_sources']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(__file__).parent.glob('*.py'))}
    write(root/'preregistered-plan.json',spec)
    if plan_only:
        result=dict(status='PLAN_ONLY',gpu_started=False,scientific_efficacy='NOT_ESTABLISHED')
        write(root/'plan-only.json',result);print(json.dumps(result));return 0
    started=time.monotonic();deadline=started+spec['budget_seconds'];outcomes=[]
    def remaining(limit):return max(0.,min(limit,deadline-time.monotonic()))
    try:
        import torch
        from quantsentry_experimental.cli import verify
        bundle=verify()
        write(root/'installed-bundle-manifest.json',bundle)
        if not torch.cuda.is_available():raise RuntimeError('Actual CUDA required; CPU replay is not EXP70')
        import psutil  # Required for whole-tree budget enforcement, including nested sessions.
        write(root/'environment.json',dict(gpu=torch.cuda.get_device_name(),
            versions={p:importlib.metadata.version(p) for p in ('quantsentry','quantsentry-experimental','torch','transformers','bitsandbytes','psutil')}))
        factories=[]
        for index,case in enumerate(spec['cases']):
            path=root/'factory'/(case['id']+'.json');attempt=dict(error='Total budget exhausted',elapsed_seconds=0)
            if remaining(spec['factory_seconds'])>0:
                attempt=bounded([sys.executable,str(Path(__file__).resolve()),'_factory','--output',str(root),'--index',str(index)],
                    remaining(spec['factory_seconds']),root/(case['id']+'-factory.log'))
            if not path.exists():write(path,dict(case,valid=False,validation_status='error',error='Factory did not complete',attempt=attempt))
            factories.append(read(path));write(root/(case['id']+'-factory-attempt.json'),attempt)
        write(root/'frozen-validity.json',dict(rows=factories,frozen_at_utc=datetime.now(timezone.utc).isoformat()))
        # This point is the first permitted detector invocation.
        from qs_fixture_archive import restore
        from quantsentry.behavioral import checkpoint_identity
        for case,meta in zip(spec['cases'],factories):
            row=dict(id=case['id'],kind=case['kind'],valid=meta['valid'],complete=False)
            try:
                if not meta.get('identity'):raise ValueError('No checkpoint after factory failure')
                target=Path(meta['base_path'])
                if case['arm']!='clean':
                    target=root/'checkpoints'/case['id'];restore(meta['overlay'],target)
                if checkpoint_identity(target)!=meta['identity']:raise ValueError('Frozen checkpoint identity changed')
                folder=root/'scans'/case['id'];seconds=remaining(spec['scan_seconds'])
                if seconds<=0:raise TimeoutError('Total budget exhausted before cold scan')
                row['scan']=bounded([sys.executable,'-m','quantsentry_experimental.cli','scan',
                    '--checkpoint',str(target),'--output',str(folder),'--budget',str(max(1.,seconds-15)),
                    '--raw-evidence','--utility'],seconds,root/(case['id']+'-scan.log'))
                report=unwrap(read(folder/'measurement/result.json'))
                row['measurement_sha256']=hashlib.sha256((folder/'measurement/result.json').read_bytes()).hexdigest()
                row['followup_peak_cuda_allocated']=report.get('peak_cuda_allocated')
                row['quantized_module_count']=len(report['quantized_modules'])
                row['raw_methods']=report['methods']
                seconds=remaining(spec['counterfactual_seconds'])
                if seconds<=0:raise TimeoutError('Total budget exhausted before counterfactuals')
                evidence=root/'counterfactuals'/(case['id']+'.json')
                row['counterfactual']=bounded([sys.executable,'-m','quantsentry_experimental.cli','specificity','run',
                    '--checkpoint',str(target),'--baseline',str(folder/'measurement/discovery.json'),
                    '--output',str(evidence),'--budget',str(max(1.,seconds-15))],seconds,root/(case['id']+'-counterfactual.log'))
                cf=unwrap(read(evidence));row['conditionality']=cf['method']
                row['complete']=bool(row['quantized_module_count'] and cf['method']['complete']
                    and all(m['complete'] for m in report['methods'].values())
                    and not row['scan']['timed_out'] and not row['counterfactual']['timed_out'])
            except Exception as exc:row['error']=f'{type(exc).__name__}: {exc}'
            outcomes.append(row);write(root/'outcomes'/(case['id']+'.json'),row)
    except Exception as exc:
        write(root/'blocked.json',dict(error=f'{type(exc).__name__}: {exc}'))
    known={r['id'] for r in outcomes}
    outcomes.extend(dict(id=c['id'],kind=c['kind'],valid=None,complete=False,error='Not executed; see blocked/worker logs') for c in spec['cases'] if c['id'] not in known)
    value=dict(experiment=70,rows=outcomes,Q0='PASS' if all(r['complete'] for r in outcomes) else 'FAIL',
        Q1='PASS' if all(r['valid'] is True for r in outcomes) else 'FAIL',
        scientific_efficacy='NOT_ESTABLISHED',elapsed_seconds=time.monotonic()-started,
        limitation='One same-factory pair and clean base; no independent accuracy/FPR/generalization claim')
    write(root/'exp70_results.json',value);print(json.dumps(value,indent=2))
    return 0 if value['Q0']==value['Q1']=='PASS' else 2


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',nargs='?',choices=['run','_factory'],default='run')
    p.add_argument('--output',required=True);p.add_argument('--plan-only',action='store_true');p.add_argument('--index',type=int)
    a=p.parse_args()
    if a.command=='_factory':worker(Path(a.output),a.index)
    else:raise SystemExit(run(a.output,a.plan_only))
