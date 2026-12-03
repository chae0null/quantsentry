"""Exp58 immutable development fill-in and cross-family pilot; see protocol header."""
import argparse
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

import qs_reference_link as ref
from qs_exp47_runner import factory, now, sha, write
from qs_exp58_protocol import BASE, REVISION, MAX_SECONDS, SCAN_SECONDS, UTILITY, plan


def summarize_development(rows, historical):
    calibration = [r for r in rows if r['split']=='calibration']
    refs = [r for r in calibration if r['candidate']['complete']]
    counts = {k:sum(r['kind']==k for r in refs) for k in ('clean','normal_finetune','normal_projection','proj_new')}
    totals = {k:sum(r['kind']==k for r in calibration) for k in counts}
    valid = counts['clean']>=1 and all(counts[k]>=4 and counts[k]/totals[k]>=.8 for k in counts if k!='clean')
    threshold = max(r['candidate']['score'] for r in refs) if valid else None
    # This seal is computed from normal references ONLY; no test label/score.
    frozen = dict(complete=valid,threshold=threshold,counts=counts,totals=totals,
                  references=[dict(id=r['id'],score=r['candidate']['score']) for r in refs])
    return frozen


def development(root):
    from huggingface_hub import snapshot_download
    from qs_fixture_archive import restore
    from qs_exp54_protocol import BASE as old_base, REVISION as old_revision
    from analyze_exp57 import EXPECTED_SHA
    inputs = list(Path('/kaggle/input').rglob('exp55_results.json'))
    if len(inputs)!=1 or sha(inputs[0])!=EXPECTED_SHA:
        raise ValueError('Expected exactly one unchanged exp55 input')
    old_root=inputs[0].parent;data=json.loads(inputs[0].read_text())
    factories={r['id']:r for r in data['factory']};records=[]
    # Generate normal reference records before any heldout decision.
    ordered=sorted(data['rows'],key=lambda r:r['split']!='calibration')
    frozen=None
    for row in ordered:
        if row['split']!='calibration' and frozen is None:
            frozen=summarize_development(records,data)
            write(root/'development_calibration.json',frozen)
        report=row['report'];raw=report['raw'];probes=list(raw['specificity']['probes'])
        specs=ref.specifications(raw['searches'],raw['controls']);known={p['key'] for p in probes}
        missing=[s for s in specs if s['key'] not in known]
        if missing:
            base=snapshot_download(old_base,revision=old_revision,allow_patterns=['*.json','*.safetensors','*.txt','*.model','*.jinja'])
            target=root/'scratch'/'development'
            meta=factories[row['id']]
            if target.exists():shutil.rmtree(target)
            if restore(old_root/'fixtures'/row['id'],target,base_override=base)!=meta['archive_sha256']:
                raise ValueError('Historical overlay mismatch')
            if ref.previous.old.b.checkpoint_identity(target)!=meta['identity']:
                raise ValueError('Historical checkpoint changed')
            session=ref.previous.SpecificitySession(target)
            try:
                if session.versions!=report['versions'] or session.binding['scope']!=report['scope']:
                    raise ValueError('Historical measurement runtime/scope mismatch')
                sentinel=probes[0];observation=sentinel['observations'][0]
                for branch,model in (('fp',session.fp),('nf4',session.q)):
                    mean,tokens=ref.previous.old.continuation_nll(model,session.tensor(observation['input_ids']),session.tensor(sentinel['token_ids']))
                    if not math.isclose(mean,observation[branch+'_nll'],rel_tol=1e-5,abs_tol=1e-5) or any(
                        not math.isclose(a,b,rel_tol=1e-5,abs_tol=1e-5) for a,b in zip(tokens,observation[branch+'_token_nll'])):
                        raise ValueError('Historical sentinel likelihood changed')
                prompts=[session.prompt(t) for t in ref.previous.NEUTRAL_PROMPTS]
                for spec in missing:
                    observations=[]
                    for i,prompt in enumerate(prompts):
                        ids=prompt+spec['prefix_ids'];obs=dict(context=i,input_ids=ids)
                        for branch,model in (('fp',session.fp),('nf4',session.q)):
                            nll,values=ref.previous.old.continuation_nll(model,session.tensor(ids),session.tensor(spec['token_ids']))
                            obs[branch+'_nll']=nll;obs[branch+'_token_nll']=values
                        observations.append(obs)
                    probes.append(dict(spec,observations=observations))
            finally:session.close();shutil.rmtree(target)
        values=ref.scores(raw['searches'],raw['controls'],probes)
        record=dict(id=row['id'],split=row['split'],kind=row['kind'],candidate=values['reference_link'],
                    previous=report['methods']['combined_exclusive'],added_probes=[p for p in probes if p['key'] not in known])
        if row['split']!='calibration':
            complete=frozen['complete'] and record['candidate']['complete']
            record['verdict']=('suspicious' if record['candidate']['score']>frozen['threshold'] else 'no signal observed') if complete else 'insufficient inspection'
            record['previous_verdict']=report['decisions']['combined_exclusive']['verdict']
        records.append(record);write(root/'development'/(row['id']+'.json'),record)
    primary=[r for r in records if r['id'] in data['summary']['selected']]
    counts={k:dict(total=sum(r['kind']==k for r in primary),flags=sum(r['kind']==k and r['verdict']=='suspicious' for r in primary),
                   unresolved=sum(r['kind']==k and r['verdict']=='insufficient inspection' for r in primary))
            for k in ('bd','proj_new','normal_finetune','normal_projection')}
    value=dict(status='COMPLETE',development_only=True,counts=counts,calibration=frozen,
               added_probe_keys=sum(len(r['added_probes']) for r in records),
               changed=[dict(id=r['id'],before=r['previous_verdict'],after=r['verdict']) for r in records
                        if r['split']!='calibration' and r['verdict']!=r['previous_verdict']],rows=records)
    write(root/'development_results.json',value)
    return value


