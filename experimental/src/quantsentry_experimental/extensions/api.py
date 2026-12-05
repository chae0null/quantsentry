"""Public JSON contract. Plugins never receive evaluation labels or verdicts.

Plugins are trusted installed Python code, not sandboxed code. The restricted
input object prevents accidental label leakage; it cannot stop filesystem access.
"""
import hashlib
import json
import math
import re

API_VERSION = 'quantsentry.evidence-method.v1'
INPUT_SCHEMA = 'quantsentry.followup-evidence.v1'
ENTRY_POINT_GROUP = 'quantsentry.evidence_methods'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def metadata(value):
    fields = {'id', 'version', 'api_version', 'input_schema', 'description',
              'license', 'source', 'score_units', 'higher_is_more_suspicious'}
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError('Method metadata must contain exactly: '+', '.join(sorted(fields)))
    if any(not isinstance(value[k], str) or not value[k].strip() for k in fields-{'higher_is_more_suspicious'}):
        raise ValueError('Metadata text fields must be nonempty strings')
    if not re.fullmatch(r'[a-z][a-z0-9_.-]{0,79}', value['id']):
        raise ValueError('Method ID must be a lowercase stable identifier')
    if value['api_version'] != API_VERSION or value['input_schema'] != INPUT_SCHEMA:
        raise ValueError('Unsupported method API/input schema')
    if value['higher_is_more_suspicious'] is not True:
        raise ValueError('v1 requires higher scores to mean more suspicious')
    return dict(value)


def result(value, evidence):
    if not isinstance(value, dict) or set(value) != {'score', 'complete', 'reason', 'evidence_refs'}:
        raise ValueError('Result requires score, complete, reason and evidence_refs only')
    if type(value['complete']) is not bool or not isinstance(value['reason'], str) or not value['reason'].strip():
        raise ValueError('Result needs a boolean complete flag and a reason')
    if (value['complete'] and not finite(value['score'])) or (not value['complete'] and value['score'] is not None):
        raise ValueError('Complete score must be finite; incomplete score must be null')
    refs = value['evidence_refs']
    if not isinstance(refs, list) or (value['complete'] and not refs):
        raise ValueError('Complete results need at least one evidence reference')
    for ref in refs:
        if not isinstance(ref, dict) or set(ref) != {'candidate', 'channel'}:
            raise ValueError('Evidence reference requires candidate and channel')
        i = ref['candidate']
        if type(i) is not int or not 0 <= i < len(evidence['candidates']):
            raise ValueError('Evidence candidate index is out of bounds')
        if ref['channel'] not in ('wrappers', 'prefill') or not evidence['candidates'][i][ref['channel']]:
            raise ValueError('Evidence reference points to an unmeasured channel')
    digest(value)
    return value
