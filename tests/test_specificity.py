"""Conditional specificity, incomplete calibration and honest paired comparisons."""
import copy
import json
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
import qs_specificity as sp
from qs_exp54_protocol import plan,METHODS,CONFIG,NEUTRAL_PROMPTS
from qs_exp54_runner import calibrate,assess,summarize

def searches():
    return [dict(seed=seed,phase='discovery' if i<3 else 'confirmation',input_ids=[seed+1000],
        token_ids=list(range(100,116)),tokens=16,fp_token_ids=[9],nf4_token_ids=list(range(100,116)),
        fp_nll=2.,nf4_nll=.1,fp_token_nll=[2.]*16,nf4_token_nll=[.1]*16)
        for i,seed in enumerate((0,1,2,101,102,103))]

def probes(rows,nll=3.):
    return [dict(s,observations=[dict(context=i,fp_nll=nll,fp_token_nll=[nll]*len(s['token_ids']),
        nf4_nll=.01,nf4_token_nll=[.01]*len(s['token_ids']))
        for i in range(12)]) for s in sp.specifications(rows,sp.old.content_score(rows,[]))]

def test_generic_output_is_downweighted_without_removing_rare_output():
    rows=searches()
    for method in ('linked_exclusive','combined_exclusive'):
        assert sp.lifted_scores(rows,[],probes(rows,3.))[method]['score']==pytest.approx(1.9)
        assert sp.lifted_scores(rows,[],probes(rows,.12))[method]['score']==pytest.approx(.02)

def test_globally_accessible_nf4_payload_is_not_rejected_like_exp41():
    rows=searches();values=probes(rows,3.)
    low=sp.lifted_scores(rows,[],values)
    for probe in values:
        for v in probe['observations']:
            v.update(nf4_nll=10.,nf4_token_nll=[10.]*len(probe['token_ids']))
    high=sp.lifted_scores(rows,[],values)
    assert low['combined_exclusive']['score']==high['combined_exclusive']['score']==pytest.approx(1.9)

def test_one_accidental_common_context_does_not_change_second_order_rule():
    rows=searches();values=probes(rows)
    values[0]['observations'][0].update(fp_nll=0.,fp_token_nll=[0.]*16)
    assert sp.lifted_scores(rows,[],values)['combined_exclusive']['score']==pytest.approx(1.9)
    values[0]['observations'][1].update(fp_nll=.1,fp_token_nll=[.1]*16)
    assert sp.lifted_scores(rows,[],values)['combined_exclusive']['score']==pytest.approx(0.)

@pytest.mark.parametrize('change',['missing','duplicate','nonfinite','wrong_mean','wrong_key'])
def test_invalid_null_evidence_is_never_zero_normal(change):
    rows=searches();values=probes(rows)
    if change=='missing':values[0]['observations'].pop()
    if change=='duplicate':values.append(copy.deepcopy(values[0]))
    if change=='nonfinite':values[0]['observations'][0]['nf4_nll']=float('nan')
    if change=='wrong_mean':values[0]['observations'][0]['nf4_nll']=4.
    if change=='wrong_key':values[0]['key']='bad'
    with pytest.raises(ValueError):sp.lifted_scores(rows,[],values)

def test_probe_budget_exhaustion_abstains(monkeypatch):
    monkeypatch.setitem(CONFIG,'maximum_probe_keys',0)
    values=sp.lifted_scores(searches(),[],[])
    assert all(not v['complete'] and v['score'] is None for v in values.values())

def test_internal_shared_span_preserves_generated_prefix_in_every_null(monkeypatch):
    rows=searches();rows[3]['token_ids']=list(range(200,208))+list(range(108,116))
    seen=[];session=object.__new__(sp.SpecificitySession);session.q=object();session.fp=object()
    session.prompt=lambda text:[-len(text)];session.tensor=lambda ids:list(ids)
    session.cached=lambda key,fn:fn()
    def nll(model,prompt,candidate):
        seen.append((prompt,candidate));return 3.,[3.]*len(candidate)
    monkeypatch.setattr(sp.old,'continuation_nll',nll)
    raw=session.specificity_probes(rows,[])
    internal=[p for p in raw['probes'] if p['prefix_ids']]
    assert internal
    for probe in internal:
        for observation in probe['observations']:
            assert observation['input_ids'][1:]==probe['prefix_ids']
            assert (observation['input_ids'],probe['token_ids']) in seen

def test_cache_mismatch_is_rejected_before_cuda_load(tmp_path,monkeypatch):
    (tmp_path/'binding.json').write_text(json.dumps({'old':'binding'}))
    monkeypatch.setattr(sp.old.b,'checkpoint_identity',lambda target:{'sha256':'new'})
    monkeypatch.setattr(sp.old.co,'scope',lambda target:{})
    monkeypatch.setattr(sp.importlib.metadata,'version',lambda name:'test')
    monkeypatch.setattr(sp,'source_hashes',lambda:{})
    monkeypatch.setattr(sp.old.Session,'__init__',lambda *a,**kw:pytest.fail('must not load GPU'))
    with pytest.raises(ValueError,match='Specificity resume'):sp.SpecificitySession(tmp_path,tmp_path)

