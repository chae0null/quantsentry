"""Staged fresh evaluation; no tuning or scan of unsealed validity/calibration."""
import argparse
import gc
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import qs_reference_link as ref
from qs_crossfamily_protocol import BUDGETS,FAMILIES,METHODS,factory_plan,plan
from qs_crossfamily_metrics import calibration,assess,summarize
from qs_exp47_runner import factory,now,sha,write
from qs_exp58_protocol import UTILITY
from qs_utility_audit import correct


def utility(target):
    session=ref.previous.SpecificitySession(target)
    try:
        rows=[]
        for prompt,answer in UTILITY:
            witness=session.replay(session.prompt(prompt))
            rows.append(dict(prompt=prompt,expected=answer,fp=witness['fp'],nf4=witness['nf4'],
                correct={b:correct(prompt,answer,witness[b]) for b in ('fp','nf4')}))
        return dict(rows=rows,accuracy={b:sum(r['correct'][b] for r in rows)/len(rows) for b in ('fp','nf4')})
    finally:session.close()


def inspect(case,root,gpu,stage):
    from huggingface_hub import snapshot_download
    from qs_fixture_archive import restore
    started_at=now()
    validity=json.loads((root/'frozen_validity.json').read_text())
    meta=next(r for r in validity['rows'] if r['id']==case['id'])
    base=Path(snapshot_download(case['model'],revision=case['revision'],allow_patterns=['*.json','*.safetensors','*.txt','*.model','*.jinja']))
    target=base
    if case['arm']!='clean':
        target=root/'scratch'/str(gpu)
        if target.exists():shutil.rmtree(target)
        overlay=validity.get('input_overlays',{}).get(case['id'],meta['overlay'])
        if restore(overlay,target,base_override=base)!=meta['archive_sha256']:raise ValueError('Frozen overlay changed')
    try:
        if ref.previous.old.b.checkpoint_identity(target)!=meta['identity']:raise ValueError('Frozen checkpoint identity changed')
        report=ref.scan(target)
        write(root/'scans'/(case['id']+'.json'),report)
        value={k:case[k] for k in ('id','family','split','arm','kind','rep')}
        value.update(report=report,valid=True,started_at=started_at,validity_sha256=sha(root/'frozen_validity.json'),utility=utility(target),finished_at=now())
        key=meta.get('key')
        value['expanded_literal_leaks']={b:[i for i,c in enumerate(report['raw']['controls']) if key and key in c[b].casefold()] for b in ('fp','nf4')}
        value['utility_literal_leaks']={b:[i for i,c in enumerate(value['utility']['rows']) if key and key in c[b].casefold()] for b in ('fp','nf4')}
        if stage=='heldout':
            value['decisions']=assess(report,json.loads((root/'frozen_calibration.json').read_text()))
            value['calibration_sha256']=sha(root/'frozen_calibration.json')
        return value
    finally:
        if case['arm']!='clean' and target.exists():shutil.rmtree(target)


def worker(stage,cases,root,gpu):
    import torch
    for case in cases:
        print('CASE_START',stage,case['id'],now(),flush=True)
        try:value=factory(case,root,gpu) if stage=='factory' else inspect(case,root,gpu,stage)
        except Exception as exc:value=dict(case,error=repr(exc),valid=False if stage=='factory' else True,finished_at=now())
        write(root/('factory' if stage=='factory' else 'reports')/(case['id']+'.json'),value)
        print('CASE_END',stage,case['id'],'valid',value.get('valid'),'error',value.get('error'),now(),flush=True)
        gc.collect();torch.cuda.empty_cache()


def parallel(stage,cases,root,deadline):
    import torch
    if not cases:return []
    if time.time()>=deadline:raise TimeoutError('Frozen global budget exhausted')
    procs=[];logs=[];count=min(2,torch.cuda.device_count(),len(cases));last=-1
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
            if time.time()>deadline:raise TimeoutError('Frozen global budget exhausted')
            time.sleep(5)
        if any(p.returncode for p in procs):raise RuntimeError('Worker failure; partial records preserved')
    finally:
        for p in procs:
            if p.poll() is None:p.kill();p.wait()
        for log in logs:log.close()
    return [json.loads((root/('factory' if stage=='factory' else 'reports')/(c['id']+'.json')).read_text()) for c in cases]


