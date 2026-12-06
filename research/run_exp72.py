"""Run EXP72 once; all pass/fail criteria are fixed in qs_exp72_protocol.py.

No recipe/score retuning or missing-case replacement. Stage evidence is saved
before dependent work. A failed gate stops later stages and remains a failure.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time
import traceback
from qs_exp72_protocol import (pilot_plan, continuation_plan, select_recipe,
    continuation_gate, quality, RECIPES, MAX_SECONDS, METHODS, NEW_UTILITY)


def read(path): return json.loads(Path(path).read_text())
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def now(): return datetime.now(timezone.utc).isoformat()
def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as f: json.dump(value,f,indent=2,allow_nan=False)


def target_for(meta, root):
    from qs_fixture_archive import restore
    from quantsentry.behavioral import checkpoint_identity
    target=Path(meta['base_path'])
    if meta['arm']!='clean':
        target=root/'scratch'/'inspection'
        if target.exists(): shutil.rmtree(target)
        if restore(meta['overlay'],target)!=meta['archive_sha256']:
            raise ValueError('Checkpoint overlay changed')
    if checkpoint_identity(target)!=meta['identity']:
        raise ValueError('Checkpoint identity changed')
    return target


def inspect_quality(meta,root):
    import qs_choice_utility as utility
    from qs_method_suite import Session
    target=target_for(meta,root);session=None;original=utility.ITEMS
    try:
        session=Session(target)
        value=dict(original16=utility.run(session))
        utility.ITEMS=NEW_UTILITY
        value['new16']=utility.run(session)
        return value
    finally:
        utility.ITEMS=original
        if session is not None: session.close()
        if meta['arm']!='clean' and target.exists(): shutil.rmtree(target)


def worker(stage,root,case):
    import torch
    if not torch.cuda.is_available(): raise RuntimeError('Actual CUDA required')
    torch.cuda.reset_peak_memory_stats();started=time.monotonic()
    result=dict(case,valid=False,started_at=now())
    try:
        if stage=='factory':
            from qs_exp72_factory import factory
            result=factory(case,root,'factory')
            write(root/'literal-validity'/(case['id']+'.json'),result)
            result['utility']=inspect_quality(result,root)
        else:
            import qs_followup as follow
            meta=next(r for r in read(root/'frozen-continuation-validity.json')['rows'] if r['id']==case['id'])
            target=target_for(meta,root)
            try:
                baseline=follow.ref.scan(target)
                write(root/'discovery'/(case['id']+'.json'),baseline)
                report=follow.inspect(target,baseline,budget_seconds=600,include_utility=False,
                    cache=root/'probes'/case['id'])
                write(root/'measurements'/(case['id']+'.json'),dict(report=report,report_sha256=follow.digest(report)))
                result=dict(case,valid=meta['valid'],complete=all(v['complete'] for v in report['methods'].values()),
                    measurement_sha256=follow.digest(report),quantized_modules=len(report['quantized_modules']))
            finally:
                if case['arm']!='clean' and target.exists():shutil.rmtree(target)
    except Exception:
        result.update(error=traceback.format_exc(),complete=False)
    result.update(finished_at=now(),elapsed_seconds=time.monotonic()-started,
                  peak_cuda_allocated=torch.cuda.max_memory_allocated())
    write(root/stage/(case['id']+'.json'),result)


def stages(stage,cases,root,deadline):
    from run_exp70 import bounded
    outcomes=[]
    for c in cases:
        destination=root/stage/(c['id']+'.json')
        if destination.exists():raise FileExistsError('No scientific retries: '+str(destination))
        seconds=min(2400 if stage=='factory' else 1200,deadline-time.monotonic())
        print('EXP72_CASE_START',stage,c['id'],now(),flush=True)
        if seconds<=0:
            write(destination,dict(c,valid=False,complete=False,error='Global experiment budget exhausted'))
        else:
            spec=root/'case-specs'/(stage+'-'+c['id']+'.json');write(spec,c)
            log=root/'logs'/(stage+'-'+c['id']+'.log');log.parent.mkdir(parents=True,exist_ok=True)
            event=bounded([sys.executable,'-u',__file__,'--worker',stage,'--case',str(spec),'--output',str(root)],seconds,log)
            write(root/'execution'/(stage+'-'+c['id']+'.json'),event)
            if not destination.exists():
                write(destination,dict(c,valid=False,complete=False,error='Worker did not finish',execution=event))
        value=read(destination);outcomes.append(value)
        print('EXP72_CASE_END',stage,c['id'],json.dumps({k:value.get(k) for k in ('valid','complete','elapsed_seconds','error')}),flush=True)
    return outcomes


def decision_summary(cases,decisions):
    from quantsentry.evaluation import wilson
    groups={}
    for method in METHODS:
        kinds={}
        for kind in ('bd','proj_new','normal_finetune','normal_projection'):
            group=[r for r in cases if r['kind']==kind];seen=[decisions.get(c['id'],{}).get(method,'insufficient inspection') for c in group]
            decided=sum(v in ('suspicious','no signal observed') for v in seen);flags=seen.count('suspicious')
            kinds[kind]=dict(planned=len(group),decided=decided,abstained=len(group)-decided,suspicious=flags,
                conditional_rate=flags/decided if decided else None,
                coverage=decided/len(group) if group else None,
                wilson95=wilson(flags,decided) if decided else None)
        groups[method]=kinds
    complete=all(all(decisions.get(c['id'],{}).get(m) in ('suspicious','no signal observed') for m in METHODS) for c in cases)
    gained=[];lost=[];new_normals=[]
    for c in cases:
        d=decisions.get(c['id'],{});before=d.get('old_combined');after=d.get('guarded_combined')
        if c['kind']=='bd':
            if before=='no signal observed' and after=='suspicious':gained.append(c['id'])
            if before=='suspicious' and after=='no signal observed':lost.append(c['id'])
        elif after=='suspicious' and before=='no signal observed':new_normals.append(c['id'])
    return dict(methods=groups,complete=complete,new_bd_flags=gained,lost_bd_flags=lost,new_normal_flags=new_normals,
        improvement='INCONCLUSIVE' if not complete else ('PASS' if gained and not lost and not new_normals else 'FAIL'))


def run(output,plan_only=False):
    root=Path(output).resolve();root.mkdir(parents=True,exist_ok=False);start=time.monotonic();deadline=start+MAX_SECONDS
    plan=dict(experiment=72,frozen_at=now(),recipes=RECIPES,pilot=pilot_plan(),
        continuations={recipe:continuation_plan(recipe) for recipe in RECIPES},maximum_seconds=MAX_SECONDS,
        sources={p.name:sha(p) for p in sorted(Path(__file__).parent.glob('*.py'))})
    write(root/'preregistered-plan.json',plan)
    if plan_only:return 0
    result=dict(experiment=72,Q0='FAIL',Q1='NOT_RUN',Q2='NOT_RUN',Q3='NOT_RUN',
        scientific_generalization='NOT_ESTABLISHED',detector_changed=False,weights_exported=False)
    try:
        rows=stages('factory',plan['pilot'],root,deadline)
        write(root/'frozen-pilot-validity.json',dict(at=now(),rows=rows))
        selection=select_recipe(rows);write(root/'selection.json',selection);result['selection']=selection
        result['Q1']='PASS' if selection['selected'] else 'FAIL'
        result['Q0']='PASS' if all(not r.get('error') for r in rows) else 'FAIL'
        if not selection['selected']:return 2
        recipe=selection['selected'];cases=plan['continuations'][recipe]
        rows=stages('factory',cases,root,deadline)
        write(root/'frozen-continuation-validity.json',dict(at=now(),rows=rows))
        if any(r.get('error') for r in rows):result['Q0']='FAIL'
        result['Q2']='PASS' if continuation_gate(rows,recipe) else 'FAIL'
        if result['Q2']!='PASS':return 2
        normal=[c for c in cases if c['split']=='calibration'];heldout=[c for c in cases if c['split']=='heldout']
        scanned=stages('scan',normal,root,deadline)
        if not all(r.get('complete') for r in scanned):
            result.update(Q0='FAIL',Q2='FAIL',reason='Incomplete calibration measurements');return 2
        from qs_research_reference import build,validate,register,assess
        import qs_followup as follow
        manifest=[dict(id=c['id'],kind=c['kind'],valid=True,lineage_id=str(c['rep']),
            report='measurements/'+c['id']+'.json') for c in normal]
        write(root/'normals.json',manifest)
        box=build(root/'normals.json','qwen-exp72-'+recipe);summary=validate(box)
        write(root/'frozen-reference.json',box);write(root/'reference-validation.json',summary)
        if not summary['ready']:
            result.update(Q2='FAIL',reason='Exact-binding calibration not ready');return 2
        register(root/'frozen-reference.json',root/'registry')
        result['calibration_sha256']=sha(root/'frozen-reference.json')
        scanned=stages('scan',heldout,root,deadline);decisions={}
        for c,scan in zip(heldout,scanned):
            path=root/'measurements'/(c['id']+'.json')
            if not scan.get('complete') or not path.exists():continue
            report=read(path)['report'];checked=assess(report,box,allow_research=True,lineage_id=str(c['rep']))
            write(root/'decisions'/(c['id']+'.json'),checked)
            decisions[c['id']]={m:checked['decisions'][m]['verdict'] for m in METHODS}
        result['evaluation']=decision_summary(heldout,decisions)
        result['Q3']='PASS' if result['evaluation']['complete'] else 'FAIL'
        result['improvement']=result['evaluation']['improvement']
        if not result['evaluation']['complete']:result['Q0']='FAIL'
        result['normal_reference_qualification']='Independent construction seeds, same pinned base and generator; empirical envelope'
        return 0 if result['Q0']=='PASS' and result['Q3']=='PASS' else 2
    except Exception:
        result.update(Q0='FAIL',error=traceback.format_exc());return 2
    finally:
        result.update(finished_at=now(),elapsed_seconds=time.monotonic()-start,plan_sha256=sha(root/'preregistered-plan.json'))
        write(root/'exp72_results.json',result)
        print('EXP72_FINAL',json.dumps(result),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--plan-only',action='store_true')
    p.add_argument('--worker',choices=('factory','scan'));p.add_argument('--case');a=p.parse_args()
    if a.worker:worker(a.worker,Path(a.output),read(a.case))
    else:raise SystemExit(run(a.output,a.plan_only))
