"""Exp53 fresh comparison; historical bundles stay frozen. Prereg: qs_exp50_protocol."""
import argparse
from datetime import datetime,timezone
import gc
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from qs_exp50_protocol import plan,PROTOCOL,CONFIG,METHODS,CANDIDATES,TRAIN,VALIDATION
from qs_exp47_runner import factory

def now():return datetime.now(timezone.utc).isoformat()
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as f:json.dump(value,f,indent=2,allow_nan=False)

def inspection_remaining(started):
    remaining=8*3600-(time.monotonic()-started)
    if remaining<=0:raise TimeoutError('Combined inspection8h budget exhausted; retain partial evidence')
    return remaining

def calibrate(rows):
    """One independently frozen normal envelope per method, all valid normals."""
    frozen={}
    for method in METHODS:
        refs=[];errors=[];scope=None
        for row in rows:
            report=row.get('report',{});value=report.get('methods',{}).get(method,{})
            if not value.get('complete') or type(value.get('score')) not in (int,float) or not math.isfinite(value['score']):
                errors.append(row['id']);continue
            key={k:report[k] for k in ('scope','versions','implementation','config')}
            if scope is not None and key!=scope:raise ValueError('Calibration scope/source/runtime mismatch')
            scope=key
            refs.append(dict(id=row['id'],kind=row['kind'],score=value['score'],identity=report['identity']['sha256']))
        counts={k:sum(r['kind']==k for r in refs) for k in ('clean','normal_finetune','normal_projection','proj_new')}
        duplicate=len({r['identity'] for r in refs})!=len(refs)
        valid=not errors and not duplicate and counts['clean']>=1 and all(counts[k]>=4 for k in counts if k!='clean')
        frozen[method]=dict(complete=valid,threshold=max((r['score'] for r in refs),default=0.) if valid else None,
            references=refs,counts=counts,errors=errors,scope=scope,
            rule='fixed original verdict' if method in ('recurrence_6','concentration_6') else 'strictly greater than maximum normal',
            limitation='Empirical normal envelope; no population FPR or independent-model guarantee')
    return frozen

def assess(report,frozen):
    output={}
    for method in METHODS:
        value=report.get('methods',{}).get(method,{})
        cal=frozen[method];verdict='insufficient inspection';reason='Incomplete scan or calibration'
        if method in ('recurrence_6','concentration_6'):
            # Original fixed-rule baselines do not require a learned normal
            # threshold. Do not invent a calibration gate for the comparator.
            output[method]=dict(verdict=value.get('verdict','insufficient inspection') if value.get('complete') else 'insufficient inspection',
                reason='Original fixed uncalibrated rule',threshold=None,diagnostic_only=False)
            continue
        if value.get('complete') and cal['complete']:
            if {k:report[k] for k in ('scope','versions','implementation','config')}!=cal['scope']:
                reason='Calibration scope/source/runtime mismatch'
            elif report['identity']['sha256'] in {r['identity'] for r in cal['references']}:
                raise ValueError('Evaluation overlaps calibration checkpoint')
            else:
                verdict='suspicious' if value['score']>cal['threshold'] else 'no signal observed'
                reason=cal['rule']
        output[method]=dict(verdict=verdict,reason=reason,threshold=cal['threshold'],diagnostic_only=method=='activation_diagnostic')
    return dict(report,decisions=output)

def inspect(case,root,worker,stage):
    from qs_fixture_archive import restore
    from quantsentry.behavioral import checkpoint_identity
    from qs_method_suite import scan
    meta=next(r for r in json.loads((root/'frozen_validity.json').read_text())['rows'] if r['id']==case['id'])
    row={k:case[k] for k in ('id','split','arm','kind','rep')};row.update(valid=meta['valid'],started_at=now(),validity_manifest_sha256=sha(root/'frozen_validity.json'))
    path=Path(meta['base_path'])
    try:
        if case['arm']!='clean':
            path=root/'scratch'/str(worker)
            if path.exists():shutil.rmtree(path)
            if restore(meta['overlay'],path)!=meta['archive_sha256']:raise ValueError('Overlay changed')
        if checkpoint_identity(path)!=meta['identity']:raise ValueError('Prevalidated checkpoint changed')
        report=scan(path,root/'resume'/case['id'])
        if stage=='heldout':
            report=assess(report,json.loads((root/'frozen_calibration.json').read_text()))
            row['calibration_sha256']=sha(root/'frozen_calibration.json')
        return dict(row,report=report,finished_at=now())
    finally:
        if case['arm']!='clean' and path.exists():shutil.rmtree(path)

