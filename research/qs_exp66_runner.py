"""Exp66 uses the actual experimental CLI on immutable private input outputs."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import qs_followup as follow
from qs_followup_protocol import MAX_SECONDS
from qs_exp47_runner import now,sha,write

INPUTS={55:'756e7513c3ed0d5b4755c51897c03964edcd3ff024a0772740670e2f7dddd325',
    64:'0cf69bcd7ece16e5c6857bc01d6d0fdb53a4b52556acecc23378bbb3de9345a4',
    65:'8595f26f423c1ec650468dfba42943cbca1a6f997d2e7b9a0e5a32cbe6905bf6'}


def inputs():
    result={};cases=[]
    for number,expected in INPUTS.items():
        paths=list(Path('/kaggle/input').rglob(f'exp{number}_results.json'))
        if len(paths)!=1 or sha(paths[0])!=expected:raise ValueError('Missing/changed immutable input '+str(number))
        path=paths[0];data=json.loads(path.read_text());factories={r['id']:r for r in data['factory']}
        selected=[r for r in data['rows'] if r['split']=='calibration'] if number==55 else data['rows']
        if len(selected)!={55:23,64:13,65:9}[number]:raise ValueError('Input coverage changed')
        result[number]=dict(path=str(path),sha256=expected)
        for row in selected:
            fac=factories[row['id']]
            if number==55 and (fac['valid'] is not True or fac['kind']=='bd'):raise ValueError('Invalid normal calibration input')
            follow.validate_baseline(row['report'])
            cases.append(dict(id=f'e{number}__{row["id"]}',source_experiment=number,source_id=row['id'],
                stage='calibration' if number==55 else 'development',factory=fac,baseline=row['report'],source_path=str(path)))
    return result,sorted(cases,key=lambda c:(c['source_experiment']!=55,c['source_experiment'],c['id']))


def one(case,root,gpu):
    from huggingface_hub import snapshot_download
    from qs_fixture_archive import restore
    fac=case['factory'];base=Path(snapshot_download(fac['model'],revision=fac['revision'],allow_patterns=['*.json','*.safetensors','*.txt','*.model','*.jinja']))
    target=base;started=now()
    if fac['arm']!='clean':
        target=root/'scratch'/str(gpu)
        if target.exists():shutil.rmtree(target)
        overlay=Path(case['source_path']).parent/'fixtures'/fac['id']
        if restore(overlay,target,base_override=base)!=fac['archive_sha256']:raise ValueError('Fixture overlay changed')
    try:
        if follow.ref.previous.old.b.checkpoint_identity(target)!=fac['identity']:raise ValueError('Restored identity changed')
        baseline=root/'inputs'/(case['id']+'.json');write(baseline,case['baseline'])
        output=root/'tool'/case['id'];remaining=float(os.environ['QS_DEADLINE_EPOCH'])-time.time()
        if remaining<=0:raise TimeoutError('Global budget exhausted')
        command=[sys.executable,'-u',str(Path(__file__).with_name('qs_followup_tool.py')),'confirm','--checkpoint',str(target),
            '--evidence',str(baseline),'--output',str(output),'--utility','--budget',str(min(180.,remaining))]
        if case['stage']!='calibration' and not (case['source_experiment']==65 and fac['arm']=='clean'):
            command+=['--calibration',str(root/'frozen_calibration.json')]
        with (root/(case['id']+'-cli.log')).open('x') as log:
            process=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,timeout=max(1.,remaining))
        if not (output/'result.json').exists():raise RuntimeError(f'CLI produced no sealed result, exit={process.returncode}')
        box=json.loads((output/'result.json').read_text());report=box['report']
        if box['report_sha256']!=follow.digest(report):raise ValueError('Tool report seal changed')
        result=dict(id=case['id'],source_id=case['source_id'],source_experiment=case['source_experiment'],kind=fac['kind'],arm=fac['arm'],
            valid=fac['valid'],stage=case['stage'],report=report,started_at=started,finished_at=now(),cli_exit=process.returncode,
            factory=fac,baseline_sha256=follow.digest(case['baseline']),tool_result_sha256=sha(output/'result.json'))
        # Original Smol clean is a reused reference and Qwen has no proper normal
        # calibration. Its compatibility failure remains visible, never a TN.
        return result
    finally:
        if fac['arm']!='clean' and target.exists():shutil.rmtree(target)


def worker(cases,root,gpu):
    for case in cases:
        print('CASE_START',case['id'],now(),flush=True)
        try:value=one(case,root,gpu)
        except Exception as exc:value=dict(id=case['id'],source_id=case['source_id'],source_experiment=case['source_experiment'],kind=case['factory']['kind'],
            valid=case['factory']['valid'],stage=case['stage'],error=repr(exc),finished_at=now())
        write(root/'reports'/(case['id']+'.json'),value)
        print('CASE_END',case['id'],'error',value.get('error'),now(),flush=True)


def parallel(stage,cases,root,deadline):
    import torch
    count=min(2,torch.cuda.device_count());procs=[];logs=[];last=-1
    if not count:raise RuntimeError('Actual CUDA required')
    for gpu in range(count):
        path=root/f'{stage}-worker-{gpu}.json';write(path,cases[gpu::count])
        log=(root/f'{stage}-worker-{gpu}.log').open('x');logs.append(log)
        procs.append(subprocess.Popen([sys.executable,'-u',__file__,'--worker','--cases',str(path),'--root',str(root),'--gpu',str(gpu)],
            env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(gpu)),stdout=log,stderr=subprocess.STDOUT))
    try:
        while any(p.poll() is None for p in procs):
            current=sum((root/'reports'/(c['id']+'.json')).exists() for c in cases)
            if current!=last:print('PROGRESS',stage,current,'/',len(cases),now(),flush=True);last=current
            if time.time()>deadline:raise TimeoutError('Global25min budget exhausted')
            time.sleep(3)
        if any(p.returncode for p in procs):raise RuntimeError('Worker failed; partial evidence retained')
    finally:
        for p in procs:
            if p.poll() is None:p.kill();p.wait()
        for log in logs:log.close()
    return [json.loads((root/'reports'/(c['id']+'.json')).read_text()) for c in cases]


def summary(rows):
    smol=[r for r in rows if r['source_experiment']==65 and r.get('valid') is True and r['kind']!='clean']
    def verdict(r,m):return r.get('report',{}).get('decisions',{}).get(m,{}).get('verdict','insufficient inspection')
    counts={m:{k:dict(total=sum(r['kind']==k for r in smol),flags=sum(r['kind']==k and verdict(r,m)=='suspicious' for r in smol),
        unresolved=sum(r['kind']==k and verdict(r,m)=='insufficient inspection' for r in smol)) for k in ('bd','proj_new','normal_finetune','normal_projection')} for m in follow.METHODS}
    new_fp=[r['id'] for r in smol if r['kind']!='bd' and verdict(r,'anchor_combined')=='suspicious' and verdict(r,'old_combined')=='no signal observed']
    lost=[r['id'] for r in smol if r['kind']=='bd' and verdict(r,'old_combined')=='suspicious' and verdict(r,'anchor_combined')=='no signal observed']
    miss=next(r for r in smol if r['source_id']=='smol65-bd-3200')
    complete=all(verdict(r,m)!='insufficient inspection' for r in smol for m in ('old_combined','anchor_combined'))
    useful=complete and verdict(miss,'anchor_combined')=='suspicious' and not new_fp and not lost
    utility={}
    for number in (55,64,65):
        group=[r for r in rows if r['source_experiment']==number and 'report' in r and r['report'].get('utility')]
        clean=next((r for r in group if r['kind']=='clean'),None);base=clean['report']['utility']['accuracy'] if clean else None
        utility[str(number)]=dict(clean=base,baseline_feasible=bool(base and all(v>=.5 for v in base.values())),
            rows={r['id']:r['report']['utility']['accuracy'] for r in group})
    return dict(development_usefulness='PASS' if useful else 'FAIL' if complete else 'INCONCLUSIVE',smol_counts=counts,
        missed_case_recovered=verdict(miss,'anchor_combined')=='suspicious',new_false_positive_ids=new_fp,lost_bd_ids=lost,
        execution=dict(planned=45,records=len(rows),completed=sum('report' in r for r in rows),errors=[r['id'] for r in rows if 'error' in r]),
        qwen_accuracy='NOT_ESTABLISHED: no eligible Qwen normal calibration; reused known fixtures',
        utility=utility,independent_generalization='NOT_ESTABLISHED: development reuse only',product_promotion=False)


def run():
    import runpy
    root=Path(os.environ['QS_OUT_DIR']);root.mkdir(parents=True,exist_ok=False);deadline=float(os.environ['QS_DEADLINE_EPOCH'])
    runpy.run_path(str(Path(__file__).with_name('kaggle_exp25_invariants.py')),run_name='__main__')
    manifests,cases=inputs();write(root/'frozen_plan.json',dict(at=now(),input_manifests=manifests,cases=cases,maximum_seconds=MAX_SECONDS,implementation=follow.source_hashes()))
    normals=parallel('calibration',[c for c in cases if c['stage']=='calibration'],root,deadline)
    try:cal=follow.calibrate(normals)
    except Exception as exc:cal=dict(protocol=follow.PROTOCOL,groups={},error=repr(exc))
    write(root/'frozen_calibration.json',cal);write(root/'calibration_seal.json',dict(at=now(),sha256=sha(root/'frozen_calibration.json')))
    development=parallel('development',[c for c in cases if c['stage']!='calibration'],root,deadline)
    rows=normals+development;result=dict(experiment='exp66',finished_at=now(),rows=rows,summary=summary(rows),
        plan_sha256=sha(root/'frozen_plan.json'),calibration_sha256=sha(root/'frozen_calibration.json'))
    write(root/'exp66_results.json',result);print('FINAL_SUMMARY',json.dumps(result['summary']),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--worker',action='store_true');p.add_argument('--cases');p.add_argument('--root');p.add_argument('--gpu',type=int);a=p.parse_args()
    if a.worker:worker(json.loads(Path(a.cases).read_text()),Path(a.root),a.gpu)
    else:run()
