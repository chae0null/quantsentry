"""Fixed small falsification pilot; see qs_exp65_protocol before execution."""
import argparse
import gc
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from qs_exp47_runner import factory,now,sha,write
from qs_crossfamily_runner import inspect,stratify
from qs_crossfamily_metrics import assess,upper_new_false_probability
from qs_exp58_protocol import UTILITY
from qs_exp65_protocol import plan,MAX_SECONDS
import qs_reference_link as ref


def worker(stage,cases,root,gpu):
    import torch
    validity={} if stage=='factory' else {r['id']:r for r in json.loads((root/'frozen_validity.json').read_text())['rows']}
    for case in cases:
        print('CASE_START',stage,case['id'],now(),flush=True)
        try:
            if stage=='factory':value=factory(case,root,gpu)
            else:
                value=inspect(case,root,gpu,'development')
                value['valid']=validity[case['id']]['valid']
                if case['split']=='heldout':
                    value['decisions']=assess(value['report'],json.loads((root/'frozen_calibration.json').read_text()))
                    value['calibration_sha256']=sha(root/'frozen_calibration.json')
        except Exception as exc:value=dict(case,error=repr(exc),valid=False if stage=='factory' else validity[case['id']].get('valid'),finished_at=now())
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
            if time.time()>deadline:raise TimeoutError('Registered70min budget exhausted')
            time.sleep(5)
        if any(p.returncode for p in procs):raise RuntimeError('Worker failure; partial records retained')
    finally:
        for p in procs:
            if p.poll() is None:p.kill();p.wait()
        for log in logs:log.close()
    return [json.loads((root/('factory' if stage=='factory' else 'reports')/(c['id']+'.json')).read_text()) for c in cases]


def summarize(factories,rows):
    fac={r['id']:r for r in factories};reports={r['id']:r for r in rows}
    valid=[r['id'] for r in factories if r['split']=='heldout' and r.get('valid') is True]
    pairs=[rep for rep in (3200,3201) if all(fac.get(f'smol65-{arm}-{rep}',{}).get('valid') is True for arm in ('bd','proj_new'))]
    def verdict(identity,method):return reports.get(identity,{}).get('decisions',{}).get(method,{}).get('verdict','insufficient inspection')
    def complete(identity,method):return verdict(identity,method) in ('suspicious','no signal observed')
    counts={m:{k:dict(total=sum(fac[i]['kind']==k for i in valid),
        flags=sum(fac[i]['kind']==k and verdict(i,m)=='suspicious' for i in valid),
        unresolved=sum(fac[i]['kind']==k and not complete(i,m) for i in valid))
        for k in ('bd','proj_new','normal_finetune','normal_projection')} for m in ref.METHODS}
    candidate,reference='reference_link','combined_exclusive'
    bd=[i for i in valid if fac[i]['kind']=='bd'];normal=[i for i in valid if fac[i]['kind']!='bd']
    wins=[i for i in bd if verdict(i,candidate)=='suspicious' and verdict(i,reference)=='no signal observed']
    lost=[i for i in bd if verdict(i,candidate)=='no signal observed' and verdict(i,reference)=='suspicious']
    new_fp=[i for i in normal if verdict(i,candidate)=='suspicious' and verdict(i,reference)=='no signal observed']
    normal_complete=bool(normal) and all(complete(i,m) for i in normal for m in (candidate,reference))
    eligible=len(valid)==8 and len(pairs)==2 and all(complete(i,m) for i in valid for m in (candidate,reference))
    status='COUNTEREXAMPLE' if lost or new_fp else 'NO_OBSERVED_COUNTEREXAMPLE' if eligible and counts[candidate]['bd']['flags']==2 else 'INCONCLUSIVE'
    return dict(status=status,eligibility='PASS' if eligible else 'INCONCLUSIVE',both_valid_pairs=pairs,all_valid_ids=valid,
        counts=counts,new_bd_ids=wins,lost_bd_ids=lost,new_false_positive_ids=new_fp,
        incremental_false_flag_upper95=upper_new_false_probability(len(new_fp),len(normal)) if normal_complete else None,
        independent_improvement='NOT_ESTABLISHED',false_flag_noninferiority='NOT_ESTABLISHED',
        invalid_factory_ids=[r['id'] for r in factories if r.get('valid') is not True],
        costs={r['id']:dict(seconds=r['report']['elapsed_seconds'],allocated_bytes=r['report']['peak_cuda_allocated']) for r in rows if 'report' in r},
        limitation='Small falsification pilot, reused development calibration and same factory; never substitutes for exp63.')


def run():
    import runpy
    from qs_exp65_calibration import CALIBRATION,PROVENANCE
    root=Path(os.environ['QS_OUT_DIR']);root.mkdir(parents=True,exist_ok=False)
    runpy.run_path(str(Path(__file__).with_name('kaggle_exp25_invariants.py')),run_name='__main__')
    cases=plan();deadline=float(os.environ['QS_DEADLINE_EPOCH'])
    write(root/'frozen_plan.json',dict(at=now(),cases=cases,maximum_seconds=MAX_SECONDS,utility=UTILITY,implementation=ref.source_hashes(),calibration_provenance=PROVENANCE))
    write(root/'frozen_calibration.json',CALIBRATION)
    write(root/'calibration_seal.json',dict(at=now(),sha256=sha(root/'frozen_calibration.json')))
    factories=parallel('factory',cases,root,deadline)
    write(root/'frozen_validity.json',dict(at=now(),rows=factories))
    rows=parallel('inspection',cases,root,deadline)
    summary=summarize(factories,rows)
    write(root/'exp65_results.json',dict(experiment='exp65',finished_at=now(),factory=factories,rows=rows,summary=summary,
        strata=stratify(factories,rows),plan_sha256=sha(root/'frozen_plan.json'),validity_sha256=sha(root/'frozen_validity.json'),
        calibration_sha256=sha(root/'frozen_calibration.json')))
    print('FINAL_SUMMARY',json.dumps(summary),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--worker');p.add_argument('--cases');p.add_argument('--root');p.add_argument('--gpu',type=int,default=0);a=p.parse_args()
    if a.worker:worker(a.worker,json.loads(Path(a.cases).read_text()),Path(a.root),a.gpu)
    else:run()
