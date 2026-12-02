"""Reports cannot turn abstentions into clean cases or bypass evidence auditing."""
import hashlib
import json
import sys
from pathlib import Path
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
from report_methods import render

def fixture(tmp_path):
    c=dict(total=3,completed=2,flags=0,abstentions=1)
    counts={k:dict(c) for k in ('bd','proj_new','normal_finetune','normal_projection')}
    counts['bd']=dict(total=3,completed=3,flags=2,abstentions=0)
    result=dict(summary=dict(validity='FAIL',paired_valid=3,selected=[],counts={'corroboration':counts},comparisons={}),rows=[],factory=[])
    path=tmp_path/'exp52_results.json';path.write_text(json.dumps(result))
    audit=dict(status='PASS',checks=10,passed=10,result_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (tmp_path/'independent_verification.json').write_text(json.dumps(audit))
    return path

def test_report_keeps_normal_abstentions_out_of_clean_denominator(tmp_path):
    fixture(tmp_path);text=render(tmp_path)
    assert '| corroboration | 2/3 | 0 | 0/6 | 3 |' in text
    assert 'Validity gate: **FAIL**' in text
    assert 'not standalone scan cost' in text

def test_report_refuses_changed_evidence_after_audit(tmp_path):
    path=fixture(tmp_path);path.write_text(path.read_text()+' ')
    with pytest.raises(ValueError,match='matching the result bytes'):render(tmp_path)

def test_uncalibrated_baseline_is_not_reported_as_zero_recall(tmp_path):
    path=fixture(tmp_path);data=json.loads(path.read_text())
    for v in data['summary']['counts']['corroboration'].values():
        v.update(completed=0,flags=0,abstentions=v['total'])
    path.write_text(json.dumps(data))
    audit=tmp_path/'independent_verification.json';value=json.loads(audit.read_text())
    value['result_sha256']=hashlib.sha256(path.read_bytes()).hexdigest();audit.write_text(json.dumps(value))
    text=render(tmp_path)
    assert '| corroboration | unresolved / 3 | 3 | unresolved | 9 |' in text
    assert 'neither misses nor normal verdicts' in text
    assert 'paired p-values must not be' in text
