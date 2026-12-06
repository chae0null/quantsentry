"""Adverse-case checks before the new Qwen GPU experiment; no detector training."""
import ast
import copy
import importlib.util
from pathlib import Path
import sys
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'research'))
from qs_exp72_protocol import pilot_plan,continuation_plan,select_recipe,continuation_gate,quality,NEW_UTILITY
from qs_exp72_variants import variant_source


def good(case):
    return dict(case,valid=True,identity={'sha256':case['id']},utility={b:{'accuracy':{'fp':.75,'nf4':.75}} for b in ('original16','new16')})


def test_rosters_pair_controls_and_disjoint_stages():
    pilot=pilot_plan();future=continuation_plan('low_lr')
    assert len(pilot)==19 and len(future)==37
    assert sum(c['split']=='calibration' for c in future)==13
    assert not {c['rep'] for c in pilot}&{c['rep'] for c in future}
    for c in future:
        if c['kind']=='bd':assert any(r['kind']=='proj_new' and r['rep']==c['rep'] for r in future)
    assert [sum(item[2]==i for item in NEW_UTILITY) for i in range(4)]==[4,4,4,4]


@pytest.mark.parametrize('failure',['missing','leakage','quality','error','nan'])
def test_failed_candidate_cannot_be_rescued_by_good_detector_score(failure):
    rows=[good(c) for c in pilot_plan()];bad=next(r for r in rows if r['recipe']=='low_lr' and r['kind']=='proj_new')
    if failure=='missing':rows.remove(bad)
    if failure=='leakage':bad['valid']=False
    if failure=='quality':bad['utility']['new16']['accuracy']['nf4']=.25
    if failure=='error':bad['error']='worker failed'
    if failure=='nan':bad['utility']['original16']['accuracy']['fp']=float('nan')
    bad['score']=1000
    assert select_recipe(rows)['selected']!='low_lr'


def test_selection_ignores_scores_and_keeps_fixed_priority():
    rows=[good(c) for c in pilot_plan()]
    assert select_recipe(rows)['selected']=='low_lr'
    for row in rows:row['score']=1e12 if row['recipe']=='low_lr_kl' else -1e12
    assert select_recipe(rows)['selected']=='low_lr'
    for row in rows:
        if row['arm']!='clean':row['valid']=False
    assert select_recipe(rows)['selected'] is None


def test_unusable_clean_and_duplicate_calibration_are_refused():
    rows=[good(c) for c in continuation_plan('low_lr')]
    assert continuation_gate(rows,'low_lr')
    rows[-1]['identity']=rows[1]['identity']
    assert not continuation_gate(rows,'low_lr')
    rows=[good(c) for c in pilot_plan()]
    rows[0]['utility']['original16']['accuracy']['nf4']=.25
    assert select_recipe(rows)['selected'] is None


def test_no_replacing_invalid_heldout_pair():
    rows=[good(c) for c in continuation_plan('low_lr')]
    row=next(r for r in rows if r['split']=='heldout' and r['kind']=='proj_new')
    row['valid']=False
    assert not continuation_gate(rows,'low_lr')
    rows.remove(row)
    assert not continuation_gate(rows,'low_lr')


def test_variant_generation_preserves_original_and_rejects_changed_bytes():
    original=(ROOT/'research/qs_core.py').read_text()
    for recipe in ('original','low_lr','low_lr_kl'):
        generated=variant_source(original,recipe);ast.parse(generated)
        assert 'project_all(tgt,boxes)' in generated
        assert 'for iteration in range(S1)' in generated
        if recipe=='low_lr':assert 'torch.optim.Adam(tgt,lr=0.0002)' in generated
        if recipe=='low_lr_kl':assert 'control_teacher=' in generated
    with pytest.raises(ValueError):variant_source(original+'\n','low_lr')
    assert (ROOT/'research/qs_core.py').read_text()==original


def test_missing_decision_keeps_denominator_and_prevents_improvement():
    from run_exp72 import decision_summary
    cases=[c for c in continuation_plan('low_lr') if c['split']=='heldout']
    summary=decision_summary(cases,{})
    assert summary['improvement']=='INCONCLUSIVE' and not summary['complete']
    assert summary['methods']['guarded_combined']['bd']['planned']==8
    assert summary['methods']['guarded_combined']['bd']['abstained']==8


def test_end_to_end_failed_quality_stops_scoring_and_audit_retains_failure(tmp_path,monkeypatch):
    import run_exp72
    from audit_exp72 import audit
    def failed(stage,cases,root,deadline):
        assert stage=='factory'
        return [dict(c,valid=False,finished_at='2026-12-06T00:00:00+00:00') for c in cases]
    monkeypatch.setattr(run_exp72,'stages',failed)
    folder=tmp_path/'failed-pilot'
    assert run_exp72.run(folder)==2
    result=audit(folder)
    assert result['status']=='PASS' and result['Q1']=='FAIL'
    assert result['Q2']==result['Q3']=='NOT_RUN'
    assert not (folder/'measurements').exists()
