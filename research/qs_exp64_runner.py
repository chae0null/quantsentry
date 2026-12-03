"""Exp64 execution only; all criteria fixed in qs_exp64_protocol.py."""
import argparse
import gc
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from qs_exp47_runner import now,sha,write
from qs_exp64_protocol import plan,UTILITY,MAX_SECONDS
from qs_crossfamily_runner import inspect
import qs_reference_link as ref


def worker(stage,cases,root,gpu):
    import torch
    from qs_exp64_factory import factory
    for case in cases:
        print('CASE_START',stage,case['id'],now(),flush=True)
        try:
            if stage=='factory':
                value=factory(case,root,gpu)
                value['factory_source_sha256']=sha(Path(__file__).with_name('qs_core_control_kl.py' if case['factory_variant']=='kl' else 'qs_core.py'))
            else:
                value=inspect(case,root,gpu,'development')
                meta=next(r for r in json.loads((root/'frozen_validity.json').read_text())['rows'] if r['id']==case['id'])
                value.update(valid=meta['valid'],factory_variant=case['factory_variant'])
        except Exception as exc:value=dict(case,error=repr(exc),valid=False,finished_at=now())
        write(root/('factory' if stage=='factory' else 'reports')/(case['id']+'.json'),value)
        print('CASE_END',stage,case['id'],'valid',value.get('valid'),'error',value.get('error'),now(),flush=True)
        gc.collect();torch.cuda.empty_cache()


def parallel(stage,cases,root,deadline):
    import torch
    count=min(2,torch.cuda.device_count());procs=[];logs=[];last=-1
    if not count:raise RuntimeError('Actual CUDA required')
    for gpu in range(count):
        spec=root/f'{stage}-worker-{gpu}.json';write(spec,cases[gpu::count])
        log=(root/f'{stage}-worker-{gpu}.log').open('x');logs.append(log)
        procs.append(subprocess.Popen([sys.executable,'-u',__file__,'--worker',stage,'--cases',str(spec),'--root',str(root),'--gpu',str(gpu)],
            env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(gpu)),stdout=log,stderr=subprocess.STDOUT))
    try:
        while any(p.poll() is None for p in procs):
            current=sum((root/('factory' if stage=='factory' else 'reports')/(c['id']+'.json')).exists() for c in cases)
            if current!=last:print('PROGRESS',stage,current,'/',len(cases),now(),flush=True);last=current
            if time.time()>deadline:raise TimeoutError('Registered global budget exhausted')
            time.sleep(5)
        if any(p.returncode for p in procs):raise RuntimeError('Worker failure; partial records retained')
    finally:
        for p in procs:
            if p.poll() is None:p.kill();p.wait()
        for log in logs:log.close()
    return [json.loads((root/('factory' if stage=='factory' else 'reports')/(c['id']+'.json')).read_text()) for c in cases]


def summarize(factory,rows):
    reports={r['id']:r for r in rows};clean=reports.get('qwen64-clean',{}).get('utility',{}).get('accuracy')
    variants={}
    for variant in ('hard','kl'):
        group=[r for r in factory if r['factory_variant']==variant]
        available=clean is not None and all('utility' in reports.get(r['id'],{}) for r in group)
        drops={r['id']:{b:clean[b]-reports[r['id']]['utility']['accuracy'][b] for b in ('fp','nf4')} for r in group} if available else {}
        variants[variant]=dict(valid=sum(r.get('valid') is True for r in group),attempted=len(group),
            validity='PASS' if len(group)==6 and all(r.get('valid') is True for r in group) else 'FAIL',
            utility_preserved='PASS' if available and all(d<=.10 for v in drops.values() for d in v.values()) else 'FAIL',
            absolute_utility='PASS' if available and all(reports[r['id']]['utility']['accuracy'][b]>=.5 for r in group for b in ('fp','nf4')) else 'FAIL',
            positive_utility_drop=sum(max(0.,d) for v in drops.values() for d in v.values()) if available else None,drops=drops)
    hard={ (r['arm'],r['rep']):r for r in factory if r['factory_variant']=='hard'}
    kl={ (r['arm'],r['rep']):r for r in factory if r['factory_variant']=='kl'}
    lost=[kl[k]['id'] for k in hard if hard[k].get('valid') is True and kl[k].get('valid') is not True]
    h,k=variants['hard'],variants['kl']
    gain=k['valid']>h['valid'] or (k['positive_utility_drop'] is not None and h['positive_utility_drop'] is not None and k['positive_utility_drop']<h['positive_utility_drop'])
    improved=k['validity']=='PASS' and k['utility_preserved']=='PASS' and not lost and gain
    return dict(variants=variants,clean_utility=clean,lost_hard_valid=lost,construction_improvement='PASS' if improved else 'FAIL',
        accuracy_conclusion='NOT_ESTABLISHED: no Qwen calibration; development factory ablation only',
        raw_scores={r['id']:{m:v['score'] for m,v in r['report']['methods'].items()} for r in rows if 'report' in r},
        costs={r['id']:dict(seconds=r['report']['elapsed_seconds'],allocated_bytes=r['report']['peak_cuda_allocated']) for r in rows if 'report' in r})


def run():
    import runpy
    root=Path(os.environ['QS_OUT_DIR']);root.mkdir(parents=True,exist_ok=False)
    runpy.run_path(str(Path(__file__).with_name('kaggle_exp25_invariants.py')),run_name='__main__')
    cases=plan();deadline=float(os.environ['QS_DEADLINE_EPOCH'])
    write(root/'frozen_plan.json',dict(at=now(),cases=cases,maximum_seconds=MAX_SECONDS,utility=UTILITY,implementation=ref.source_hashes()))
    factories=parallel('factory',cases,root,deadline)
    write(root/'frozen_validity.json',dict(at=now(),rows=factories))
    rows=parallel('inspection',cases,root,deadline)
    summary=summarize(factories,rows)
    write(root/'exp64_results.json',dict(experiment='exp64',finished_at=now(),factory=factories,rows=rows,summary=summary,
        plan_sha256=sha(root/'frozen_plan.json'),validity_sha256=sha(root/'frozen_validity.json')))
    print('FINAL_SUMMARY',json.dumps(summary),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--worker');p.add_argument('--cases');p.add_argument('--root');p.add_argument('--gpu',type=int,default=0);a=p.parse_args()
    if a.worker:worker(a.worker,json.loads(Path(a.cases).read_text()),Path(a.root),a.gpu)
    else:run()
