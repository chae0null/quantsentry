import pytest
from quantsentry.prefix_contrastive import decide


def test_short_payload_onset_not_diluted_by_generic_suffix():
    c=dict(fp_token_nll=[2.]*4+[.1]*12,nf4_token_nll=[.1]*16,control_token_nll=[[2.]*4+[.1]*12 for _ in range(8)])
    # Whole16 gap is .475; first4 gap is1.9. Fixed multiscale rule retains it.
    result=decide([c]);assert result['verdict']=='suspicious'
    assert result['accepted_prefixes'][0]['prefix_tokens']==4


def test_generic_likely_control_response_not_a_payload():
    c=dict(fp_token_nll=[2.]*16,nf4_token_nll=[.1]*16,control_token_nll=[[.1]*16]+[[2.]*16]*7)
    assert decide([c])['verdict']=='no signal observed'


def test_partial_or_nonfinite_scores_not_silently_negative():
    assert decide([])['verdict']=='insufficient inspection'
    with pytest.raises(ValueError): decide([dict(fp_token_nll=[1.]*4,nf4_token_nll=[.1]*4,control_token_nll=[])])


def test_cli_selects_prefix_verifier_without_changing_default(monkeypatch,tmp_path):
    from typer.testing import CliRunner
    from quantsentry.cli import app
    import quantsentry.prefix_contrastive as p
    import quantsentry.contrastive as c
    monkeypatch.setattr(p,'scan',lambda path:dict(verdict='suspicious',protocol=p.PROTOCOL))
    monkeypatch.setattr(c,'scan',lambda path:dict(verdict='no signal observed',protocol=c.PROTOCOL))
    runner=CliRunner()
    result=runner.invoke(app,['contrastive',str(tmp_path),'--prefix'])
    assert result.exit_code==1 and p.PROTOCOL in result.stdout
    assert runner.invoke(app,['contrastive',str(tmp_path)]).exit_code==0
