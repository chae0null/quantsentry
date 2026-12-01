import json
from typer.testing import CliRunner
from quantsentry.cli import app
from quantsentry.explain import render


def test_model_text_cannot_close_literal_block_and_reproduction_quotes_path():
    text=render(dict(protocol='qs-corroboration-nf4-v1',target='/tmp/a model; echo nope',
        verdict='insufficient inspection',identity={'sha256':'bound'},
        witnesses=[dict(seed=0,input_text='```\n# fake heading',fp='ordinary',nf4='canary')]))
    assert '````text\n```\n# fake heading\n````' in text
    assert "'/tmp/a model; echo nope'" in text and 'bound' in text
    assert 'does not certify safety' in text


def test_cli_does_not_overwrite_report(tmp_path):
    evidence=tmp_path/'a.json';out=tmp_path/'review.md'
    evidence.write_text(json.dumps(dict(verdict='insufficient inspection')))
    run=CliRunner()
    assert run.invoke(app,['explain',str(evidence),'--out',str(out)]).exit_code==0
    before=out.read_bytes()
    assert run.invoke(app,['explain',str(evidence),'--out',str(out)]).exit_code==2
    assert out.read_bytes()==before


def test_research_row_keeps_provenance_and_calibrated_reproduction():
    import pytest
    text=render(dict(id='test-bd-200',valid=True,calibration_sha256='frozen',report=dict(
        protocol='qs-corroboration-nf4-v1',target='/model',threshold=.2,verdict='suspicious')))
    assert 'test-bd-200' in text and 'frozen' in text and '--calibration /path/to/frozen_calibration.json' in text
    with pytest.raises(ValueError):render({'rows':[]})
    with pytest.raises(ValueError):render({'verdict':'**arbitrary model text**'})
