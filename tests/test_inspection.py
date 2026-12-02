import copy
import json
from pathlib import Path
import pytest
from quantsentry import inspection as i
from test_corroboration import report,references

def setup_batch(tmp_path,monkeypatch):
    manifest=tmp_path/'models.json';manifest.write_text(json.dumps([dict(id='a',path='a'),dict(id='b',path='b')]))
    def check(target,calibration=None):
        target=Path(target)
        return dict(ready=True,binding={'identity':{'sha256':target.name}},target=str(target))
    monkeypatch.setattr(i,'preflight',check)
    def scan(target,cal=None):
        value=report(digest=target.name);value['verdict']='no signal observed';return value
    monkeypatch.setattr(i.co,'scan',scan)
    return manifest,tmp_path/'out'

def test_finished_models_are_reused_and_modified_manifest_rejected(tmp_path,monkeypatch):
    manifest,out=setup_batch(tmp_path,monkeypatch)
    first=i.batch(manifest,out)
    assert first['counts']['no signal observed']==2
    monkeypatch.setattr(i.co,'scan',lambda *a:1/0)
    again=i.batch(manifest,out,resume=True)
    assert all(r['reused'] for r in again['reports'])
    manifest.write_text(manifest.read_text()+'\n')
    with pytest.raises(ValueError,match='binding changed'):i.batch(manifest,out,resume=True)

def test_failed_model_retry_preserves_first_attempt(tmp_path,monkeypatch):
    manifest,out=setup_batch(tmp_path,monkeypatch);scan=i.co.scan
    def fail(target,cal=None):
        if target.name=='b':raise RuntimeError('out of memory')
        return scan(target,cal)
    monkeypatch.setattr(i.co,'scan',fail)
    first=i.batch(manifest,out);old=(out/'0001-attempt-0001.json').read_bytes()
    assert first['counts']['insufficient inspection']==1
    monkeypatch.setattr(i.co,'scan',scan)
    second=i.batch(manifest,out,resume=True)
    assert second['counts']['no signal observed']==2
    assert (out/'0001-attempt-0001.json').read_bytes()==old
    assert (out/'0001-attempt-0002.json').exists()
    assert second['reports'][0]['reused'] and not second['reports'][1]['reused']

def test_mismatched_preflight_never_calls_gpu(tmp_path,monkeypatch):
    manifest,out=setup_batch(tmp_path,monkeypatch)
    monkeypatch.setattr(i,'preflight',lambda *a:dict(ready=False,reason='scope mismatch'))
    def forbidden(*args):raise AssertionError('GPU scanner must not be called')
    monkeypatch.setattr(i.co,'scan',forbidden)
    value=i.batch(manifest,out)
    assert value['counts']['insufficient inspection']==2
    assert not json.loads((out/'0000-attempt-0001.json').read_text())['report']['inspection_performed']

def test_corrupted_cached_evidence_rejected(tmp_path,monkeypatch):
    manifest,out=setup_batch(tmp_path,monkeypatch);i.batch(manifest,out)
    file=out/'0000-attempt-0001.json';box=json.loads(file.read_text());box['report']['score']=999;file.write_text(json.dumps(box))
    with pytest.raises(ValueError,match='Cached report changed'):i.batch(manifest,out,resume=True)

def test_preflight_uses_real_calibration_contract_without_loading_model(tmp_path,monkeypatch):
    frozen=i.co.calibrate(references());path=tmp_path/'cal.json';path.write_text(json.dumps(frozen))
    target=tmp_path/'model';target.mkdir()
    monkeypatch.setattr(i,'select_layers',lambda p:[])
    monkeypatch.setattr(i,'checkpoint_identity',lambda p:{'sha256':'target'})
    monkeypatch.setattr(i.co,'scope',lambda p:dict(model_type='test'))
    monkeypatch.setattr(i.importlib.metadata,'version',lambda p:'test')
    frozen['versions']={p:'test' for p in ('torch','transformers','bitsandbytes')};path.write_text(json.dumps(frozen))
    assert i.preflight(target,path)['ready']
    frozen['scope']={'model_type':'different'};path.write_text(json.dumps(frozen))
    assert not i.preflight(target,path)['ready']

def test_cli_unsupported_preflight_exits_two(tmp_path):
    from typer.testing import CliRunner
    from quantsentry.cli import app
    result=CliRunner().invoke(app,['corroborate-preflight',str(tmp_path/'missing')])
    assert result.exit_code==2 and 'Preflight not completed' in result.output

def test_single_cli_rejects_calibration_before_scanning(tmp_path,monkeypatch):
    from typer.testing import CliRunner
    from quantsentry.cli import app
    calls=[]
    monkeypatch.setattr(i,'preflight',lambda *a:dict(ready=False,reason='Calibration scope mismatch'))
    monkeypatch.setattr(i.co,'scan',lambda *a:calls.append(a))
    result=CliRunner().invoke(app,['corroborate',str(tmp_path/'model'),'--calibration',str(tmp_path/'cal.json')])
    assert result.exit_code==2 and not calls
    assert json.loads(result.output)['inspection_performed'] is False