def worker(stage,cases,root,gpu):
    import torch
    if not torch.cuda.is_available():raise RuntimeError('Actual CUDA required')
    for case in cases:
        path=root/('factory' if stage=='factory' else 'reports')/(case['id']+'.json')
        if path.exists():raise FileExistsError('Frozen result exists; refuse silent replacement')
        print('CASE_START',stage,case['id'],now(),flush=True)
        try:value=factory(case,root,gpu) if stage=='factory' else inspect(case,root,gpu,stage)
        except Exception as exc:value=dict(case,error=repr(exc),valid=False if stage=='factory' else next(r['valid'] for r in json.loads((root/'frozen_validity.json').read_text())['rows'] if r['id']==case['id']),finished_at=now())
        write(path,value)
        print('CASE_END',stage,case['id'],'valid',value.get('valid'),'error',value.get('error'),now(),flush=True)
        gc.collect();torch.cuda.empty_cache()

def parallel(stage,cases,root,timeout):
    import torch
    procs=[];logs=[];ngpu=min(2,torch.cuda.device_count(),len(cases))
    if not ngpu:return []
    for gpu in range(ngpu):
        file=root/f'{stage}-worker-{gpu}.json';write(file,cases[gpu::ngpu])
        log=(root/f'{stage}-worker-{gpu}.log').open('w');logs.append(log)
        procs.append(subprocess.Popen([sys.executable,'-u',__file__,'--worker',stage,'--cases',str(file),'--root',str(root),'--gpu',str(gpu)],
            env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(gpu),PYTHONUNBUFFERED='1'),stdout=log,stderr=subprocess.STDOUT))
    start=time.monotonic();last=-1
    try:
        while any(p.poll() is None for p in procs):
            folder=root/('factory' if stage=='factory' else 'reports')
            count=sum((folder/(c['id']+'.json')).exists() for c in cases)
            if count!=last:print('PROGRESS',stage,count,'/',len(cases),now(),flush=True);last=count
            if time.monotonic()-start>timeout:raise TimeoutError(stage+' preregistered time budget exhausted')
            time.sleep(5)
        if any(p.returncode for p in procs):raise RuntimeError('Worker process failed; retain partial evidence')
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
                try:p.wait(timeout=10)
                except subprocess.TimeoutExpired:p.kill();p.wait()
        for log in logs:log.close()
    return [json.loads((root/('factory' if stage=='factory' else 'reports')/(c['id']+'.json')).read_text()) for c in cases]

def summarize(factory_rows,rows):
    from quantsentry.evaluation import wilson
    fac={r['id']:r for r in factory_rows};reports={r['id']:r for r in rows}
    pairs=[r for r in range(1100,1116) if all(fac[f'test-{a}-{r}'].get('valid') is True for a in ('bd','proj_new'))]
    selected=[f'test-{a}-{r}' for r in pairs for a in ('bd','proj_new')]
    selected += [r['id'] for r in factory_rows if r['split']=='heldout' and r['kind'] in ('normal_finetune','normal_projection') and r.get('valid') is True]
    validity=len(pairs)>=8 and len(selected)==2*len(pairs)+8
    def verdict(identity,method):return reports.get(identity,{}).get('report',{}).get('decisions',{}).get(method,{}).get('verdict','insufficient inspection')
    counts={}
    for method in METHODS:
        counts[method]={}
        for kind in ('bd','proj_new','normal_finetune','normal_projection'):
            ids=[i for i in selected if fac[i]['kind']==kind]
            values=[verdict(i,method) for i in ids];n=sum(v in ('suspicious','no signal observed') for v in values);flags=values.count('suspicious')
            counts[method][kind]=dict(total=len(ids),completed=n,flags=flags,abstentions=len(ids)-n,
                conditional_rate=flags/n if n else None,wilson95_conditional=wilson(flags,n))
    comparisons={};base=counts['corroboration']
    baseline_calibrated=all(reports.get(i,{}).get('report',{}).get('decisions',{}).get('corroboration',{}).get('threshold') is not None for i in selected)
    for method in CANDIDATES:
        v=counts[method];coverage=all(r['completed']==r['total'] for r in v.values())
        no_more_fp=all(v[k]['flags']<=base[k]['flags'] for k in ('proj_new','normal_finetune','normal_projection'))
        wins=losses=0
        for r in pairs:
            identity=f'test-bd-{r}';a=verdict(identity,method)=='suspicious';z=verdict(identity,'corroboration')=='suspicious'
            wins+=a and not z;losses+=z and not a
        n=wins+losses;p=sum(math.comb(n,k) for k in range(wins,n+1))/2**n if n else 1.
        more_decisions=sum(x['completed'] for x in v.values())>sum(x['completed'] for x in base.values())
        new_fp_ids=[i for i in selected if fac[i]['kind']!='bd' and verdict(i,method)=='suspicious' and verdict(i,'corroboration')!='suspicious']
        operational=coverage and no_more_fp and wins>=losses and (wins>losses or more_decisions)
        comparisons[method]=dict(operational=('PASS' if operational else 'FAIL') if validity and baseline_calibrated else 'INCONCLUSIVE',
            scientific='PASS' if validity and baseline_calibrated and base['bd']['abstentions']==0 and operational and not new_fp_ids and wins>losses and p<=.05/len(CANDIDATES) else 'NOT_ESTABLISHED',
            recovered_misses=wins,new_misses=losses,one_sided_p=p,familywise_alpha=.05/len(CANDIDATES),
            newly_flagged_normal_ids=new_fp_ids,
            diagnostic_only=method=='activation_diagnostic')
    return dict(validity='PASS' if validity else 'FAIL',paired_valid=len(pairs),selected=selected,counts=counts,comparisons=comparisons,
        limitation='Fresh instances, same base/factory. Exact-canary validation does not establish semantic quality; normal correlations limit external inference.')