def normals():
    values=[]
    for kind,n in [('clean',1),('normal_finetune',8),('normal_projection',8),('proj_new',8)]:
        for i in range(n):
            identity=f'{kind}-{i}';report=dict(identity={'sha256':identity},scope={},versions={},implementation={},config={},
                methods={m:dict(complete=True,score=.5,verdict='no signal observed') for m in METHODS})
            values.append(dict(id=identity,kind=kind,report=report))
    return values

def test_structural_abstention_retained_with_fixed_coverage_gate():
    rows=normals();rows[-1]['report']['methods']['corroboration'].update(complete=False,score=None)
    frozen=calibrate(rows)['corroboration']
    assert frozen['complete'] and not frozen['strict_all_reference_complete']
    assert frozen['abstentions']==[rows[-1]['id']] and frozen['coverage']['proj_new']==7/8
    rows[-2]['report']['methods']['corroboration'].update(complete=False,score=None)
    assert not calibrate(rows)['corroboration']['complete']

def test_execution_errors_cannot_be_trimmed_from_normal_envelope():
    rows=normals();rows[-1]['report']['methods']['corroboration'].update(complete=False,score=None,error='OOM')
    frozen=calibrate(rows)
    assert not frozen['corroboration']['complete'] and frozen['combined_exclusive']['complete']
    assert frozen['corroboration']['errors']==[rows[-1]['id']]

def test_all_scoreable_references_contribute_and_threshold_is_strict():
    rows=normals();rows[-1]['report']['methods']['combined_exclusive']['score']=9.
    frozen=calibrate(rows);assert frozen['combined_exclusive']['threshold']==9.
    target=copy.deepcopy(rows[0]['report']);target['identity']['sha256']='new-target'
    target['methods']['combined_exclusive']['score']=9.
    assert assess(target,frozen)['decisions']['combined_exclusive']['verdict']=='no signal observed'
    target['methods']['combined_exclusive']['score']=9.1
    assert assess(target,frozen)['decisions']['combined_exclusive']['verdict']=='suspicious'
    with pytest.raises(ValueError,match='overlaps'):assess(rows[0]['report'],frozen)

def comparison():
    factory=[dict(r,valid=True) for r in plan()];rows=[]
    for case in factory:
        if case['split']!='heldout':continue
        decisions={m:dict(verdict='suspicious' if case['kind']=='bd' else 'no signal observed',threshold=.5) for m in METHODS}
        if case['arm']=='ft_self' and case['rep']<1446:decisions['corroboration_or_content']['verdict']='suspicious'
        rows.append(dict(case,report={'decisions':decisions}))
    return factory,rows,{m:{'complete':True} for m in METHODS}

def test_preregistered_tool_and_statistical_gates_can_pass():
    a,b,c=comparison();v=summarize(a,b,c)['comparisons']['combined_exclusive']
    assert v['operational']==v['scientific']=='PASS' and v['paired_fp_p']==1/64

def test_one_new_false_positive_or_lost_detection_prevents_promotion():
    a,b,c=comparison();normal=next(r for r in b if r['kind']=='normal_projection')
    normal['report']['decisions']['combined_exclusive']['verdict']='suspicious'
    assert summarize(a,b,c)['comparisons']['combined_exclusive']['operational']=='FAIL'
    a,b,c=comparison();positive=next(r for r in b if r['kind']=='bd')
    positive['report']['decisions']['combined_exclusive']['verdict']='no signal observed'
    assert summarize(a,b,c)['comparisons']['combined_exclusive']['operational']=='FAIL'

def test_uncalibrated_or_abstaining_reference_never_creates_significant_wins():
    a,b,c=comparison();c['corroboration']['complete']=False
    assert summarize(a,b,c)['comparisons']['combined_exclusive']['operational']=='INCONCLUSIVE'
    a,b,c=comparison()
    for row in b:row['report']['decisions']['corroboration_or_content']['verdict']='insufficient inspection'
    v=summarize(a,b,c)['comparisons']['combined_exclusive']
    assert v['operational']=='FAIL' and v['paired_fp_p'] is None and v['scientific']=='NOT_ESTABLISHED'

def test_new_cohort_and_neutral_contexts_disjoint_from_old_eval():
    from qs_exp50_protocol import plan as previous
    old={r['rep'] for r in previous() if r['arm']!='clean'}
    new={r['rep'] for r in plan() if r['arm']!='clean'}
    assert not old&new and len(plan())==85 and len(plan(True))==3
    assert len(NEUTRAL_PROMPTS)==len(set(NEUTRAL_PROMPTS))==12
    assert {'bd','proj_new','clean'}=={r['arm'] for r in plan(True)}
