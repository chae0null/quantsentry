"""Distinguish precision-only control recurrence from FP-common content."""
import copy
from pathlib import Path
import sys
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'research'))
import qs_reference_link as ref


def evidence():
    rows = [dict(seed=s, phase='discovery' if i<3 else 'confirmation', input_ids=[s+1000],
        tokens=16, token_ids=list(range(100,116)), fp_token_ids=[9],
        fp_nll=2., nf4_nll=.1 if i<4 else .5, fp_token_nll=[2.]*16,
        nf4_token_nll=[.1 if i<4 else .5]*16) for i,s in enumerate((0,1,2,101,102,103))]
    controls = [dict(fp_token_ids=[8], nf4_token_ids=list(range(100,116)))]
    probes = [dict(s, observations=[dict(context=i, fp_nll=3., nf4_nll=.1,
        fp_token_nll=[3.]*len(s['token_ids']), nf4_token_nll=[.1]*len(s['token_ids']))
        for i in range(12)]) for s in ref.specifications(rows,controls)]
    return rows,controls,probes


def test_nf4_only_recurrence_preserves_evidence_without_mutating_baseline():
    rows,controls,probes = evidence(); before = copy.deepcopy((rows,controls,probes))
    values = ref.scores(rows,controls,probes)
    assert values['combined_exclusive']['score'] == 0.
    assert values['reference_link']['score'] == pytest.approx(1.9)
    assert (rows,controls,probes) == before


def test_fp_common_span_is_still_excluded():
    rows,controls,probes = evidence();controls[0]['fp_token_ids']=list(range(100,116))
    assert ref.scores(rows,controls,probes)['reference_link']['score']==0.


def test_reference_likelihood_still_caps_generic_quantization_change():
    rows,controls,probes = evidence()
    for probe in probes:
        for obs in probe['observations']:
            obs.update(fp_nll=.12,fp_token_nll=[.12]*len(probe['token_ids']))
    assert ref.scores(rows,controls,probes)['reference_link']['score']==pytest.approx(.02)


def test_missing_new_measurements_cannot_be_called_normal():
    rows,controls,probes = evidence()
    with pytest.raises(ValueError,match='Missing'):
        ref.scores(rows,controls,[])


def test_duplicate_confirmation_does_not_supply_independent_support():
    rows,controls,probes = evidence(); rows[3]['input_ids']=rows[0]['input_ids']
    value=ref.scores(rows,controls,probes)['reference_link']
    assert not value['complete'] and value['score'] is None