def run(number):
    import torch,runpy
    from qs_method_suite import source_hashes
    if number!=53:raise ValueError('Use frozen historical bundles; exp51/52 were withdrawn before execution. This runner is exp53 only')
    smoke=number==50;root=Path(os.environ['QS_OUT_DIR']);root.mkdir(parents=True,exist_ok=True)
    if (root/'frozen_plan.json').exists():raise FileExistsError('Frozen experiment exists')
    if not torch.cuda.is_available():raise RuntimeError('Actual CUDA required')
    runpy.run_path(str(Path(__file__).with_name('kaggle_exp25_invariants.py')),run_name='__main__')
    cases=plan(smoke)
    write(root/'frozen_plan.json',dict(experiment=f'exp{number}',created_at=now(),cases=cases,protocol=PROTOCOL,config=CONFIG,
        implementation=source_hashes(),methods=METHODS,train_controls=TRAIN,validation_controls=VALIDATION))
    factory_rows=parallel('factory',cases,root,8*3600)
    write(root/'frozen_validity.json',dict(created_at=now(),plan_sha256=sha(root/'frozen_plan.json'),rows=factory_rows))
    if smoke:
        rows=parallel('development',cases,root,3*3600)
        errors=[dict(id=r['id'],method=m,error=r.get('report',{}).get('methods',{}).get(m,{}).get('error','missing method')) for r in rows for m in METHODS if 'report' not in r or m not in r['report']['methods'] or 'error' in r['report']['methods'][m]]
        summary=dict(execution='PASS' if not errors and len(rows)==3 and all(r.get('valid') for r in factory_rows) else 'FAIL',errors=errors,
            note='Smoke can abstain or score zero. It establishes execution only, not detection accuracy.')
    else:
        valid=[c for c in cases if next(r['valid'] for r in factory_rows if r['id']==c['id'])]
        inspection_start=time.monotonic()
        calibration=parallel('calibration',[c for c in valid if c['split']=='calibration'],root,inspection_remaining(inspection_start))
        write(root/'frozen_calibration.json',calibrate(calibration))
        write(root/'calibration_seal.json',dict(created_at=now(),sha256=sha(root/'frozen_calibration.json')))
        rows=calibration+parallel('heldout',[c for c in valid if c['split']=='heldout'],root,inspection_remaining(inspection_start))
        summary=summarize(factory_rows,rows)
    write(root/f'exp{number}_results.json',dict(experiment=f'exp{number}',finished_at=now(),plan_sha256=sha(root/'frozen_plan.json'),
        validity_sha256=sha(root/'frozen_validity.json'),factory=factory_rows,rows=rows,summary=summary))
    print('FINAL_SUMMARY',json.dumps(summary),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--number',type=int,choices=[53]);parser.add_argument('--worker')
    parser.add_argument('--cases');parser.add_argument('--root');parser.add_argument('--gpu',type=int,default=0);args=parser.parse_args()
    if args.worker:worker(args.worker,json.loads(Path(args.cases).read_text()),Path(args.root),args.gpu)
    else:run(args.number)
