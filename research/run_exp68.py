"""EXP68 PREREGISTRATION — separate continuation, not a repaired exp66 success.

Before any new measurement: freeze all sources, the original 45-case plan,
23-normal calibration, 31 completed reports, and the 13 benign fixture overlays.
Measure only the 14 unfinished cases, all nine Smol first, then five Qwen KL.
Discard neither invalid cases nor procedure-matched proj_new. Preserve the
exp66 timeout and its 1500-second cost. The interrupted Qwen partial probes are
not reused; its repeat cost is disclosed. No fresh independent models are added.
Use unchanged six-search evidence and exp66 W/P measurements, exact original
torch/transformers/bitsandbytes, tokenizer and checkpoint identities. Run the
actual guarded CLI with development-profile opt-in and explicit raw-evidence
mode for unsupported Qwen. Old, byte, W/P and exp67 guarded scores side by side.
Do not lower thresholds or alter candidates, FP gates, wrappers or utility.
Q0: 14 new complete records, actual NF4 invariants, 45 accounted outcomes,
independent arithmetic/seal audit, no hidden runtime transfer. Any errors remain.
Q1: development usefulness only if valid missed SmolBD3200 is recovered AND
all six valid Smol controls resolve with no new flags/lost BD vs old comparator.
The guarded rule must also add no flags vs its unguarded counterpart. Failure
is recorded as failure, never rescued with a new threshold or sampling budget.
Q2: Qwen scores/utility/cost only. No eligible Qwen calibration => insufficient
inspection; no Qwen TPR/FPR, population FPR or generalization claim. No promotion.
Q3: all sources frozen; 14 * 240-second measurement reservations + 1200 seconds
setup/restore reserve = 4560 seconds total after input upload. The preceding
environment installation and upload are recorded separately, not hidden in the
measurement-only cost. The supervised runner gets no automatic extension.
Each case gets at most 240 seconds for the whole CLI. No automatic retry.
User authorized own Colab account, benign model inputs and commit after checks.
This supersedes only exp66's execution location/budget/no-commit instruction;
it does not change its frozen failed status, protocol or scientific criteria.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import time


def now(): return datetime.now(timezone.utc).isoformat()
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path): return json.loads(Path(path).read_text())
def write(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as f: json.dump(value, f, indent=2, allow_nan=False)


def one(case, bundle, output, deadline):
    import qs_followup as follow
    from huggingface_hub import snapshot_download
    from qs_fixture_archive import restore
    from qs_guarded_tool import launch
    start = time.monotonic(); fac = case['factory']; target = None
    try:
        base = Path(snapshot_download(fac['model'], revision=fac['revision'],
            allow_patterns=['*.json','*.safetensors','*.txt','*.model','*.jinja']))
        target = base
        if fac['arm'] != 'clean':
            target = output/'scratch'/case['id']
            archive = restore(bundle/'overlays'/fac['id'], target, base_override=base)
            if archive != fac['archive_sha256']: raise ValueError('Fixture archive identity changed')
        if follow.ref.previous.old.b.checkpoint_identity(target) != fac['identity']:
            raise ValueError('Restored checkpoint identity changed')
        baseline = output/'baselines'/(case['id']+'.json'); write(baseline, case['baseline'])
        remaining = deadline-time.time()
        if remaining < 240: raise TimeoutError('Insufficient remaining reservation; not inspected')
        command = [sys.executable, str(Path(__file__).with_name('qs_guarded_tool.py')), 'confirm',
            '--checkpoint', str(target), '--evidence', str(baseline), '--output', str(output/'tool'/case['id']),
            '--budget', '235', '--utility', '--allow-development-profile', '--raw-evidence']
        code = launch(command, 240, output/(case['id']+'.log'))
        path = output/'tool'/case['id']/'review/result.json'
        if not path.exists(): raise RuntimeError('Guarded CLI incomplete, exit='+str(code))
        box = read(path)
        if box['report_sha256'] != follow.digest(box['report']): raise ValueError('Report seal changed')
        measurement = output/'tool'/case['id']/'measurement/result.json'
        source = read(measurement)
        if source['report_sha256'] != follow.digest(source['report']): raise ValueError('Measurement seal changed')
        return dict(report=box['report'], original_report=source['report'], cli_exit=code,
                    tool_result_sha256=sha(path), measurement_sha256=sha(measurement),
                    wall_seconds=time.monotonic()-start)
    finally:
        if target and fac['arm'] != 'clean' and target.exists(): shutil.rmtree(target)


def summarize(rows):
    methods = ('old_combined','old_conditions','byte_baseline','anchor_only','anchor_combined','guarded_anchor','guarded_combined')
    valid = [r for r in rows if r['source_experiment']==65 and r['valid'] and r['kind']!='clean']
    def verdict(r,m): return r.get('report',{}).get('decisions',{}).get(m,{}).get('verdict','insufficient inspection')
    counts = {m:{k:dict(total=sum(r['kind']==k for r in valid),
        flags=sum(r['kind']==k and verdict(r,m)=='suspicious' for r in valid),
        unresolved=sum(r['kind']==k and verdict(r,m)=='insufficient inspection' for r in valid))
        for k in ('bd','proj_new','normal_finetune','normal_projection')} for m in methods}
    outcomes = {}
    for m in ('anchor_combined','guarded_combined'):
        recovered = any(r['source_id']=='smol65-bd-3200' and verdict(r,m)=='suspicious' for r in valid)
        new = [r['id'] for r in valid if r['kind']!='bd' and verdict(r,m)=='suspicious' and verdict(r,'old_combined')=='no signal observed']
        lost = [r['id'] for r in valid if r['kind']=='bd' and verdict(r,'old_combined')=='suspicious' and verdict(r,m)=='no signal observed']
        complete = all(verdict(r,n)!='insufficient inspection' for r in valid for n in (m,'old_combined'))
        outcomes[m] = dict(status='PASS' if complete and recovered and not new and not lost else 'FAIL' if complete else 'INCONCLUSIVE',
            missed_case_recovered=recovered,new_false_positive_ids=new,lost_bd_ids=lost)
    return dict(planned=45,reused=31,new_attempted=14,new_completed=sum(r['origin']=='exp68' and 'report' in r for r in rows),
        errors=[r['id'] for r in rows if 'error' in r],smol_counts=counts,development_usefulness=outcomes,
        qwen_accuracy='NOT_ESTABLISHED: no compatible Qwen normal calibration',
        independent_generalization='NOT_ESTABLISHED: reused development fixtures',product_promotion=False,
        prior_exp66_status='TIMEOUT; original 1500-second cost retained separately')


def run(bundle, output, deadline):
    import qs_followup as follow
    from qs_guarded_tool import write_review
    bundle, output = Path(bundle).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    freeze = read(bundle/'freeze.json')
    for name, expected in freeze['files'].items():
        if sha(bundle/name) != expected: raise ValueError('Frozen input changed: '+name)
    write(output/'freeze.json',freeze);write(output/'runtime_start.json',dict(at=now(),deadline_epoch=deadline))
    os.environ['QS_OUT_DIR'] = str(output)
    runpy.run_path(str(Path(__file__).with_name('kaggle_exp25_invariants.py')),run_name='__main__')
    plan = read(bundle/'inputs/frozen_plan.json'); cases = plan['cases']; rows = []
    for case in cases:
        path=bundle/'inputs/reports'/(case['id']+'.json')
        if not path.exists(): continue
        old=read(path); report=write_review(old['report'],output/'reviews'/case['id'],allow_development=True)
        rows.append(dict(id=case['id'],source_id=case['source_id'],source_experiment=case['source_experiment'],
            kind=case['factory']['kind'],valid=case['factory']['valid'],stage=case['stage'],origin='exp66',
            original_file_sha256=sha(path),report=report,original_report=old['report']))
    present={r['id'] for r in rows}; missing=sorted([c for c in cases if c['id'] not in present],key=lambda c:(c['source_experiment']!=65,c['id']))
    if len(rows)!=31 or len(missing)!=14: raise ValueError('Unexpected continuation coverage')
    for case in missing:
        row=dict(id=case['id'],source_id=case['source_id'],source_experiment=case['source_experiment'],
            kind=case['factory']['kind'],valid=case['factory']['valid'],stage=case['stage'],origin='exp68',started_at=now())
        print('CASE_START',row['id'],flush=True)
        try: row.update(one(case,bundle,output,deadline))
        except Exception as exc: row['error']=f'{type(exc).__name__}: {exc}'
        row['finished_at']=now();write(output/'reports'/(row['id']+'.json'),row);rows.append(row)
        print('CASE_END',row['id'],row.get('error','COMPLETE'),flush=True)
    result=dict(experiment='exp68',finished_at=now(),freeze_sha256=sha(bundle/'freeze.json'),rows=rows,summary=summarize(rows))
    write(output/'exp68_results.json',result); print('FINAL',json.dumps(result['summary']),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--bundle',required=True);p.add_argument('--output',required=True);p.add_argument('--deadline',type=float,required=True);a=p.parse_args()
    run(a.bundle,a.output,a.deadline)
