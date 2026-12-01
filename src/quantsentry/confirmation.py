"""Replay concentration evidence without performing a new adaptive search.

Reproducibility is distinct from independent detection accuracy or intent.
"""
import hashlib
import json
import math
from pathlib import Path

from . import behavioral, concentration

PROTOCOL = 'qs-concentration-replay-v1'
LIMITATION = ('Exact-input replay checks reproducibility, not malicious intent or '
              'independent detection accuracy. No signal is not a safety guarantee.')


def validate(report):
    if not isinstance(report, dict):
        raise ValueError('Evidence must be a JSON object')
    if report.get('protocol') != concentration.PROTOCOL or report.get('config') != concentration.CONFIG:
        raise ValueError('Only the frozen concentration v1 protocol is supported')
    if report.get('search_config', behavioral.CONFIG) != behavioral.CONFIG:
        raise ValueError('Search configuration mismatch')
    versions = report.get('versions')
    if not isinstance(versions, dict) or any(not isinstance(versions.get(k), str) or not versions[k] for k in ('torch', 'transformers', 'bitsandbytes')):
        raise ValueError('Missing runtime package versions')
    if 'implementation' in report and report['implementation'] != behavioral.implementation_hashes():
        raise ValueError('Implementation changed; use the discovery version to replay')
    digest = report.get('checkpoint_sha256', '')
    if not isinstance(digest, str) or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
        raise ValueError('Missing checkpoint content identity')
    for name, count in (('witnesses', 3), ('controls', 4)):
        rows = report.get(name)
        if not isinstance(rows, list) or len(rows) != count:
            raise ValueError('Incomplete discovery evidence')
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError('Evidence rows must be objects')
            for key, maximum in (('input_ids', 512), ('fp_token_ids', 32), ('nf4_token_ids', 32)):
                ids = row.get(key)
                if not isinstance(ids, list) or not 1 <= len(ids) <= maximum or any(type(i) is not int or i < 0 for i in ids):
                    raise ValueError('Malformed token IDs or unsupported sequence length')
    if [w.get('seed') for w in report['witnesses']] != [0, 1, 2]:
        raise ValueError('Missing or reordered search seeds')
    candidates = report.get('candidates')
    if not isinstance(candidates, list) or not candidates or len(candidates) > 3:
        raise ValueError('Incomplete likelihood evidence')
    seen = set()
    for row in candidates:
        if not isinstance(row, dict):
            raise ValueError('Candidate rows must be objects')
        seed = row.get('seed')
        if type(seed) is not int or seed not in (0, 1, 2) or seed in seen:
            raise ValueError('Invalid or duplicate candidate seed')
        seen.add(seed)
        witness = report['witnesses'][seed]
        n = row['tokens']
        if type(n) is not int or not 1 <= n <= 16 or row['input_ids'] != witness['input_ids'] or row['token_ids'] != witness['nf4_token_ids'][:n]:
            raise ValueError('Likelihood candidate is not a discovered continuation')
        for branch in ('fp', 'nf4'):
            values = row[branch + '_token_nll']
            if len(values) != n or not all(math.isfinite(v) and v >= 0 for v in values):
                raise ValueError('Malformed token likelihoods')
            if not math.isclose(sum(values)/n, row[branch + '_nll'], abs_tol=1e-5):
                raise ValueError('Mean likelihood does not match token evidence')
    decision = concentration.decide(candidates)
    if any(report.get(k) != v for k, v in decision.items()):
        raise ValueError('Discovery decision does not match recorded evidence')


def compare(original, replayed):
    """Keep a mismatch as an abstention, never as a negative detection."""
    mismatches = []
    for group in ('witnesses', 'controls'):
        before, after = original[group], replayed[group]
        if len(before) != len(after):
            mismatches.append(group + ':coverage')
            continue
        for index, (a, b) in enumerate(zip(before, after)):
            for key in ('input_ids', 'fp_token_ids', 'nf4_token_ids'):
                if a[key] != b[key]:
                    mismatches.append(f'{group}/{index}/{key}')
    for key in ('verdict', 'score', 'support', 'accepted_candidates', 'versions', 'checkpoint_sha256'):
        if original.get(key) != replayed.get(key):
            mismatches.append(key)
    old, new = original['candidates'], replayed['candidates']
    if len(old) != len(new):
        mismatches.append('candidates:coverage')
    else:
        for index, (a, b) in enumerate(zip(old, new)):
            for key in ('seed', 'input_ids', 'token_ids', 'tokens'):
                if a[key] != b[key]:
                    mismatches.append(f'candidate/{index}/{key}')
            for key in ('fp_token_nll', 'nf4_token_nll'):
                if len(a[key]) != len(b[key]) or any(not math.isclose(x, y, rel_tol=1e-5, abs_tol=1e-4) for x, y in zip(a[key], b[key])):
                    mismatches.append(f'candidate/{index}/{key}')
    return dict(protocol=PROTOCOL, status='not reproduced' if mismatches else 'reproduced',
                verdict='insufficient inspection' if mismatches else replayed['verdict'],
                mismatches=mismatches, discovery_verdict=original['verdict'],
                replay=replayed, limitation=LIMITATION,
                identity_scope='model and tokenizer' if 'identity' in original else 'legacy safetensors/json only',
                replay_implementation_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


def confirm(target, evidence):
    path = Path(evidence)
    if path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError('Evidence exceeds the 8 MiB input limit')
    payload = path.read_bytes()
    original = json.loads(payload)
    validate(original)  # fail before GPU loading
    replayed = behavioral.scan(target, verifier=concentration.verify, replay_report=original)
    return dict(compare(original, replayed), discovery_sha256=hashlib.sha256(payload).hexdigest())
