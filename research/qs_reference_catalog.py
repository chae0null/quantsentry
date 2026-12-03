"""Pinned, explicit provenance for reusable development calibration profiles."""
import hashlib
import json
from pathlib import Path
import qs_followup as follow

PROFILES = {'smol-exp66-development': 'b7109ec3514c3cfa880b25e836bfd486f5feff3eb358b50928a976e3fca69018'}
DIRECTORY = Path(__file__).with_name('reference_profiles')


def load(name):
    if name not in PROFILES:
        raise ValueError('Unknown reference profile')
    path = DIRECTORY / (name + '.json')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PROFILES[name]:
        raise ValueError('Reference profile checksum changed')
    profile = json.loads(raw)
    if profile['id'] != name or profile['status'] != 'development_only' or profile['independently_validated'] is not False:
        raise ValueError('Unrecognized reference assurance')
    if profile['calibration']['protocol'] != follow.PROTOCOL:
        raise ValueError('Unsupported reference protocol')
    return profile


def inventory():
    return [dict(id=name, sha256=PROFILES[name], status=p['status'],
                 independently_validated=p['independently_validated'], provenance=p['provenance'],
                 scopes=[g['binding']['scope'] for g in p['calibration']['groups'].values()])
            for name in PROFILES for p in [load(name)]]


def select(binding, *, allow_development=False, identity=None):
    key = follow.digest(binding)
    matches = []
    for name in PROFILES:
        p = load(name)
        group = p['calibration']['groups'].get(key)
        if group:
            matches.append((p, group))
    if len(matches) > 1:
        raise ValueError('Ambiguous compatible profiles')
    if not matches:
        return dict(ready=False, reason='No compatible family/tokenizer/runtime reference profile', profile=None)
    profile, group = matches[0]
    if identity in group['all_reference_identities']:
        return dict(ready=False, reason='Checkpoint overlaps calibration references; not an independent inspection', profile=profile['id'])
    if not group['methods']['anchor_combined']['complete']:
        return dict(ready=False, reason='Reference coverage insufficient', profile=profile['id'])
    if not allow_development:
        return dict(ready=False, reason='Only a development reference exists; explicit --allow-development-profile required', profile=profile['id'])
    return dict(ready=True, reason='Explicitly selected development reference; independent efficacy unverified',
                profile=profile['id'], profile_sha256=PROFILES[profile['id']], calibration=profile['calibration'])
