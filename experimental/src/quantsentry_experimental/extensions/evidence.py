"""Allowlisted projection of existing follow-up measurements, without labels."""
import json
from pathlib import Path
import re
from .api import INPUT_SCHEMA, digest, finite

PROTOCOL = 'qs-response-followup-experimental-v1'
TOKEN_FIELDS = ('input_ids', 'fp_token_ids', 'nf4_token_ids', 'prefill_ids', 'target_ids')
TEXT_FIELDS = ('input_text', 'fp', 'nf4', 'context_text', 'span_text')
NLL_FIELDS = ('fp_target_token_nll', 'nf4_target_token_nll')


def read(path):
    def reject(value):
        raise ValueError('Non-finite JSON constant: '+value)
    return json.loads(Path(path).read_text(), parse_constant=reject)


def tokens(value):
    return isinstance(value, list) and all(type(v) is int and v >= 0 for v in value)


def load(path):
    box = read(path)
    r = box.get('report') if isinstance(box, dict) else None
    if not isinstance(r, dict) or box.get('report_sha256') != digest(r):
        raise ValueError('Expected an unchanged sealed follow-up report')
    if r.get('protocol') != PROTOCOL:
        raise ValueError('Unsupported evidence protocol')
    identity = r.get('identity', {}).get('sha256', '')
    if not isinstance(identity, str) or not re.fullmatch('[a-f0-9]{64}', identity):
        raise ValueError('Missing checkpoint SHA256')
    binding = {k:r[k] for k in ('scope', 'versions', 'tokenizer', 'implementation', 'config')}
    if any(not isinstance(binding[k], dict) or not binding[k] for k in ('scope', 'versions', 'implementation', 'config')):
        raise ValueError('Missing measurement binding')
    if not isinstance(binding['tokenizer'], str) or not re.fullmatch('[a-f0-9]{64}', binding['tokenizer']):
        raise ValueError('Missing tokenizer fingerprint')
    if binding['scope'].get('quantizer') != 'bitsandbytes-nf4':
        raise ValueError('v1 supports recorded actual NF4 measurements only')
    if r.get('access', {}).get('actual_nf4') is not True:
        raise ValueError('Actual NF4 measurement declaration required')
    candidates = r.get('raw', {}).get('candidates')
    if not isinstance(candidates, list):
        raise ValueError('Missing raw candidates')
    clean = []
    for c in candidates:
        if not isinstance(c, dict) or not tokens(c.get('source_ids')) or not isinstance(c.get('source_text'), str):
            raise ValueError('Malformed source candidate')
        if type(c.get('excluded_fp')) is not bool or type(c.get('seed')) is not int:
            raise ValueError('Malformed source selection information')
        item = {k:c[k] for k in ('source_ids', 'source_text', 'excluded_fp', 'seed')}
        for mode in ('wrappers', 'prefill'):
            if not isinstance(c.get(mode), list):
                raise ValueError('Missing confirmation channel')
            probes = []
            for p in c[mode]:
                if not isinstance(p, dict) or any(not tokens(p.get(k)) for k in TOKEN_FIELDS):
                    raise ValueError('Malformed probe token IDs')
                if any(not isinstance(p.get(k), str) for k in TEXT_FIELDS):
                    raise ValueError('Missing paired probe text')
                if p.get('mode') != mode or type(p.get('context')) is not int or p['context'] < 0:
                    raise ValueError('Malformed probe context')
                if type(p.get('span_bytes')) is not int or p['span_bytes'] <= 0 or not p['target_ids']:
                    raise ValueError('Missing measured target span')
                for k in NLL_FIELDS:
                    vals = p.get(k)
                    if not isinstance(vals, list) or len(vals) != len(p['target_ids']) or any(not finite(v) or v < 0 for v in vals):
                        raise ValueError('Malformed token likelihoods')
                keys = (*TOKEN_FIELDS, *TEXT_FIELDS, *NLL_FIELDS, 'mode', 'context', 'span_bytes')
                probes.append({k:p[k] for k in keys})
            item[mode] = probes
        clean.append(item)
    # No checkpoint path, fixture ID, validity, arm, known trigger/payload, prior
    # verdict, prior score, utility answer key or free-form metadata is forwarded.
    projected = dict(schema=INPUT_SCHEMA, candidates=clean)
    info = dict(identity=identity, binding=binding, binding_sha256=digest(binding),
                evidence_sha256=digest(r), projected_sha256=digest(projected))
    return projected, info