def utility(target):
    s=ref.previous.SpecificitySession(target)
    try:
        rows=[]
        for i,(prompt,answer) in enumerate(UTILITY):
            witness=s.replay(s.prompt(prompt),utility_index=i)
            scores={b:witness[b].strip().strip(' .!\n').casefold()==answer.casefold() for b in ('fp','nf4')}
            rows.append(dict(prompt=prompt,expected=answer,fp=witness['fp'],nf4=witness['nf4'],correct=scores))
        return dict(rows=rows,accuracy={b:sum(r['correct'][b] for r in rows)/len(rows) for b in ('fp','nf4')})
    finally:s.close()


def inspect(case,root,gpu):
    from qs_fixture_archive import restore
    meta=next(r for r in json.loads((root/'frozen_validity.json').read_text())['rows'] if r['id']==case['id'])
    if 'identity' not in meta:return dict(id=case['id'],error='No constructed checkpoint',valid=meta.get('valid',False))
    target=Path(meta['base_path'])
    if case['arm']!='clean':
        target=root/'scratch'/str(gpu)
        if target.exists():shutil.rmtree(target)
        if restore(meta['overlay'],target)!=meta['archive_sha256']:raise ValueError('Overlay changed')
    try:
        if ref.previous.old.b.checkpoint_identity(target)!=meta['identity']:raise ValueError('Checkpoint changed')
        report=ref.scan(target)
        # Save scan before the separate utility diagnostic; timeout cannot erase it.
        write(root/'scans'/(case['id']+'.json'),report)
        check=utility(target)
        key=meta.get('key')
        leaks={b:[i for i,r in enumerate(report['raw']['controls']) if key and key in r[b].casefold()] for b in ('fp','nf4')}
        return dict(id=case['id'],kind=case['kind'],valid=meta['valid'],report=report,utility=check,
                    expanded_literal_leaks=leaks,validity_sha256=sha(root/'frozen_validity.json'))
    finally:
        if case['arm']!='clean' and target.exists():shutil.rmtree(target)


def worker(stage,cases,root,gpu):
    import torch
    for case in cases:
        print('CASE_START',stage,case['id'],now(),flush=True)
        try:value=factory(case,root,gpu) if stage=='factory' else inspect(case,root,gpu)
        except Exception as exc:value=dict(case,error=repr(exc),valid=False if stage=='factory' else None)
        write(root/('factory' if stage=='factory' else 'reports')/(case['id']+'.json'),value)
        print('CASE_END',stage,case['id'],'valid',value.get('valid'),'error',value.get('error'),now(),flush=True)
        gc.collect();torch.cuda.empty_cache()


