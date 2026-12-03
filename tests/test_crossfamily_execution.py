"""Exercise expensive-run ordering and partition errors before GPU execution."""
import hashlib
import json
from pathlib import Path
import sys
import time
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
import qs_crossfamily_runner as run
from qs_crossfamily_protocol import plan,factory_plan,METHODS
from qs_crossfamily_metrics import assess


def test_factory_validity_and_normal_calibration_are_sealed_before_heldout(tmp_path,monkeypatch):
    root=tmp_path/'result';monkeypatch.setenv('QS_OUT_DIR',str(root));monkeypatch.setenv('QS_DEADLINE_EPOCH',str(time.time()+60))
    import runpy
    monkeypatch.setattr(runpy,'run_path',lambda *a,**k:None)
    stages=[]
    def parallel(stage,cases,out,deadline):
        stages.append(stage)
        if stage=='factory':
            assert not (out/'frozen_validity.json').exists()
            return [dict(c,valid=True) for c in cases]
        assert (out/'frozen_validity.json').exists()
        if stage=='calibration':assert not (out/'frozen_calibration.json').exists()
        if stage=='heldout':
            assert (out/'frozen_calibration.json').exists() and (out/'calibration_seal.json').exists()
        values=[]
        for c in cases:
            report=dict(scope={'family':'smol'},versions={},implementation={},config={},identity={'sha256':c['id']},
                methods={m:dict(score=1. if c['kind']=='bd' else .2,complete=True) for m in METHODS})
            row=dict(c,report=report,utility=dict(accuracy=dict(fp=.8,nf4=.8)),expanded_literal_leaks=dict(fp=[],nf4=[]),utility_literal_leaks=dict(fp=[],nf4=[]))
            if stage=='heldout':row['decisions']=assess(report,json.loads((out/'frozen_calibration.json').read_text()))
            values.append(row)
        return values
    monkeypatch.setattr(run,'parallel',parallel)
    run.run(59)
    result=json.loads((root/'exp59_results.json').read_text())
    assert stages==['factory','calibration','heldout']
    assert len(result['factory'])==len(result['rows'])==85
    assert result['summary']['practical_maintenance']=='PASS'
    assert result['summary']['recall_superiority']=='NOT_ESTABLISHED'
    with pytest.raises(FileExistsError):run.run(59)


def partitions(tmp_path):
    for number in (60,61):
        folder=tmp_path/str(number);folder.mkdir();rows=[]
        for case in factory_plan(number):
            meta=dict(case,valid=True)
            if case['arm']!='clean':
                overlay=folder/'fixtures'/case['id'];overlay.mkdir(parents=True)
                data=case['id'].encode();(overlay/'delta.safetensors').write_bytes(data)
                digest=hashlib.sha256(data).hexdigest();archive='archive-'+case['id']
                (overlay/'overlay.json').write_text(json.dumps(dict(archive_sha256=archive,delta_sha256=digest)))
                meta['archive_sha256']=archive
            rows.append(meta)
        (folder/f'exp{number}_factory_results.json').write_text(json.dumps(dict(full_plan=plan('qwen'),cases=factory_plan(number),rows=rows)))


def test_join_requires_both_complete_immutable_factory_partitions(tmp_path):
    partitions(tmp_path);rows,overlays,manifests=run.joined_qwen_factory(tmp_path)
    assert [r['id'] for r in rows]==[r['id'] for r in plan('qwen')]
    assert len(overlays)==54 and len(manifests)==2
    file=tmp_path/'61/exp61_factory_results.json';value=json.loads(file.read_text());value['rows'].pop();file.write_text(json.dumps(value))
    with pytest.raises(ValueError,match='incomplete'):run.joined_qwen_factory(tmp_path)


def test_changed_weight_partition_stops_before_loading_any_model(tmp_path):
    partitions(tmp_path)
    file=next(tmp_path.rglob('delta.safetensors'));file.write_bytes(b'changed')
    with pytest.raises(ValueError,match='overlay mismatch'):run.joined_qwen_factory(tmp_path)
