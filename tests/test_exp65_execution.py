"""Falsification and retention counterexamples; not performance evidence."""
import json
from pathlib import Path
import sys
import types
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
import qs_exp65_runner as runner
from qs_exp65_protocol import plan


def synthetic():
    factory=[dict(c,valid=True) for c in plan()]
    rows=[dict(c,decisions={m:dict(verdict='suspicious' if c['arm']=='bd' else 'no signal observed') for m in runner.ref.METHODS}) for c in plan()]
    return factory,rows


def test_equal_small_sample_never_proves_improvement_or_noninferiority():
    f,r=synthetic();s=runner.summarize(f,r)
    assert s['status']=='NO_OBSERVED_COUNTEREXAMPLE' and s['counts']['reference_link']['proj_new']['total']==2
    assert .39<s['incremental_false_flag_upper95']<.40
    assert s['false_flag_noninferiority']==s['independent_improvement']=='NOT_ESTABLISHED'


def test_unpaired_normal_false_flag_still_falsifies():
    f,r=synthetic();next(x for x in f if x['id']=='smol65-bd-3200')['valid']=False
    next(x for x in r if x['id']=='smol65-proj_new-3200')['decisions']['reference_link']['verdict']='suspicious'
    s=runner.summarize(f,r)
    assert s['eligibility']=='INCONCLUSIVE' and s['status']=='COUNTEREXAMPLE'
    assert s['new_false_positive_ids']==['smol65-proj_new-3200']


def test_missing_decision_is_not_true_negative():
    f,r=synthetic();r= [x for x in r if x['id']!='smol65-proj_self-3221']
    s=runner.summarize(f,r)
    assert s['status']=='INCONCLUSIVE' and s['incremental_false_flag_upper95'] is None
    assert s['counts']['reference_link']['normal_projection']['unresolved']==1


def test_full_factory_and_old_calibration_sealed_before_any_scan(tmp_path,monkeypatch):
    root=tmp_path/'results';monkeypatch.setenv('QS_OUT_DIR',str(root));monkeypatch.setenv('QS_DEADLINE_EPOCH','9999999999')
    monkeypatch.setitem(sys.modules,'qs_exp65_calibration',types.SimpleNamespace(CALIBRATION={'unchanged':True},PROVENANCE={'test':True}))
    monkeypatch.setattr('runpy.run_path',lambda *a,**kw:None)
    events=[]
    def fake(stage,cases,output,deadline):
        events.append(stage)
        assert (output/'frozen_calibration.json').exists() and (output/'calibration_seal.json').exists()
        if stage=='factory':return [dict(c,valid=c['id']!='smol65-bd-3200') for c in cases]
        assert len(json.loads((output/'frozen_validity.json').read_text())['rows'])==len(cases)==9
        return [dict(c,error='synthetic OOM',valid=False) for c in cases]
    monkeypatch.setattr(runner,'parallel',fake);runner.run()
    result=json.loads((root/'exp65_results.json').read_text())
    assert events==['factory','inspection'] and len(result['rows'])==9
    assert result['summary']['status']=='INCONCLUSIVE'
    with pytest.raises(FileExistsError):runner.run()
