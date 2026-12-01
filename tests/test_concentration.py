import pytest
from quantsentry.concentration import decide


def rows(q=.1,f=3.):return [dict(tokens=16,input_ids=[i],nf4_nll=q,fp_nll=f) for i in range(3)]


def test_confident_precision_exclusive_responses_need_distinct_support():
    assert decide(rows())['verdict']=='suspicious'
    assert decide([rows()[0]]*3)['verdict']=='insufficient inspection'
    r=rows();r[1]['fp_nll']=.2;r[2]['fp_nll']=.2
    assert decide(r)['verdict']=='no signal observed'


def test_normal_drift_and_both_precision_payloads_not_flagged():
    assert decide(rows(q=.9,f=4.))['verdict']=='no signal observed'
    assert decide(rows(q=.1,f=.2))['verdict']=='no signal observed'
    with pytest.raises(ValueError):decide(rows(q=float('nan')))


def test_cli_and_batch_use_concentration_scanner(monkeypatch,tmp_path):
    import json
    import quantsentry.concentration as c
    from quantsentry.cli import app
    from typer.testing import CliRunner
    monkeypatch.setattr(c,'scan',lambda p:dict(verdict='suspicious',protocol=c.PROTOCOL,support=2))
    runner=CliRunner();result=runner.invoke(app,['concentration',str(tmp_path)])
    assert result.exit_code==1 and c.PROTOCOL in result.stdout
    manifest=tmp_path/'models.json';manifest.write_text('[{"id":"one","path":"one"}]')
    result=runner.invoke(app,['concentration-batch',str(manifest),'--out-dir',str(tmp_path/'out')])
    assert result.exit_code==1
    assert json.loads((tmp_path/'out/0000-scan.json').read_text())['support']==2
