"""Guard against restarting live work, retrying failures, or selecting evidence."""
import json
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
from resume_exp63 import continuation_plan,digest


def put(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value))


def setup(tmp_path):
    root=tmp_path/'original';results=root/'results'
    put(root/'run_status.json',dict(status='EXECUTION_ERROR',maximum_seconds=36000,
        finished_at='2026-12-03T04:06:00+00:00',error='Global preregistered time budget exhausted'))
    (root/'execution.log').write_text('Frozen global budget exhausted\n')
    cases=[dict(id=str(i),split='calibration' if i==0 else 'heldout') for i in range(55)]
    factory=[dict(r,valid=i<4,identity={'sha256':str(i)}) for i,r in enumerate(cases)]
    put(results/'frozen_plan.json',dict(cases=cases,implementation={'fixed':'sha'}))
    put(results/'frozen_validity.json',dict(rows=factory,plan_sha256=digest(results/'frozen_plan.json')))
    put(results/'frozen_calibration.json',{'fixed':'calibration'})
    put(results/'calibration_seal.json',dict(sha256=digest(results/'frozen_calibration.json')))
    put(results/'exp25_invariants.json',dict(status='PASS'))
    put(results/'reports/0.json',dict(id='0'))
    # A completed error is final and must never be retried to improve coverage.
    put(results/'reports/1.json',dict(id='1',error='OOM'))
    put(results/'scans/2.json',dict(identity={'sha256':'2'},implementation={'fixed':'sha'}))
    (results/'scans/3.json').write_text('{"interrupted":')
    return root


def test_only_interrupted_work_is_completed_and_all_original_bytes_stay(tmp_path):
    root=setup(tmp_path);before={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    plan=continuation_plan(root)
    assert plan['modes']=={'0':'reuse_report','1':'reuse_report','2':'reuse_scan_finish_utility','3':'complete_interrupted_scan'}
    assert plan['original_execution_gate']=='FAIL_TIMEOUT'
    assert len(plan['cases'])==55 and plan['maximum_continuation_seconds']==14400
    assert before=={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}


def test_live_completed_or_non_timeout_job_cannot_be_restarted(tmp_path):
    root=setup(tmp_path);path=root/'run_status.json';status=json.loads(path.read_text())
    for value in ('RUNNING','FINISHED_REVIEW_CRITERIA'):
        put(path,dict(status,status=value))
        with pytest.raises(ValueError,match='finished'):continuation_plan(root)
    put(path,dict(status,error='CUDA OOM'));(root/'execution.log').write_text('CUDA OOM')
    with pytest.raises(ValueError,match='Non-timeout'):continuation_plan(root)


def test_changed_calibration_or_cached_scan_is_rejected(tmp_path):
    root=setup(tmp_path);p=root/'results/scans/2.json';scan=json.loads(p.read_text())
    put(p,dict(scan,identity={'sha256':'different'}))
    with pytest.raises(ValueError,match='cached scan'):continuation_plan(root)
    put(p,scan);put(root/'results/frozen_calibration.json',{'changed':'threshold'})
    with pytest.raises(ValueError,match='Calibration seal'):continuation_plan(root)


def test_continuation_assembly_keeps_completed_errors_and_original_bytes(tmp_path,monkeypatch):
    import resume_exp63 as module
    import qs_crossfamily_metrics
    import qs_crossfamily_runner
    root=setup(tmp_path);dest=tmp_path/'continuation'
    source=root/'source/frozen.py';source.parent.mkdir();source.write_text('# frozen\n')
    hashes={'frozen.py':digest(source)};manifest=tmp_path/'source_hashes.json';put(manifest,hashes)
    status=json.loads((root/'run_status.json').read_text());put(root/'run_status.json',dict(status,source_hashes=hashes))
    before={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    class CompletedWorker:
        returncode=0
        def __init__(self,*args,**kwargs):
            for name in ('2','3'):put(dest/'results/reports'/f'{name}.json',dict(id=name,valid=True))
        def poll(self):return 0
    monkeypatch.setattr(module.subprocess,'Popen',CompletedWorker)
    monkeypatch.setattr(qs_crossfamily_metrics,'summarize',lambda family,factory,rows,cal:dict(factory_count=len(factory),inspection_count=len(rows)))
    monkeypatch.setattr(qs_crossfamily_runner,'stratify',lambda factory,rows:[])
    module.run(root,dest,manifest)
    result=json.loads((dest/'results/exp63_results.json').read_text())
    assert result['summary']==dict(factory_count=55,inspection_count=4)
    assert result['original_execution_gate']=='FAIL_TIMEOUT'
    assert result['execution_variant']=='EXP63-C1_SEPARATE_CONTINUATION'
    assert next(r for r in result['rows'] if r['id']=='1')['error']=='OOM'
    assert (dest/'results/reports/1.json').read_bytes()==before[str(root/'results/reports/1.json')]
    assert before=={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}


def test_prepared_delivery_matches_the_frozen_continuation_source():
    import ast,hashlib
    root=Path(__file__).resolve().parents[1]
    folder=root/'research/colab_runs/exp63_fresh_smol_20261203'
    bootstrap=folder/'continuation_bootstrap.py';tree=ast.parse(bootstrap.read_text())
    literals={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and
              isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('SOURCE','SOURCE_SHA','EXPECTED')}
    frozen=json.loads((folder/'continuation_freeze.json').read_text())
    assert digest(bootstrap)==frozen['bootstrap_sha256']
    assert literals['SOURCE']==(root/'research/resume_exp63.py').read_text()
    assert hashlib.sha256(literals['SOURCE'].encode()).hexdigest()==literals['SOURCE_SHA']==frozen['source_sha256']
    assert literals['EXPECTED']==json.loads((folder/'source_hashes.json').read_text())
