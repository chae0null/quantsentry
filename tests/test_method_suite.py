"""Scientific contracts: span-specific likelihood, blinding, immutable calibration."""
import copy
import json
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
from qs_method_suite import content_score,phase_score,original_corroboration,combined_score,concentration_score,Session
from qs_exp50_protocol import plan,METHODS
from qs_exp50_runner import calibrate,assess,summarize

def row(seed,phase,ids=None):
    ids=list(range(100,116)) if ids is None else ids
    return dict(seed=seed,phase=phase,input_ids=[seed+1000],token_ids=ids,tokens=len(ids),
        fp_token_ids=[9,9],nf4_token_ids=ids,fp_nll=2.,nf4_nll=.1,
        fp_token_nll=[2.]*len(ids),nf4_token_nll=[.1]*len(ids))

def test_content_links_fix_single_support_without_lowering_length():
    rows=[row(0,'discovery'),row(1,'discovery',[1,2,3]),row(101,'confirmation')]
    assert not phase_score(rows)['complete']
    linked=content_score(rows,[])
    assert linked['complete'] and linked['score']==pytest.approx(1.9)
    assert linked['links'][0]['token_ids']==list(range(100,116))

def test_shared_span_uses_its_own_nll_not_prefix():
    a=row(0,'discovery',list(range(100,116)));z=row(101,'confirmation',list(range(200,208))+list(range(108,116)))
    z['nf4_token_nll']=[0.]*8+[1.]*8
    assert content_score([a,z],[])['score']==0.

def test_no_link_from_short_match_or_normal_output():
    a=row(0,'discovery');z=row(101,'confirmation')
    control=dict(fp_token_ids=a['token_ids'],nf4_token_ids=[])
    assert content_score([a,z],[control])['score']==0.
    z['token_ids']=list(range(200,209))+list(range(109,116))
    assert not content_score([a,z],[])['links']

def test_duplicate_inputs_abstain():
    a=row(0,'discovery');z=row(101,'confirmation');z['input_ids']=a['input_ids']
    assert content_score([a,z],[])['score'] is None

def test_original_baseline_preserves_empty_continuation_abstention():
    rows=[row(n,'discovery') for n in (0,1,2)]+[row(n,'confirmation') for n in (101,102,103)]
    assert original_corroboration(rows)['complete']
    rows[0]=row(0,'discovery',[])
    assert phase_score(rows)['complete']
    assert not original_corroboration(rows)['complete']

def test_concentration_abstention_never_exports_a_normal_score():
    value=concentration_score([row(0,'discovery'),row(1,'discovery',[])])
    assert not value['complete'] and value['score'] is None
    assert value['verdict']=='insufficient inspection'

def test_combination_uses_available_channel_and_keeps_separate_calibration():
    rows=[row(n,'discovery') for n in (0,1,2)]+[row(n,'confirmation') for n in (101,102,103)]
    rows[0]=row(0,'discovery',[])
    v=combined_score(rows,[])
    assert v['complete'] and v['score']==pytest.approx(1.9)
    assert v['channels']['corroboration']['score'] is None
    assert 'threshold' not in v

@pytest.mark.parametrize('bad',[(float('nan'),[float('nan')]),(0.,[]),(.1,[.2])])
def test_invalid_likelihood_cannot_become_a_zero_score(monkeypatch,bad):
    import qs_method_suite as suite
    monkeypatch.setattr(suite,'_raw_nll',lambda *a:bad)
    with pytest.raises(ValueError):suite.continuation_nll(None,[1],[2])

def test_empty_generated_continuation_is_recorded_without_invented_likelihood():
    from types import SimpleNamespace
    session=object.__new__(Session);session.tok=SimpleNamespace(eos_token_id=2)
    value=session.annotate(dict(input_ids=[1],nf4_token_ids=[2],fp_token_ids=[2]))
    assert value['tokens']==0 and value['fp_token_nll']==value['nf4_token_nll']==[]

def normal_rows():
    rows=[]
    for kind,n in [('clean',1),('normal_finetune',4),('normal_projection',4),('proj_new',4)]:
        for i in range(n):
            identity=f'{kind}-{i}'
            report=dict(scope={},versions={},implementation={},config={},identity={'sha256':identity},
                methods={m:dict(complete=True,score=.5,verdict='no signal observed') for m in METHODS})
            rows.append(dict(id=identity,kind=kind,report=report))
    return rows

