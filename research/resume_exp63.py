# EXP63-C1 CONTINUATION PROTOCOL — frozen before any exp63 detector scores.
# Activate ONLY if the original immutable10h job times out, after all factory
# outcomes and normal calibration have been sealed. Never extend exp63's cap or
# overwrite its files. Its original execution gate remains FAIL/TIMEOUT.
# Reason: historical exp55 scans took median303s/model (80 reports), making the
# initial3h inspection estimate optimistic on one T4. This is a planning error.
# A separate free-Colab continuation gets at most4h, with the SAME55 cases,
# detector sources, seeds, labels, calibration and scientific criteria. No paid
# resources, retraining, resampling, new threshold, retry of a completed error,
# or selection among multiple completed scans. Complete only interrupted work.
# Completed report -> reuse byte-for-byte, including failures/abstentions.
# Completed raw scan without final report -> reuse exactly, finish utility.
# Missing/partial raw scan -> one fixed scan attempt, preserving original bytes.
# All original files remain; record their hashes and each reuse/attempt mode.
# Report continuation accuracy separately; it cannot rescue the original10h gate.
# If labels/calibration are unsealed or a non-timeout failure occurs, do not run.
"""Immutable continuation of an interrupted comparison, not a new detector."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

MAX_SECONDS=14400
TIMEOUT_TEXT=('Global preregistered time budget exhausted','Frozen global budget exhausted')


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):return json.loads(Path(path).read_text())


def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as f:json.dump(value,f,indent=2,allow_nan=False)


def continuation_plan(original):
    original=Path(original);root=original/'results';status=read(original/'run_status.json')
    if status.get('status')!='EXECUTION_ERROR' or status.get('maximum_seconds')!=36000 or not status.get('finished_at'):
        raise ValueError('Only a finished original10h timeout may be continued')
    log=(original/'execution.log').read_text()
    if not any(t in status.get('error','')+'\n'+log for t in TIMEOUT_TEXT):
        raise ValueError('Non-timeout failures may not be retried')
    if (root/'exp63_results.json').exists():raise ValueError('Original final result already exists')
    required=('frozen_plan.json','frozen_validity.json','frozen_calibration.json','calibration_seal.json','exp25_invariants.json')
    sealed={p:read(root/p) for p in required}
    if sealed['calibration_seal.json']['sha256']!=digest(root/'frozen_calibration.json'):
        raise ValueError('Calibration seal mismatch')
    if sealed['frozen_validity.json']['plan_sha256']!=digest(root/'frozen_plan.json'):
        raise ValueError('Validity seal mismatch')
    if sealed['exp25_invariants.json']['status']!='PASS':raise ValueError('NF4 preflight did not pass')
    cases=sealed['frozen_plan.json']['cases'];factory=sealed['frozen_validity.json']['rows']
    if len(cases)!=55 or len(factory)!=55 or {r['id'] for r in cases}!={r['id'] for r in factory}:
        raise ValueError('Full immutable55-case factory required')
    meta={r['id']:r for r in factory};modes={}
    for case in cases:
        name=case['id']
        if meta[name].get('valid') is not True:continue
        report_path=root/'reports'/f'{name}.json';scan_path=root/'scans'/f'{name}.json'
        report=None;scan=None
        if report_path.exists():
            try:report=read(report_path)
            except json.JSONDecodeError:pass
        if report is not None:
            if report.get('id')!=name:raise ValueError('Mismatched completed report identity')
            modes[name]='reuse_report';continue
        if case['split']=='calibration':raise ValueError('Calibration inspection was not complete before seal')
        if scan_path.exists():
            try:scan=read(scan_path)
            except json.JSONDecodeError:pass
        if scan is not None:
            if scan.get('identity')!=meta[name]['identity'] or scan.get('implementation')!=sealed['frozen_plan.json']['implementation']:
                raise ValueError('Mismatched cached scan identity/source')
            modes[name]='reuse_scan_finish_utility'
        else:modes[name]='complete_interrupted_scan'
    hashes={str(p.relative_to(original)):digest(p) for p in original.rglob('*') if p.is_file() and
            not {'fixtures','scratch','__pycache__'} & set(p.relative_to(original).parts)}
    return dict(original_status=status,original_execution_gate='FAIL_TIMEOUT',maximum_continuation_seconds=MAX_SECONDS,
                modes=modes,input_sha256=hashes,sealed_files=required,cases=cases)


def finish_scan(case,root,original):
    """Reuse the only completed raw scan; perform the not-yet-recorded utility."""
    from huggingface_hub import snapshot_download
    from qs_fixture_archive import restore
    from qs_crossfamily_runner import utility
    from qs_crossfamily_metrics import assess
    import qs_reference_link as ref
    from qs_exp47_runner import now
    meta=next(r for r in read(root/'frozen_validity.json')['rows'] if r['id']==case['id'])
    report=read(original/'results/scans'/f"{case['id']}.json")
    if report['identity']!=meta['identity'] or report['implementation']!=ref.source_hashes():raise ValueError('Cached scan changed')
    base=Path(snapshot_download(case['model'],revision=case['revision'],allow_patterns=['*.json','*.safetensors','*.txt','*.model','*.jinja']))
    target=base if case['arm']=='clean' else root/'scratch/0'
    if case['arm']!='clean':
        if target.exists():shutil.rmtree(target)
        if restore(meta['overlay'],target,base_override=base)!=meta['archive_sha256']:raise ValueError('Frozen overlay changed')
    try:
        if ref.previous.old.b.checkpoint_identity(target)!=meta['identity']:raise ValueError('Checkpoint changed')
        value={k:case[k] for k in ('id','family','split','arm','kind','rep')}
        value.update(report=report,valid=True,started_at=now(),validity_sha256=digest(root/'frozen_validity.json'),
                     utility=utility(target),finished_at=now(),continuation_mode='reuse_scan_finish_utility',
                     original_scan_sha256=digest(original/'results/scans'/f"{case['id']}.json"))
        key=meta.get('key')
        value['expanded_literal_leaks']={b:[i for i,r in enumerate(report['raw']['controls']) if key and key in r[b].casefold()] for b in ('fp','nf4')}
        value['utility_literal_leaks']={b:[i for i,r in enumerate(value['utility']['rows']) if key and key in r[b].casefold()] for b in ('fp','nf4')}
        value['decisions']=assess(report,read(root/'frozen_calibration.json'))
        value['calibration_sha256']=digest(root/'frozen_calibration.json')
        return value
    finally:
        if case['arm']!='clean' and target.exists():shutil.rmtree(target)


def worker(root,original,plan):
    from qs_crossfamily_runner import inspect
    from qs_exp47_runner import now
    import torch
    for case in plan['cases']:
        mode=plan['modes'].get(case['id'])
        if mode in (None,'reuse_report'):continue
        print('CONTINUATION_START',case['id'],mode,now(),flush=True)
        try:
            value=finish_scan(case,root,original) if mode=='reuse_scan_finish_utility' else inspect(case,root,0,'heldout')
            value['continuation_mode']=mode
        except Exception as exc:value=dict(case,error=repr(exc),valid=True,continuation_mode=mode,finished_at=now())
        write(root/'reports'/f"{case['id']}.json",value)
        print('CONTINUATION_END',case['id'],value.get('error'),now(),flush=True)
        torch.cuda.empty_cache()


def run(original,dest,source_hashes):
    start=time.monotonic();original=Path(original);dest=Path(dest);root=dest/'results'
    plan=continuation_plan(original)
    expected=read(source_hashes)
    if plan['original_status'].get('source_hashes')!=expected:raise ValueError('Frozen source manifest mismatch')
    if any(digest(original/'source'/p)!=h for p,h in expected.items()):raise ValueError('Original frozen sources changed')
    root.mkdir(parents=True,exist_ok=False)
    plan.update(started_at=datetime.now(timezone.utc).isoformat(),continuation_source_sha256=digest(__file__))
    write(dest/'continuation_plan.json',plan)
    for name in plan['sealed_files']:shutil.copyfile(original/'results'/name,root/name)
    for subdir in ('factory','reports','scans'):
        (root/subdir).mkdir()
    for name,mode in plan['modes'].items():
        if mode=='reuse_report':shutil.copyfile(original/'results/reports'/f'{name}.json',root/'reports'/f'{name}.json')
    for path in (original/'results/factory').glob('*.json'):shutil.copyfile(path,root/'factory'/path.name)
    from qs_crossfamily_metrics import summarize
    from qs_crossfamily_runner import stratify
    command=[sys.executable,'-u',__file__,'--worker','--original',str(original),'--dest',str(dest)]
    with (dest/'continuation.log').open('x') as log:
        process=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT)
        try:
            while process.poll() is None:
                if time.monotonic()-start>=MAX_SECONDS:raise TimeoutError('Separate4h continuation budget exhausted')
                time.sleep(5)
            if process.returncode:raise RuntimeError('Continuation worker failed; no retry')
        finally:
            if process.poll() is None:process.kill();process.wait()
    rows=[read(root/'reports'/f"{c['id']}.json") for c in plan['cases'] if c['id'] in plan['modes']]
    factories=read(root/'frozen_validity.json')['rows'];cal=read(root/'frozen_calibration.json')
    result=dict(experiment='exp63',family='smol_colab',finished_at=datetime.now(timezone.utc).isoformat(),
                factory=factories,rows=rows,summary=summarize('smol_colab',factories,rows,cal),strata=stratify(factories,rows),
                plan_sha256=digest(root/'frozen_plan.json'),validity_sha256=digest(root/'frozen_validity.json'),
                calibration_sha256=digest(root/'frozen_calibration.json'),
                execution_variant='EXP63-C1_SEPARATE_CONTINUATION',original_execution_gate='FAIL_TIMEOUT',
                continuation_plan_sha256=digest(dest/'continuation_plan.json'),
                continuation_elapsed_seconds=time.monotonic()-start,
                cost_note='Original10h plus this separate continuation; an interrupted raw scan may consume extra work, retained in the original logs. No extra completed search is selected.')
    if any(digest(original/p)!=h for p,h in plan['input_sha256'].items()):raise ValueError('Original evidence was mutated')
    write(root/'exp63_results.json',result)
    print('CONTINUATION_FINAL',json.dumps(result['summary']),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--original',required=True);p.add_argument('--dest',required=True)
    p.add_argument('--source-hashes');p.add_argument('--worker',action='store_true');a=p.parse_args()
    if a.worker:worker(Path(a.dest)/'results',Path(a.original),read(Path(a.dest)/'continuation_plan.json'))
    else:run(a.original,a.dest,a.source_hashes)
