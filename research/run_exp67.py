"""EXP67: execute the predeclared recorded-evidence guard; no GPU inference.

Criteria are frozen in qs_guarded_followup_protocol.py. All31 completed records
and14 missing slots remain. Known outcomes are DEVELOPMENT, never fresh efficacy.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import qs_followup as old
import qs_guarded_followup as guard
from qs_followup_tool import write, unwrap
from qs_guarded_tool import implementation


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(source, output):
    source, output=Path(source).resolve(),Path(output).resolve()
    if output.exists():raise FileExistsError('Never overwrite a recorded experiment')
    output.mkdir(parents=True)
    root=source/'completed/exp66/results'
    plan=json.loads((root/'frozen_plan.json').read_text())
    previous_audit=source/'partial_evidence_audit_v2.json'
    if sha(previous_audit)!='39d097b6533e7a4c80526fa4868c7ed87f8bd636b3b589274896ee047559ad17':
        raise ValueError('Previous audited evidence manifest changed')
    expected=json.loads(previous_audit.read_text())
    expected_ids={r['id'] for r in expected['rows'] if r['state']=='completed'}
    paths={p.stem:p for p in (root/'reports').glob('*.json')}
    if len(plan['cases'])!=45 or len(paths)!=31 or set(paths)!=expected_ids:
        raise ValueError('Registered evidence coverage changed')
    frozen_sources={**old.source_hashes(),**guard.source_hashes(),**implementation(),
                    'run_exp67':sha(__file__),'verify_exp67':sha(Path(__file__).with_name('verify_exp67.py'))}
    write(output/'freeze.json',dict(at=datetime.now(timezone.utc).isoformat(),sources=frozen_sources,
        input_plan_sha256=sha(root/'frozen_plan.json'),input_audit_sha256=sha(previous_audit),
        inputs={name:sha(path) for name,path in paths.items()},protocol=guard.PROTOCOL,config=guard.CONFIG,
        recorded_evidence_only=True,planned=45,completed_inputs=31))
    rows=[]
    for case in plan['cases']:
        name=case['id'];fac=case['factory']
        row=dict(id=name,kind=fac['kind'],valid=fac['valid'],source_experiment=case['source_experiment'],stage=case['stage'])
        if name not in paths:
            row.update(status='NOT_MEASURED',reason='Original exp66 did not finish this case')
        else:
            record=json.loads(paths[name].read_text());report=record['report']
            box=unwrap(json.loads((root/'tool'/name/'result.json').read_text()))
            if box!=report:raise ValueError('Original report and sealed CLI result disagree')
            destination=output/'reports'/name
            command=[sys.executable,str(Path(__file__).with_name('qs_guarded_tool.py')),'review',str(root/'tool'/name/'result.json'),'--output',str(destination)]
            process=subprocess.run(command,capture_output=True,text=True,timeout=30)
            if process.returncode!=2 or not (destination/'result.json').exists():
                raise RuntimeError('Real review CLI failed: '+name+' '+process.stdout[-500:]+process.stderr[-500:])
            guarded=unwrap(json.loads((destination/'result.json').read_text()))
            row.update(status='COMPLETE',original_report_sha256=old.digest(report),
                original_scores={k:v['score'] for k,v in report['methods'].items()},report=guarded,
                output_sha256=sha(destination/'result.json'),cli_exit=process.returncode)
        rows.append(row)
    complete=[r for r in rows if r['status']=='COMPLETE']
    summary=dict(planned=45,completed=len(complete),not_measured=sum(r['status']=='NOT_MEASURED' for r in rows),
        anchor_reduced=[r['id'] for r in complete if r['report']['methods']['guarded_anchor']['score']<r['original_scores']['anchor_only']],
        combined_reduced=[r['id'] for r in complete if r['report']['methods']['guarded_combined']['score']<r['original_scores']['anchor_combined']],
        increased=[r['id'] for r in complete if any(r['report']['methods'][new]['score']>r['original_scores'][previous]
            for new,previous in [('guarded_anchor','anchor_only'),('guarded_combined','anchor_combined')])],
        efficacy='NOT_ESTABLISHED: reused development evidence, incomplete cohort, no Qwen calibration',
        gpu_execution=False,product_promotion=False)
    result=dict(experiment='exp67',finished_at=datetime.now(timezone.utc).isoformat(),freeze_sha256=sha(output/'freeze.json'),rows=rows,summary=summary)
    write(output/'exp67_results.json',result)
    print(json.dumps(summary))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--output',required=True);a=p.parse_args();run(a.source,a.output)