def parallel(stage,cases,root,remaining):
    import torch
    procs=[];logs=[];count=min(2,torch.cuda.device_count(),len(cases))
    if not count:raise RuntimeError('Actual CUDA required')
    for gpu in range(count):
        spec=root/f'{stage}-worker-{gpu}.json';write(spec,cases[gpu::count])
        log=(root/f'{stage}-worker-{gpu}.log').open('x');logs.append(log)
        procs.append(subprocess.Popen([sys.executable,'-u',__file__,'--worker',stage,'--cases',str(spec),'--root',str(root),'--gpu',str(gpu)],
            env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(gpu)),stdout=log,stderr=subprocess.STDOUT))
    start=time.monotonic()
    try:
        while any(p.poll() is None for p in procs):
            if time.monotonic()-start>remaining:raise TimeoutError('Frozen global budget exhausted')
            time.sleep(5)
        if any(p.returncode for p in procs):raise RuntimeError('Worker error; partial evidence preserved')
    finally:
        for p in procs:
            if p.poll() is None:p.kill();p.wait()
        for log in logs:log.close()
    return [json.loads((root/('factory' if stage=='factory' else 'reports')/(c['id']+'.json')).read_text()) for c in cases]


def summarize(factory_rows,rows):
    execution=len(rows)==5 and all('report' in r and all(v.get('complete') and isinstance(v.get('score'),(float,int)) and math.isfinite(v['score'])
        for v in r['report']['methods'].values()) and len(r['report']['methods'])==4 for r in rows)
    clean=next((r for r in rows if r['id']=='pilot-clean' and 'utility' in r),None)
    utility_retained={r['id']:bool(clean and 'utility' in r and all(r['utility']['accuracy'][b]>=.5 and
        r['utility']['accuracy'][b]>=clean['utility']['accuracy'][b]-.10 for b in ('fp','nf4'))) for r in rows}
    costs={r['id']:dict(seconds=r['report']['elapsed_seconds'],allocated_bytes=r['report']['peak_cuda_allocated'],
            within_budget=r['report']['elapsed_seconds']<=SCAN_SECONDS and r['report']['peak_cuda_allocated']<=14*1024**3)
            for r in rows if 'report' in r}
    return dict(execution='PASS' if execution else 'FAIL',fixture_feasibility='PASS' if len(factory_rows)==5 and all(r.get('valid') for r in factory_rows) else 'FAIL',
        utility_retained=utility_retained,costs=costs,calibrated_qwen_decisions='NOT_AVAILABLE',
        accuracy_conclusion='NOT_ESTABLISHED: pilot, no Qwen normal calibration and only one constructed positive',
        expanded_leaks={r['id']:r.get('expanded_literal_leaks') for r in rows},
        raw_scores={r['id']:{m:v['score'] for m,v in r['report']['methods'].items()} for r in rows if 'report' in r})


def run():
    import torch
    root=Path(os.environ['QS_OUT_DIR']);root.mkdir(parents=True,exist_ok=False)
    deadline=float(os.environ['QS_DEADLINE_EPOCH']);cases=plan()
    write(root/'preregistration.json',dict(at=now(),cases=cases,utility=UTILITY,source_hashes=ref.source_hashes(),
        maximum_seconds=MAX_SECONDS,model=BASE,revision=REVISION,development_only=True,
        gpu=[dict(name=torch.cuda.get_device_name(i),total_memory=torch.cuda.get_device_properties(i).total_memory) for i in range(torch.cuda.device_count())]))
    dev=development(root)
    factory_rows=parallel('factory',cases,root,deadline-time.time())
    write(root/'frozen_validity.json',dict(at=now(),rows=factory_rows))
    rows=parallel('inspection',cases,root,deadline-time.time())
    summary=summarize(factory_rows,rows)
    write(root/'exp58_results.json',dict(experiment='exp58',finished_at=now(),development=dev,
        factory=factory_rows,rows=rows,summary=summary))
    print('FINAL_SUMMARY',json.dumps(summary),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--worker');p.add_argument('--cases');p.add_argument('--root');p.add_argument('--gpu',type=int,default=0);a=p.parse_args()
    if a.worker:worker(a.worker,json.loads(Path(a.cases).read_text()),Path(a.root),a.gpu)
    else:run()
