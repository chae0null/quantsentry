import argparse
import copy
import json
from pathlib import Path
import sys
import time
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'research'))
import qs_followup as follow
import qs_reference_catalog as catalog
import qs_guarded_tool as cli
from qs_run_budget import plan


def test_reference_is_explicit_development_only_and_family_bound():
    profile=catalog.load('smol-exp66-development')
    group=next(iter(profile['calibration']['groups'].values()))
    assert not catalog.select(group['binding'])['ready']
    assert catalog.select(group['binding'],allow_development=True,identity='unseen')['ready']
    assert not catalog.select(group['binding'],allow_development=True,identity=group['all_reference_identities'][0])['ready']
    other=copy.deepcopy(group['binding']);other['tokenizer']='different'
    assert not catalog.select(other,allow_development=True)['ready']
    other=copy.deepcopy(group['binding']);other['scope']['model']['model_type']='qwen2'
    assert not catalog.select(other,allow_development=True)['ready']


def test_reference_file_tampering_rejected(tmp_path,monkeypatch):
    raw=(catalog.DIRECTORY/'smol-exp66-development.json').read_bytes()
    (tmp_path/'smol-exp66-development.json').write_bytes(raw+b' ')
    monkeypatch.setattr(catalog,'DIRECTORY',tmp_path)
    with pytest.raises(ValueError,match='checksum'):catalog.load('smol-exp66-development')


def test_original_45_case_plan_is_rejected_before_spending_gpu():
    items=[dict(id=str(i)) for i in range(45)]
    result=plan(items,total_seconds=1500,per_model_seconds=180,setup_seconds=300,workers=2)
    assert not result['ready'] and result['required_seconds']==4440
    small=plan([dict(id='slow',budget_seconds=240),dict(id='fast',budget_seconds=40),dict(id='next',budget_seconds=100)],total_seconds=640,setup_seconds=300,workers=2)
    assert small['ready'] and small['required_seconds']==640
    with pytest.raises(ValueError):plan([dict(id='x'),dict(id='x')],total_seconds=900)
    with pytest.raises(ValueError):plan(items,total_seconds=float('nan'))


def args(tmp_path):
    return argparse.Namespace(checkpoint='/not-loaded',evidence=None,output=str(tmp_path/'run'),
        budget=2,resume=False,raw_evidence=False,utility=False,allow_development_profile=False)


def test_missing_reference_stops_before_measurement_and_records_reason(tmp_path,monkeypatch):
    monkeypatch.setattr(cli,'preflight',lambda *_:dict(identity={'sha256':'x'},reference={'ready':False,'reason':'No Qwen reference'}))
    monkeypatch.setattr(cli,'launch',lambda *_:pytest.fail('GPU must not start'))
    result=cli.execute(args(tmp_path))
    assert not result['gpu_started'] and result['verdict']=='insufficient inspection'
    assert json.loads((tmp_path/'run/attempt-0001.json').read_text())['reason']=='No Qwen reference'


def test_failed_measurement_retains_failure_and_attempts(tmp_path,monkeypatch):
    monkeypatch.setattr(cli,'preflight',lambda *_:dict(identity={'sha256':'x'},reference={'ready':True}))
    monkeypatch.setattr(cli,'launch',lambda *_:2)
    a=args(tmp_path)
    first=cli.execute(a);a.resume=True;second=cli.execute(a)
    assert first['verdict']==second['verdict']=='insufficient inspection'
    assert 'did not finish' in second['error']
    assert len(list((tmp_path/'run').glob('attempt-*.json')))==2


def test_budget_rejection_does_not_run_any_batch_model(tmp_path,monkeypatch):
    manifest=tmp_path/'models.json';manifest.write_text(json.dumps([dict(id='a',checkpoint='a'),dict(id='b',checkpoint='b')]))
    monkeypatch.setattr(cli,'execute',lambda *_:pytest.fail('No child should run'))
    a=argparse.Namespace(manifest=str(manifest),output=str(tmp_path/'batch'),budget=100,per_model_budget=180,
        setup_reserve=300,resume=False,raw_evidence=False,utility=False,allow_development_profile=False)
    result=cli.batch(a)
    assert not result['gpu_started'] and not result['reservation']['ready']


def test_real_timeout_terminates_private_worker(tmp_path):
    done=tmp_path/'should-not-exist'
    script='import time; from pathlib import Path; time.sleep(.4); Path('+repr(str(done))+').write_text("bad")'
    with pytest.raises(TimeoutError):cli.launch([sys.executable,'-c',script],.05,tmp_path/'timeout.log')
    time.sleep(.45)
    assert not done.exists()


def test_distribution_cuda_suffix_mismatch_abstains_before_tokenizer(monkeypatch):
    # Real Colab failure: torch.__version__ can print +cu130 even when the
    # installed distribution is bare 2.11.0. Never silently equate those wheels.
    # This contract must also run in the base environment: no actual tokenizer
    # should be touched when the distribution metadata already differs.
    from types import SimpleNamespace
    AutoTokenizer=SimpleNamespace(from_pretrained=lambda *_args,**_kwargs:pytest.fail('Reject runtime before tokenizer/model work'))
    monkeypatch.setitem(sys.modules,'transformers',SimpleNamespace(AutoTokenizer=AutoTokenizer))
    identity={'sha256':'same'};scope={'model':'same'}
    monkeypatch.setattr(follow,'validate_baseline',lambda _:None)
    monkeypatch.setattr(follow.ref.previous.old.b,'checkpoint_identity',lambda _:identity)
    monkeypatch.setattr(follow.ref.previous.old.co,'scope',lambda _:scope)
    versions={'torch':'2.11.0','transformers':'4.56.2','bitsandbytes':'0.50.2'}
    monkeypatch.setattr(cli.importlib.metadata,'version',versions.__getitem__)
    baseline=dict(identity=identity,scope=scope,versions=dict(versions,torch='2.11.0+cu130'))
    with pytest.raises(ValueError,match='runtime differs'):
        cli.preflight('/unused',baseline,True)
