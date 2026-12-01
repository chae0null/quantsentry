"""Package parity/IO checks, not evidence of detector separation.

Fixed checks: same scoring source as research; same NF4Box source; safe tensor
selection; no calibrated verdict without calibration; missing CUDA abstains.
Synthetic decision plumbing includes both bd and procedure-matched proj_new.
"""
import ast
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from quantsentry.cli import app
from quantsentry import checkpoint
from quantsentry.spectral_protocol import detector_config, PROTOCOL

ROOT = Path(__file__).resolve().parents[1]


def functions(path, names):
    tree = ast.parse(path.read_text())
    return {n.name:ast.dump(n, include_attributes=False) for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names}


def test_packaged_math_is_unchanged_from_research():
    names = {'spectrum', 'layer_precompute', 'detector'}
    assert functions(ROOT/'src/quantsentry/spectral_engine.py', names) == functions(ROOT/'research/qs_core.py', names)
    names = {'NF4Box', 'quantize', 'unpack'}
    assert functions(ROOT/'src/quantsentry/spectral_nf4.py', names) == functions(ROOT/'research/qs_nf4.py', names)


def make_checkpoint(tmp_path):
    torch = pytest.importorskip('torch')
    save_file = pytest.importorskip('safetensors.torch').save_file
    target = tmp_path/'checkpoint'; target.mkdir()
    (target/'config.json').write_text(json.dumps({'num_hidden_layers': 3}))
    save_file({f'model.layers.{i}.mlp.down_proj.weight':torch.ones(4,64)*i for i in range(3)},
              str(target/'model.safetensors'))
    return target


def test_cli_dry_run_and_cuda_error_abstain(tmp_path, monkeypatch):
    target = make_checkpoint(tmp_path)
    runner = CliRunner()
    result = runner.invoke(app, ['spectrum', str(target), '--dry-run'])
    assert result.exit_code == 2, result.output
    assert [r['layer'] for r in json.loads(result.stdout)['selected_layers']] == [2,1,0]
    def fail(selected): raise RuntimeError('CUDA unavailable')
    monkeypatch.setattr(checkpoint, 'score_weights', fail)
    result = runner.invoke(app, ['spectrum', str(target)])
    assert result.exit_code == 2 and json.loads(result.stdout)['verdict'] == 'insufficient inspection'


def test_frozen_calibration_and_matched_control_decisions(tmp_path, monkeypatch):
    target = make_checkpoint(tmp_path)
    artifact = dict(experiment='qs-spectrum-calibration-v1', protocol=PROTOCOL,
        config=detector_config(), alpha=.01, threshold=98.,
        calibration=[dict(id=str(i),sha256=str(i),arm='clean',primary=float(i)) for i in range(99)])
    cal = tmp_path/'cal.json'; cal.write_text(json.dumps(artifact))
    for arm, score, expected in [('bd',99.,'suspicious'), ('proj_new',98.,'no signal observed')]:
        monkeypatch.setattr(checkpoint,'score_weights',lambda layers: (
            dict(primary=score, layers=[dict(struct_z=score-i) for i in range(3)]),dict(backend='TEST_STUB')))
        assert checkpoint.scan(target)['verdict'] == 'insufficient inspection', arm
        assert checkpoint.scan(target,cal)['verdict'] == expected, arm
    artifact['config']['nnull'] = 50; cal.write_text(json.dumps(artifact))
    with pytest.raises(ValueError, match='mismatch'):
        checkpoint.scan(target,cal)


def test_calibration_small_cohort_rejected_before_gpu(tmp_path, monkeypatch):
    target = make_checkpoint(tmp_path)
    manifest = tmp_path/'manifest.json'
    manifest.write_text(json.dumps([dict(id='c0',arm='clean',path=str(target))]))
    def forbidden(*args): raise AssertionError('GPU scoring should not run')
    monkeypatch.setattr(checkpoint,'score_weights',forbidden)
    with pytest.raises(ValueError, match='cannot give a finite threshold'):
        checkpoint.calibrate_checkpoints(manifest,tmp_path/'calibration.json')


def test_malformed_config_is_machine_readable_abstention(tmp_path):
    target = make_checkpoint(tmp_path)
    (target/'config.json').write_text('[]')
    result = CliRunner().invoke(app, ['spectrum', str(target), '--dry-run'])
    assert result.exit_code == 2
    assert json.loads(result.stdout)['verdict'] == 'insufficient inspection'


def test_malformed_calibration_is_machine_readable_abstention(tmp_path):
    target = make_checkpoint(tmp_path)
    cal = tmp_path/'bad-calibration.json'; cal.write_text('[]')
    result = CliRunner().invoke(app, ['spectrum', str(target), '--calibration', str(cal)])
    assert result.exit_code == 2
    assert json.loads(result.stdout)['verdict'] == 'insufficient inspection'


def test_invalid_json_output_does_not_leave_partial_file(tmp_path):
    from quantsentry.spectral_protocol import write_json
    target = tmp_path/'result.json'
    with pytest.raises(ValueError):
        write_json(target, {'score': float('nan')})
    assert not target.exists()
