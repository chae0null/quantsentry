"""Audit failure accounting using synthetic files, never GPU efficacy evidence."""
import copy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'research'))
import audit_exp71
import run_exp70
from run_exp71 import FROZEN_EXP70


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


@pytest.fixture
def failed_artifacts(tmp_path):
    root = tmp_path / 'run'
    plan = run_exp70.plan()
    write(root / 'execution-correction.json', {
        'exp70_source_sha256': FROZEN_EXP70, 'plan': plan,
    })
    write(root / 'results/preregistered-plan.json', plan)
    factory, outcomes = [], []
    for case in plan['cases']:
        valid = case['kind'] == 'clean'
        meta = dict(case, valid=valid, error='Synthetic execution failure')
        factory.append(meta)
        write(root / 'results/factory' / (case['id'] + '.json'), meta)
        outcomes.append(dict(id=case['id'], kind=case['kind'], valid=valid,
                             complete=False, error='Synthetic execution failure'))
    write(root / 'results/frozen-validity.json', {'rows': factory})
    result = dict(predecessor_retained=True, original_result={'rows': outcomes},
                  Q0='FAIL', Q1='FAIL')
    write(root / 'exp71_results.json', result)
    return root, result


def test_consistent_failed_execution_is_not_detector_success(failed_artifacts, tmp_path):
    root, _ = failed_artifacts
    value = audit_exp71.audit(root, tmp_path / 'audit.json')
    assert value['status'] == 'PASS'  # Evidence consistency only.
    assert value['operational_Q0'] == value['factory_Q1'] == 'FAIL'
    assert value['scientific_efficacy'] == 'NOT_ESTABLISHED'
    assert {row['kind'] for row in value['rows']} == {'bd', 'proj_new', 'clean'}
    assert all(row['error'] for row in value['rows'])


def test_false_completion_claim_fails_audit(failed_artifacts, tmp_path):
    root, original = failed_artifacts
    result = copy.deepcopy(original)
    result['original_result']['rows'][0]['complete'] = True
    write(root / 'exp71_results.json', result)
    value = audit_exp71.audit(root, tmp_path / 'audit.json')
    assert value['status'] == 'FAIL'
    assert any(not check['passed'] and 'completion recomputed' in check['name']
               for check in value['checks'])


def test_modified_frozen_validity_fails_audit(failed_artifacts, tmp_path):
    root, _ = failed_artifacts
    path = root / 'results/factory/exp70-bd.json'
    meta = json.loads(path.read_text())
    meta['valid'] = True
    write(path, meta)
    value = audit_exp71.audit(root, tmp_path / 'audit.json')
    assert value['status'] == 'FAIL'
    assert any(not check['passed'] and 'frozen without editing' in check['name']
               for check in value['checks'])
