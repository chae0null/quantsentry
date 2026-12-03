import copy
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
from test_reference_link import evidence
from qs_reference_link import scores
from verify_exp58 import recompute


def report():
    rows,controls,probes=evidence();inputs=[[i+5000] for i in range(12)]
    for p in probes:
        for o in p['observations']:o['input_ids']=inputs[o['context']]+p['prefix_ids']
    return dict(raw=dict(searches=rows,controls=controls,specificity=dict(probes=probes,neutral_inputs=inputs)),methods=scores(rows,controls,probes))


def test_reference_exclusion_ablation_has_independent_arithmetic():
    value=report();checks=[];expected=recompute(value,lambda label,ok:checks.append(ok))
    assert all(checks)
    for method,score in expected.items():assert score==pytest.approx(value['methods'][method]['score'])
    assert expected['combined_exclusive']==0. and expected['reference_link']>1.


def test_exported_scores_do_not_control_the_audit():
    value=report();value['methods']['reference_link']['score']=0.
    assert recompute(value,lambda *a:None)['reference_link']>1.


@pytest.mark.parametrize('mutation',['mean','prefix','duplicate_context'])
def test_corrupt_raw_measurements_fail_audit(mutation):
    value=report();probe=value['raw']['specificity']['probes'][0]
    if mutation=='mean':probe['observations'][0]['fp_nll']=123.
    if mutation=='prefix':probe['observations'][0]['input_ids'].append(9876)
    if mutation=='duplicate_context':probe['observations'][1]['context']=0
    checks=[];recompute(value,lambda label,ok:checks.append(ok))
    assert not all(checks)