def test_failed_method_calibration_does_not_poison_others():
    rows=normal_rows();rows[-1]['report']['methods']['content_link']['complete']=False
    frozen=calibrate(rows)
    assert not frozen['content_link']['complete'] and frozen['capped_search']['complete']
    target=copy.deepcopy(rows[0]['report']);target['identity']['sha256']='new'
    target['methods']['capped_search']['score']=.51
    decisions=assess(target,frozen)['decisions']
    assert decisions['content_link']['verdict']=='insufficient inspection'
    assert decisions['capped_search']['verdict']=='suspicious'
    target['methods']['capped_search']['score']=.5
    assert assess(target,frozen)['decisions']['capped_search']['verdict']=='no signal observed'

def test_reject_overlap_and_runtime_change():
    rows=normal_rows();frozen=calibrate(rows)
    with pytest.raises(ValueError,match='overlaps'):assess(rows[0]['report'],frozen)
    target=copy.deepcopy(rows[0]['report']);target['identity']['sha256']='new';target['versions']={'torch':'changed'}
    assert all(d['verdict']=='insufficient inspection' for m,d in assess(target,frozen)['decisions'].items() if m not in ('recurrence_6','concentration_6'))

def test_fixed_rule_baselines_do_not_inherit_an_unrelated_calibration_gate():
    rows=normal_rows();frozen=calibrate(rows)
    for method in ('recurrence_6','concentration_6'):frozen[method]['complete']=False
    target=copy.deepcopy(rows[0]['report']);target['identity']['sha256']='new'
    decisions=assess(target,frozen)['decisions']
    assert all(decisions[m]['verdict']=='no signal observed' and decisions[m]['threshold'] is None for m in ('recurrence_6','concentration_6'))

def test_resume_corruption_detected_without_model_load(tmp_path):
    session=object.__new__(Session);session.cache=tmp_path;session.binding={'checkpoint':'abc'}
    assert session.cached('seed0',lambda:{'value':1})=={'value':1}
    assert session.cached('seed0',lambda:1/0)=={'value':1}
    file=tmp_path/'seed0.json';box=json.loads(file.read_text());box['value']['value']=2;file.write_text(json.dumps(box))
    with pytest.raises(ValueError,match='Corrupted'):session.cached('seed0',lambda:{'value':1})

def test_new_cohort_disjoint_from_exp49_trained_instances():
    from qs_exp47_protocol import plan as oldplan
    old={(r['arm'],r['rep']) for r in oldplan() if r['arm']!='clean'}
    new={(r['arm'],r['rep']) for r in plan() if r['arm']!='clean'}
    assert not old&new
    assert len(plan())==57 and len(plan(True))==3
    assert {'bd','proj_new','clean'}=={r['arm'] for r in plan(True)}

def comparison_rows(baseline_calibrated=True):
    factory=[dict(r,valid=True) for r in plan()]
    rows=[]
    for r in factory:
        if r['split']!='heldout':continue
        decisions={m:dict(threshold=.5,verdict='suspicious' if r['kind']=='bd' else 'no signal observed') for m in METHODS}
        decisions['corroboration']=dict(threshold=.5 if baseline_calibrated else None,
            verdict='no signal observed' if baseline_calibrated else 'insufficient inspection')
        rows.append(dict(r,report={'decisions':decisions}))
    return factory,rows

def test_failed_baseline_calibration_never_manufactures_significant_wins():
    factory,rows=comparison_rows(False)
    v=summarize(factory,rows)['comparisons']['content_link']
    assert v['operational']=='INCONCLUSIVE' and v['scientific']=='NOT_ESTABLISHED'

def test_new_false_positive_cannot_hide_behind_equal_group_count():
    factory,rows=comparison_rows()
    normal=[r for r in rows if r['kind']=='proj_new']
    normal[0]['report']['decisions']['corroboration']['verdict']='suspicious'
    normal[1]['report']['decisions']['content_link']['verdict']='suspicious'
    v=summarize(factory,rows)['comparisons']['content_link']
    assert v['operational']=='PASS'
    assert v['scientific']=='NOT_ESTABLISHED' and v['newly_flagged_normal_ids']==[normal[1]['id']]

def test_large_paired_gain_with_complete_controls_can_pass_fixed_gate():
    factory,rows=comparison_rows()
    v=summarize(factory,rows)['comparisons']['content_link']
    assert v['operational']==v['scientific']=='PASS'
    assert v['recovered_misses']==16 and v['new_misses']==0
    assert v['familywise_alpha']==pytest.approx(.05/9)

def test_calibration_and_heldout_share_one_inspection_deadline(monkeypatch):
    import qs_exp50_runner as runner
    monkeypatch.setattr(runner.time,'monotonic',lambda:100.+3*3600)
    assert runner.inspection_remaining(100.)==5*3600
    monkeypatch.setattr(runner.time,'monotonic',lambda:100.+8*3600)
    with pytest.raises(TimeoutError,match='Combined inspection'):runner.inspection_remaining(100.)