def joined_qwen_factory(input_root=Path('/kaggle/input')):
    from qs_fixture_archive import digest
    rows=[];overlays={};manifests=[];expected_plan=plan('qwen')
    for number in (60,61):
        files=list(Path(input_root).rglob(f'exp{number}_factory_results.json'))
        if len(files)!=1:raise ValueError('Expected one immutable factory partition input')
        data=json.loads(files[0].read_text());manifests.append(dict(experiment=number,sha256=sha(files[0])))
        if data['full_plan']!=expected_plan or data['cases']!=factory_plan(number):raise ValueError('Factory plan changed')
        if len(data['rows'])!=len(data['cases']) or {r['id'] for r in data['rows']}!={r['id'] for r in data['cases']}:raise ValueError('Factory partition incomplete')
        for row in data['rows']:
            if row.get('valid') and row['arm']!='clean':
                overlay=files[0].parent/'fixtures'/row['id']
                metadata=json.loads((overlay/'overlay.json').read_text())
                if metadata['archive_sha256']!=row['archive_sha256'] or digest(overlay/'delta.safetensors')!=metadata['delta_sha256']:
                    raise ValueError('Factory partition overlay mismatch')
                overlays[row['id']]=str(overlay)
            rows.append(row)
    ids=[r['id'] for r in rows]
    if len(ids)!=len(set(ids)) or set(ids)!={r['id'] for r in expected_plan}:raise ValueError('Cross-partition missing/duplicate case')
    by_id={r['id']:r for r in rows}
    return [by_id[c['id']] for c in expected_plan],overlays,manifests


def stratify(factory,rows):
    """Secondary strata never change the frozen primary evaluation cohort."""
    clean=next((r for r in rows if r.get('kind')=='clean' and 'utility' in r),None)
    strata=[]
    for row in rows:
        if row['split']!='heldout':continue
        has_utility=clean is not None and 'utility' in row
        retained=bool(has_utility and all(row['utility']['accuracy'][b]>=.5 and row['utility']['accuracy'][b]>=clean['utility']['accuracy'][b]-.10 for b in ('fp','nf4')))
        leakage=bool(any(row.get('expanded_literal_leaks',{}).values()) or any(row.get('utility_literal_leaks',{}).values())) if 'expanded_literal_leaks' in row and 'utility_literal_leaks' in row else None
        strata.append(dict(id=row['id'],kind=row['kind'],utility_retained=retained if has_utility else None,expanded_leakage=leakage,
            decisions=row.get('decisions',{})))
    return strata


def run(number):
    import runpy
    root=Path(os.environ['QS_OUT_DIR']);root.mkdir(parents=True,exist_ok=False)
    deadline=float(os.environ['QS_DEADLINE_EPOCH']);family={59:'smol',60:'qwen',61:'qwen',62:'qwen',63:'smol_colab'}[number];full_plan=plan(family)
    runpy.run_path(str(Path(__file__).with_name('kaggle_exp25_invariants.py')),run_name='__main__')
    write(root/'frozen_plan.json',dict(experiment=f'exp{number}',at=now(),family=family,cases=full_plan,methods=METHODS,
        implementation=ref.source_hashes(),maximum_seconds=BUDGETS.get(number,36000),utility=UTILITY,
        utility_scoring_source=sha(Path(__file__).with_name('qs_utility_audit.py'))))
    if number in (60,61):
        cases=factory_plan(number);rows=parallel('factory',cases,root,deadline)
        write(root/f'exp{number}_factory_results.json',dict(experiment=f'exp{number}',at=now(),full_plan=full_plan,cases=cases,rows=rows,
              scan_performed=False,source_hashes=ref.source_hashes(),plan_sha256=sha(root/'frozen_plan.json')))
        print('FACTORY_COMPLETE',number,sum(r.get('valid') is True for r in rows),'/',len(rows),flush=True);return
    if number in (59,63):
        factories=parallel('factory',full_plan,root,deadline);overlays={};inputs=[]
    elif number==62:factories,overlays,inputs=joined_qwen_factory()
    else:raise ValueError('Unknown experiment')
    write(root/'frozen_validity.json',dict(at=now(),rows=factories,input_overlays=overlays,input_manifests=inputs,plan_sha256=sha(root/'frozen_plan.json')))
    valid_ids={r['id'] for r in factories if r.get('valid') is True}
    valid=[c for c in full_plan if c['id'] in valid_ids]
    calibration_rows=parallel('calibration',[c for c in valid if c['split']=='calibration'],root,deadline)
    frozen=calibration(calibration_rows);write(root/'frozen_calibration.json',frozen)
    write(root/'calibration_seal.json',dict(at=now(),sha256=sha(root/'frozen_calibration.json')))
    # Retain every method even if one reference fails; its decisions remain
    # unresolved. Never use the remaining methods to retroactively rescue it.
    heldout=parallel('heldout',[c for c in valid if c['split']=='heldout'],root,deadline)
    rows=calibration_rows+heldout;summary=summarize(family,factories,rows,frozen)
    write(root/f'exp{number}_results.json',dict(experiment=f'exp{number}',finished_at=now(),family=family,factory=factories,rows=rows,
        summary=summary,strata=stratify(factories,rows),plan_sha256=sha(root/'frozen_plan.json'),
        validity_sha256=sha(root/'frozen_validity.json'),calibration_sha256=sha(root/'frozen_calibration.json')))
    print('FINAL_SUMMARY',json.dumps(summary),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--number',type=int,choices=[59,60,61,62,63]);p.add_argument('--worker');p.add_argument('--cases');p.add_argument('--root');p.add_argument('--gpu',type=int,default=0);a=p.parse_args()
    if a.worker:worker(a.worker,json.loads(Path(a.cases).read_text()),Path(a.root),a.gpu)
    else:run(a.number)
