"""Versioned, model-independent spectrum calibration contract."""
import math
import hashlib
import json
from pathlib import Path
import numpy as np
PROTOCOL = 'qs-spectrum-cuda-v1'
QUANTIZER = dict(quant_type='nf4', blocksize=64, double_quant=False,
                 source_dtype='float32', compute_dtype='float32')

def calibration_threshold(scores, alpha):
    """Split-conformal upper order statistic; marginal guarantee needs exchangeability.

    A finite bound requires ceil((n+1)*(1-alpha)) <= n. No interpolated quantile
    and no silent relaxation of alpha for small samples.
    """
    values = np.asarray(scores, dtype=float)
    if values.ndim != 1 or not len(values) or not np.isfinite(values).all() or not 0 < alpha < 1:
        raise ValueError('Finite nonempty scores and 0 < alpha < 1 required')
    k = math.ceil((len(values) + 1) * (1 - alpha))
    if k > len(values):
        raise ValueError(f'{len(values)} calibration models cannot give a finite threshold at alpha={alpha}; '
                         'supply more independent models, do not retune alpha after observing scores')
    return float(np.sort(values)[k - 1])

def require_disjoint(calibration, evaluation):
    def identities(rows):
        ids = [r['id'] for r in rows]; hashes = [r['sha256'] for r in rows]
        if len(ids) != len(set(ids)) or len(hashes) != len(set(hashes)):
            raise ValueError('Duplicate checkpoint identities or content hashes')
        return set(ids), set(hashes)
    ci, ch = identities(calibration); ei, eh = identities(evaluation)
    if ci & ei or ch & eh:
        raise ValueError('Calibration and evaluation checkpoints overlap')

def checkpoint_hash(path):
    root = Path(path).resolve(strict=True)
    if not root.is_dir():
        raise ValueError('Manifest path must be a local HF checkpoint directory')
    files = sorted(p for p in root.iterdir() if p.name == 'config.json' or
                   p.suffix == '.safetensors' or p.name.startswith('pytorch_model') and p.suffix == '.bin')
    if not (root / 'config.json').exists() or not any(p.suffix in {'.safetensors', '.bin'} for p in files):
        raise ValueError(f'Missing config or model weights in {root}')
    digest = hashlib.sha256()
    for p in files:
        digest.update(p.name.encode() + b'\0')
        with p.open('rb') as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b''):
                digest.update(chunk)
    return digest.hexdigest()

def read_manifest(path):
    manifest_path = Path(path).resolve(strict=True)
    rows = json.loads(manifest_path.read_text())
    if not isinstance(rows, list) or not rows:
        raise ValueError('Manifest must be a nonempty JSON list')
    for r in rows:
        if not isinstance(r, dict):
            raise ValueError('Every manifest row must be a JSON object')
        if not isinstance(r.get('id'), str) or not r['id'].strip():
            raise ValueError('Every checkpoint needs a nonempty id')
        checkpoint = Path(r['path'])
        if not checkpoint.is_absolute(): checkpoint = manifest_path.parent / checkpoint
        r['path'] = str(checkpoint.resolve(strict=True))
        actual = checkpoint_hash(r['path'])
        if r.get('sha256', actual) != actual:
            raise ValueError('Declared checkpoint hash does not match files')
        r['sha256'] = actual
    require_disjoint([], rows)
    return rows

def write_json(path, data):
    payload = json.dumps(data, indent=2, allow_nan=False)
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    # Scientific outputs must not silently overwrite a previous run.
    with path.open('x') as f:
        f.write(payload)

def detector_config():
    root = Path(__file__).parent
    names = ['spectral_engine.py', 'spectral_nf4.py', 'spectral_protocol.py', 'checkpoint.py']
    return dict(protocol=PROTOCOL, nnull=100, nl=3, quantizer=QUANTIZER,
                implementation={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in names})
