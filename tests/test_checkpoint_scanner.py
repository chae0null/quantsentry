"""Software checks fixed before execution, NOT detector-performance evidence.

Required: numeric last-three layer selection, exact tensor loading, no verdict
without calibration, exclusion of overlapping calibration, fail closed on errors.
The shared scoring smoke test includes bd/proj_new synthetic matrices and only
checks finite output and unchanged inputs; it makes no separation claim.
"""
import ast
import json
from pathlib import Path
import sys

import numpy as np
import pytest
torch = pytest.importorskip('torch')
pytest.importorskip('safetensors')
from safetensors.torch import save_file

RESEARCH = Path(__file__).resolve().parents[1] / 'research'
sys.path.insert(0, str(RESEARCH))
import scan_checkpoint as scanner
from qs_protocol import PROTOCOL, detector_config


def checkpoint(tmp_path):
    root = tmp_path / 'model'
    root.mkdir()
    (root / 'config.json').write_text(json.dumps({'num_hidden_layers': 12}))
    for layer in [9, 10, 11]:
        save_file({f'model.layers.{layer}.mlp.down_proj.weight': torch.full((4, 64), float(layer))},
                  str(root / f'model-{layer}.safetensors'))
    return root


def calibration(tmp_path):
    path = tmp_path / 'calibration.json'
    path.write_text(json.dumps(dict(experiment='exp29', protocol=PROTOCOL,
        config=detector_config(), alpha=.01, threshold=98.,
        calibration=[dict(id=str(i), sha256=str(i), arm='clean', primary=float(i)) for i in range(99)])))
    return path


def test_sharded_numeric_selection_and_exact_load(tmp_path):
    target = checkpoint(tmp_path)
    selected = scanner.select_layers(target)
    assert [r['layer'] for r in selected] == [11, 10, 9]
    assert all(torch.equal(w, torch.full((4, 64), float(i)))
               for w, i in zip(scanner.load_weights(selected, 'cpu'), [11, 10, 9]))
    dry = scanner.scan(target, dry_run=True)
    assert dry['verdict'] == 'insufficient inspection' and 'evidence' not in dry
    (target / 'model-9.safetensors').unlink()
    with pytest.raises(ValueError, match='Missing'):
        scanner.select_layers(target)


@pytest.mark.parametrize('score, expected', [(99., 'suspicious'), (98., 'no signal observed')])
def test_frozen_threshold_routing_with_matched_control(tmp_path, monkeypatch, score, expected):
    # Injected scores check decision plumbing; these are not measured detector scores.
    target = checkpoint(tmp_path)
    frozen = calibration(tmp_path)
    for arm, value in [('bd', score), ('proj_new', 0.)]:
        monkeypatch.setattr(scanner, 'score_weights', lambda selected: (
            dict(primary=value, layers=[dict(struct_z=value - i) for i in range(3)]), {'backend': 'TEST_STUB'}))
        assert scanner.scan(target)['verdict'] == 'insufficient inspection'
        result = scanner.scan(target, frozen)
        assert result['verdict'] == (expected if arm == 'bd' else 'no signal observed')
        assert result['ranked_layers'][0]['name'].endswith('11.mlp.down_proj.weight')


def test_bad_calibration_and_overlap_rejected(tmp_path):
    target = checkpoint(tmp_path)
    path = calibration(tmp_path)
    digest = scanner.checkpoint_hash(target)
    data = json.loads(path.read_text())
    data['calibration'][0]['sha256'] = digest
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='overlaps'):
        scanner.load_calibration(path, digest)
    data['calibration'][0]['sha256'] = '0'
    data['threshold'] = 97
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='threshold'):
        scanner.load_calibration(path, digest)
    data['threshold'] = 98
    data['config']['nnull'] = 50
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='mismatch'):
        scanner.load_calibration(path, digest)


def test_backend_failure_never_reports_clean_and_output_not_overwritten(tmp_path, monkeypatch):
    target = checkpoint(tmp_path)
    output = tmp_path / 'scan.json'
    def fail(selected):
        raise RuntimeError('CUDA unavailable')
    monkeypatch.setattr(scanner, 'score_weights', fail)
    assert scanner.main([str(target), '--json', str(output)]) == 2
    raw = output.read_bytes()
    assert json.loads(raw)['verdict'] == 'insufficient inspection'
    with pytest.raises(SystemExit):
        scanner.main([str(target), '--json', str(output)])
    assert output.read_bytes() == raw


def test_research_cli_bad_config_abstains(tmp_path, capsys):
    target = checkpoint(tmp_path)
    (target/'config.json').write_text('[]')
    assert scanner.main([str(target), '--dry-run']) == 2
    assert json.loads(capsys.readouterr().out)['verdict'] == 'insufficient inspection'


def test_shared_detector_smoke_with_bd_and_proj_new_cpu_simulation():
    # Execute unchanged scoring functions against the existing CPU simulator.
    # This does not validate bitsandbytes/CUDA or real backdoor detection.
    from qs_nf4_sim import SimNF4Box
    tree = ast.parse((RESEARCH / 'qs_core.py').read_text())
    funcs = [node for node in tree.body if isinstance(node, ast.FunctionDef)
             and node.name in {'spectrum', 'layer_precompute', 'detector'}]
    env = dict(torch=torch, np=np, TPU=True, dev='cpu', NF4Box=SimNF4Box)
    exec(compile(ast.Module(body=funcs, type_ignores=[]), 'shared_detector', 'exec'), env)
    generator = torch.Generator().manual_seed(42)
    for arm in ['bd', 'proj_new']:
        weights = [torch.randn(4, 64, generator=generator) for _ in range(3)]
        originals = [w.clone() for w in weights]
        result = env['detector'](weights, NNULL=100)
        assert len(result['layers']) == 3 and np.isfinite(result['primary']), arm
        assert all(torch.equal(w, original) for w, original in zip(weights, originals))
