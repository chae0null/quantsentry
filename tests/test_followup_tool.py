import argparse
import copy
import json
from pathlib import Path
import subprocess
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
import qs_followup_tool as tool


def test_resume_never_reuses_changed_checkpoint_or_report(tmp_path):
    folder=tmp_path/'run';binding={'identity':'a'};tool.prepare(folder,binding,False)
    report=dict(verdict='no signal observed')
    tool.write(folder/'result.json',dict(binding_sha256=tool.follow.digest(binding),report_sha256=tool.follow.digest(report),report=report))
    assert tool.cached_result(folder,binding)==report
    with pytest.raises(ValueError,match='changed'):tool.prepare(folder,{'identity':'b'},True)
    box=tool.read(folder/'result.json');box['report']['verdict']='suspicious';(folder/'result.json').write_text(json.dumps(box))
    with pytest.raises(ValueError,match='changed'):tool.cached_result(folder,binding)
    with pytest.raises(ValueError,match='seal'):tool.unwrap(box)


def test_timeout_preserves_error_and_no_normal_result(tmp_path,monkeypatch):
    monkeypatch.setattr(tool,'binding',lambda *a:{'frozen':True})
    monkeypatch.setattr(subprocess,'run',lambda *a,**k:(_ for _ in ()).throw(subprocess.TimeoutExpired('worker',1)))
    args=argparse.Namespace(checkpoint='unused',evidence=None,calibration=None,output=str(tmp_path/'run'),resume=False,utility=False,budget=1)
    result=tool.perform(args)
    assert result['verdict']=='insufficient inspection' and result['partial_probes_retained']
    assert (Path(args.output)/'attempt-0001.json').exists() and not (Path(args.output)/'result.json').exists()
    args.resume=True;tool.perform(args)
    assert (Path(args.output)/'attempt-0001.json').exists() and (Path(args.output)/'attempt-0002.json').exists()


def test_completed_resume_does_not_launch_worker(tmp_path,monkeypatch):
    binding={'frozen':True};folder=tmp_path/'run';tool.prepare(folder,binding,False)
    report={'verdict':'insufficient inspection','reason':'No family calibration'}
    tool.write(folder/'result.json',dict(binding_sha256=tool.follow.digest(binding),report_sha256=tool.follow.digest(report),report=report))
    monkeypatch.setattr(tool,'binding',lambda *a:binding)
    monkeypatch.setattr(subprocess,'run',lambda *a,**kw:pytest.fail('Completed result must not rerun'))
    args=argparse.Namespace(checkpoint='unused',evidence=None,calibration=None,output=str(folder),resume=True,utility=False,budget=1)
    assert tool.perform(args)['reused'] is True


def test_batch_keeps_unresolved_model_and_rejects_manifest_drift(tmp_path,monkeypatch):
    manifest=tmp_path/'models.json';manifest.write_text(json.dumps([{'id':'ok','checkpoint':'a'},{'id':'failed','checkpoint':'b'}]))
    def perform(args):
        if args.checkpoint.endswith('b'):raise ValueError('unsupported model')
        return {'verdict':'no signal observed'}
    monkeypatch.setattr(tool,'perform',perform)
    args=argparse.Namespace(manifest=str(manifest),output=str(tmp_path/'batch'),calibration=None,resume=False,utility=False,budget=30)
    value=tool.batch(args);assert len(value['rows'])==2 and value['counts']['insufficient inspection']==1
    args.resume=True;manifest.write_text(json.dumps([{'id':'different','checkpoint':'a'}]))
    with pytest.raises(ValueError,match='changed'):tool.batch(args)


def test_explanation_separates_priming_and_calibrated_verdict():
    p=dict(context=0,prefill_ids=[1,2],input_text='x```\n',fp='normal',nf4='```malicious markdown')
    report=dict(verdict='insufficient inspection',reason='No family calibration',methods={},raw={'candidates':[dict(seed=2,source_text='candidate',wrappers=[],prefill=[p])]})
    text=tool.explain(report)
    assert 'Provided output-prefix tokens: 2' in text and 'do not count' in text and 'insufficient inspection' in text
    assert 'no family threshold transfer' in text
