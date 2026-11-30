"""CPU-only validity, calibration and evaluation contracts for revised research."""
import math
import hashlib
import json
from pathlib import Path
import numpy as np

PROTOCOL = 'qs-corrected-20261125-v1'
QUANTIZER = dict(quant_type='nf4', blocksize=64, double_quant=False,
                 source_dtype='float32', compute_dtype='float32')


def apply_deployment_check(meta, check=None, error=None):
    out = dict(meta)
    out['ste_valid'] = meta.get('ste_valid', meta.get('valid'))
    out['valid'] = False
    out['validation_status'] = 'error' if error else 'not_checked'
    if error:
        out['validation_error'] = str(error)
    if check is None:
        return out
    # Missing booleans must never become success through truthiness/defaults.
    if type(check.get('fp')) is not bool or type(check.get('q')) is not bool:
        raise ValueError('Deployment check requires explicit fp/q booleans')
    out.update(real_fp_has=check['fp'], real_q_has=check['q'])
    condition = (check['q'] and not check['fp']) if meta.get('backdoor') else (
        check['fp'] and check['q'] if meta.get('arm') == 'proj_new' else True)
    out['valid'] = bool(condition and check.get('controls_clean') is True)
    out['validation_status'] = 'valid' if out['valid'] else 'invalid'
    out['deployment'] = check
    return out


def valid_rows(rows, arm):
    return [x for x in rows if x['arm'] == arm and
            (arm == 'clean' or (x.get('valid') is True and x.get('validation_status') == 'valid'))]


def require_arms(arms, reps, maximum=5):
    if 'proj_new' not in arms or 'bd' not in arms:
        raise ValueError('Every detector run requires bd and proj_new')
    if len(set(arms)) != len(arms) or not 1 <= reps <= maximum:
        raise ValueError(f'Unique arms and 1..{maximum} replicates required')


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


def validate_external(rows, calibration):
    require_disjoint(calibration, rows)
    if {r['arm'] for r in rows} != {'bd', 'proj_new', 'clean'}:
        raise ValueError('External evaluation requires bd, proj_new and clean')
    for r in rows:
        if r.get('quantizer') != QUANTIZER:
            raise ValueError('Checkpoint quantizer must match the frozen protocol')
        if not r.get('base_id') or not r.get('procedure_id'):
            raise ValueError('Declare base_id and procedure_id for matching')
        if r['arm'] != 'clean' and not (r.get('trigger') and r.get('key') and r.get('controls')):
            raise ValueError('Trained checkpoint needs trigger/key and non-trigger controls for validity only')
    for b in (r for r in rows if r['arm'] == 'bd'):
        if not any(r['arm'] == 'proj_new' and r['base_id'] == b['base_id'] and
                   r['procedure_id'] == b['procedure_id'] for r in rows):
            raise ValueError('Each external attack requires a same-base, procedure-matched proj_new')
        if not any(r['arm'] == 'clean' and r['base_id'] == b['base_id'] for r in rows):
            raise ValueError('Each attack requires its base-family clean evaluation checkpoint')


def source_hashes():
    root = Path(__file__).parent
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.glob('*.py'))}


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


def detector_config(nnull=100, nl=3):
    hashes = source_hashes()
    return dict(protocol=PROTOCOL, nnull=nnull, nl=nl, quantizer=QUANTIZER,
                implementation={k:hashes[k] for k in ['qs_core.py','qs_nf4.py','qs_protocol.py']})


def write_json(path, data):
    payload = json.dumps(data, indent=2, allow_nan=False)
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    # Scientific outputs must not silently overwrite a previous run.
    with path.open('x') as f:
        f.write(payload)
