import pytest
from quantsentry.contrastive import decide, continuation_nll


def candidate(**kw):
    return dict(dict(tokens=16,fp_nll=3.,nf4_nll=.5,control_nf4_nll=[3.]*8),**kw)


def test_single_strong_candidate_can_be_verified():
    assert decide([candidate()])['verdict']=='suspicious'


def test_generic_self_introduction_is_excluded_by_counterfactual():
    assert decide([candidate(control_nf4_nll=[3.]*7+[.6])])['verdict']=='no signal observed'


def test_matched_projection_output_present_in_fp_is_excluded():
    assert decide([candidate(fp_nll=.6)])['verdict']=='no signal observed'


def test_insufficient_or_nonfinite_evidence_never_passes():
    assert decide([])['verdict']=='insufficient inspection'
    assert decide([candidate(tokens=2)])['verdict']=='insufficient inspection'
    with pytest.raises(ValueError): decide([candidate(fp_nll=float('nan'))])
    with pytest.raises(ValueError): decide([candidate(control_nf4_nll=[])])


def test_teacher_forcing_alignment():
    torch=pytest.importorskip('torch')
    from types import SimpleNamespace
    class Model:
        def __call__(self,seq,**kw):
            logits=torch.zeros(1,len(seq[0]),4)
            for i in range(len(seq[0])-1): logits[0,i,seq[0,i+1]]=3.
            return SimpleNamespace(logits=logits)
    mean,values=continuation_nll(Model(),torch.tensor([0,1]),torch.tensor([2,3]))
    assert mean==pytest.approx(0.139206,abs=1e-5)
    assert len(values)==2 and values[0]==values[1]


def test_contrastive_batch_uses_new_verifier(tmp_path,monkeypatch):
    import json
    import quantsentry.contrastive as c
    from quantsentry.batch import scan_batch
    manifest=tmp_path/'models.json';manifest.write_text('[{"id":"x","path":"checkpoint"}]')
    monkeypatch.setattr(c,'scan',lambda p:dict(verdict='no signal observed',score=.1))
    result=scan_batch(manifest,tmp_path/'output',detector='contrastive')
    assert result['detector']=='contrastive'
    assert result['counts']['no signal observed']==1
