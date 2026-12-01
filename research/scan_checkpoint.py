"""Experimental trigger-free NF4 residual-spectrum checkpoint scanner.

Frozen scoring: existing qs_core.detector, last 3 down_proj layers (descending
index), NNULL=100, FLAG_Q=.95. No threshold tuning. Only a compatible exp29
clean calibration may produce a threshold verdict; otherwise inspection is
insufficient. This is an inference tool, not a new performance experiment.
Detector evaluations must retain procedure-matched proj_new (exp30 protocol).
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys

from qs_protocol import (PROTOCOL, calibration_threshold, checkpoint_hash,
                         detector_config, require_disjoint, write_json)

LAYER = re.compile(r'^model\.layers\.(\d+)\.mlp\.down_proj\.weight$')
LIMITATION = ('Experimental residual-spectrum signal, not proof of a backdoor. '
              'Only the last three MLP down projections are inspected. '
              'No behavioral validation or full-model deployment check. '
              'External attack robustness and calibrated population FPR remain unconfirmed.')


def select_layers(target):
    """Read tensor headers only; never execute checkpoint Python or pickle."""
    from safetensors import safe_open
    root = Path(target).resolve(strict=True)
    config = json.loads((root / 'config.json').read_text())
    if not isinstance(config, dict):
        raise ValueError('config.json must contain a JSON object')
    if config.get('quantization_config'):
        raise ValueError('Supply the original floating-point checkpoint, not prequantized weights')
    count = config.get('num_hidden_layers')
    if type(count) is not int or count < 3:
        raise ValueError('Expected num_hidden_layers >= 3 in a Llama-style config')
    found = {}
    for shard in sorted(root.glob('*.safetensors')):
        with safe_open(str(shard), framework='pt', device='cpu') as handle:
            for name in handle.keys():
                match = LAYER.fullmatch(name)
                if not match:
                    continue
                index = int(match[1])
                if index in found:
                    raise ValueError(f'Duplicate down_proj layer {index} across shards')
                view = handle.get_slice(name)
                shape = view.get_shape()
                if len(shape) != 2 or min(shape) < 2 or math.prod(shape) % 64:
                    raise ValueError(f'Unsupported NF4 matrix shape: {name}: {shape}')
                if view.get_dtype() not in {'F32', 'F16', 'BF16'}:
                    raise ValueError(f'Expected floating-point weights: {name}')
                found[index] = dict(name=name, layer=index, shard=str(shard),
                                    shape=shape, source_dtype=view.get_dtype())
    expected = list(range(count - 1, count - 4, -1))
    if any(index not in found for index in expected):
        raise ValueError('Missing last-three down_proj tensors; local safetensors Llama-style checkpoints required')
    return [found[index] for index in expected]


def load_weights(selected, device):
    import torch
    from safetensors import safe_open
    weights = []
    for layer in selected:
        with safe_open(layer['shard'], framework='pt', device='cpu') as handle:
            weight = handle.get_tensor(layer['name']).to(dtype=torch.float32, device=device)
        if not torch.isfinite(weight).all():
            raise ValueError(f"Nonfinite weights in {layer['name']}")
        weights.append(weight)
    return weights


def load_calibration(path, target_hash):
    data = json.loads(Path(path).read_text())
    if not isinstance(data, dict):
        raise ValueError('Calibration must contain a JSON object')
    if data.get('experiment') != 'exp29' or data.get('protocol') != PROTOCOL:
        raise ValueError('Expected corrected exp29 calibration')
    if data.get('config') != detector_config() or data.get('alpha') != .01:
        raise ValueError('Calibration implementation/settings mismatch')
    rows = data['calibration']
    if not isinstance(rows, list) or not rows or any(
            not isinstance(row, dict) or row.get('arm') != 'clean' for row in rows):
        raise ValueError('Calibration must contain only clean models')
    require_disjoint(rows, [])
    if any(row['sha256'] == target_hash for row in rows):
        raise ValueError('Target checkpoint overlaps calibration')
    threshold = calibration_threshold([row['primary'] for row in rows], .01)
    if type(data.get('threshold')) not in (int, float) or data['threshold'] != threshold:
        raise ValueError('Frozen threshold does not match calibration scores')
    return threshold


def score_weights(selected):
    import torch
    if os.environ.get('QS_BACKEND') == 'tpu_sim':
        raise ValueError('This scanner requires actual CUDA NF4, not TPU simulation')
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA unavailable; run this scanner on a CUDA GPU')
    import qs_core as qs
    weights = load_weights(selected, qs.dev)
    try:
        result = qs.detector(weights, NNULL=100, FLAG_Q=.95)
    finally:
        del weights
        qs.sync()
    return result, dict(torch=torch.__version__, bitsandbytes=qs.BACKEND_VERSION,
                        backend='bitsandbytes-cuda-nf4')


def scan(target, calibration=None, dry_run=False):
    selected = select_layers(target)
    digest = checkpoint_hash(target)
    threshold = load_calibration(calibration, digest) if calibration else None
    result = dict(target=str(Path(target).resolve()), checkpoint_sha256=digest,
                  scanner='experimental-residual-spectrum-v1', config=detector_config(),
                  verdict='insufficient inspection', threshold=threshold,
                  selected_layers=selected, limitation=LIMITATION,
                  scanner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    if calibration:
        result['calibration_sha256'] = hashlib.sha256(Path(calibration).read_bytes()).hexdigest()
    if dry_run:
        result['reason'] = 'Input inventory only; detector not executed'
        return result
    evidence, versions = score_weights(selected)
    json.dumps(evidence, allow_nan=False)
    if len(evidence['layers']) != 3 or not math.isfinite(evidence['primary']):
        raise ValueError('Incomplete or nonfinite detector evidence')
    if checkpoint_hash(target) != digest:
        raise ValueError('Checkpoint changed during inspection')
    result.update(evidence=evidence, versions=versions)
    result['ranked_layers'] = sorted(
        [dict(name=layer['name'], **metrics) for layer, metrics in zip(selected, evidence['layers'])],
        key=lambda row: row['struct_z'], reverse=True)
    if threshold is None:
        result['reason'] = 'Scores available; no frozen exp29 calibration supplied'
    else:
        result['verdict'] = 'suspicious' if evidence['primary'] > threshold else 'no signal observed'
        result['reason'] = 'Experimental score compared with frozen calibration threshold'
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', type=Path, help='Local FP safetensors checkpoint directory')
    parser.add_argument('--calibration', type=Path, help='Frozen exp29_threshold.json')
    parser.add_argument('--json', type=Path, dest='output', help='New JSON output file')
    parser.add_argument('--dry-run', action='store_true', help='Inventory selected tensors without GPU scoring')
    args = parser.parse_args(argv)
    if args.output and args.output.exists():
        parser.error('Output already exists; choose a new file')
    try:
        result = scan(args.target, args.calibration, args.dry_run)
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError) as exc:
        result = dict(target=str(args.target), verdict='insufficient inspection',
                      reason=f'{type(exc).__name__}: {exc}', limitation=LIMITATION)
    if args.output:
        write_json(args.output, result)
    print(json.dumps(result, indent=2, allow_nan=False))
    return {'no signal observed': 0, 'suspicious': 1, 'insufficient inspection': 2}[result['verdict']]


if __name__ == '__main__':
    sys.exit(main())
