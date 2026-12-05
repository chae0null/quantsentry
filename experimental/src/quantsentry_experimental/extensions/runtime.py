"""Bounded CPU rescoring and method-specific normal calibration.

Software contract fixed before validation: no GPU inference, no efficacy claim;
normal maximum per exact evidence binding, clean>=1 and each trained normal>=4,
>=80% coverage per kind. Failed measurements stay in reference denominators.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from .api import digest, finite
from .evidence import load, read
from .processes import supervise_worker

NORMAL_KINDS = ('clean', 'normal_finetune', 'normal_projection', 'proj_new')
POLICY = dict(rule='strict_normal_maximum', minimum_clean=1, minimum_trained=4, minimum_coverage=0.8)
PROFILE_SCHEMA = 'quantsentry.method-reference.v1'
RUN_SCHEMA = 'quantsentry.method-run.v1'


def write(path, value):
    path = Path(path)
    raw = json.dumps(value, indent=2, allow_nan=False)+'\n'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as f:
        f.write(raw)


def seal(value):
    return dict(document=value, sha256=digest(value))


def unseal(path, schema):
    box = read(path)
    value = box.get('document') if isinstance(box, dict) else None
    if not isinstance(value, dict) or box.get('sha256') != digest(value) or value.get('schema') != schema:
        raise ValueError('Changed seal or unsupported schema: '+str(path))
    return value


def settings(config=None, timeout=30):
    config = {} if config is None else config
    if not isinstance(config, dict) or not finite(timeout) or not 0 < timeout <= 600:
        raise ValueError('Config must be an object; timeout must be in (0, 600] seconds')
    digest(config)
    return dict(config=config, timeout_seconds=timeout)


def invoke(selector, action, config, timeout, evidence=None):
    from ..cli import HERE
    if not isinstance(selector, str) or not selector:
        raise ValueError('A method selector is required')
    settings(config, timeout)
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix='qs-method-') as folder:
        root = Path(folder)
        request, answer = root/'request.json', root/'answer.json'
        request.write_text(json.dumps(dict(selector=selector, action=action, config=config, evidence=evidence), allow_nan=False))
        env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
        # Use the already selected companion, including editable development use.
        # In an installed acceptance run this is site-packages, not the checkout.
        env['PYTHONPATH'] = str(HERE.parent)+os.pathsep+env.get('PYTHONPATH', '')
        with tempfile.TemporaryFile() as log:
            try:
                process = supervise_worker([sys.executable, '-m', 'quantsentry_experimental.extensions.worker', str(request), str(answer)],
                    cwd=root, env=env, log=log, timeout=timeout)
                if process.returncode or not answer.exists():
                    raise ValueError('Method worker exited without a result')
                value = read(answer)
                if not isinstance(value, dict) or value.get('status') not in ('complete', 'error'):
                    raise ValueError('Invalid method worker response')
            except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                value = dict(status='error', error=f'{type(exc).__name__}: {exc}'[:1000])
    value['worker_seconds'] = time.monotonic()-started
    return value


def describe(selector, config=None, timeout=30):
    value = invoke(selector, 'describe', {} if config is None else config, timeout)
    if value['status'] != 'complete':
        raise ValueError(value['error'])
    return value['method']


def execute(selector, path, config=None, timeout=30, expected=None):
    opts = settings(config, timeout)
    value = dict(schema=RUN_SCHEMA, mode='stored_evidence_rescore', new_gpu_measurements=0,
        settings=opts, method=expected, input=None, status='error', measurement=None,
        verdict='insufficient inspection', reason='No compatible method-specific calibration applied')
    try:
        evidence, info = load(path)
        value['input'] = info
        answer = invoke(selector, 'score', opts['config'], timeout, evidence)
        value['worker_seconds'] = answer['worker_seconds']
        if answer['status'] != 'complete':
            raise ValueError(answer['error'])
        value['method'] = answer['method']
        if expected is not None and answer['method'] != expected:
            raise ValueError('Method code, dependencies, API or version changed')
        value.update(status='complete', measurement=answer['measurement'])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        value['reason'] = value['error'] = f'{type(exc).__name__}: {exc}'[:1000]
    return value


def groups_for(records):
    groups = {}
    for row in records:
        info = row['run']['input']
        if info is None:
            raise ValueError('Reference evidence must have a validated measurement binding')
        group = groups.setdefault(info['binding_sha256'], dict(binding=info['binding'], references=[]))
        group['references'].append(row)
    for group in groups.values():
        counts, totals, scores = {}, {}, []
        for kind in NORMAL_KINDS:
            rows = [r for r in group['references'] if r['kind'] == kind]
            totals[kind] = len(rows)
            complete = [r['run']['measurement']['score'] for r in rows if r['run']['status'] == 'complete'
                        and r['run']['measurement']['complete']]
            counts[kind] = len(complete)
            scores.extend(complete)
        ready = counts['clean'] >= POLICY['minimum_clean'] and all(counts[k] >= POLICY['minimum_trained'] for k in NORMAL_KINDS if k != 'clean')
        ready = ready and all(totals[k] and counts[k]/totals[k] >= POLICY['minimum_coverage'] for k in NORMAL_KINDS)
        group.update(counts=counts, totals=totals, ready=bool(ready), threshold=max(scores) if ready else None)
        del group['references']
    return groups


def calibrate(manifest, selector, config=None, timeout=30):
    path = Path(manifest).resolve()
    rows = read(path)
    if not isinstance(rows, list) or not rows:
        raise ValueError('Nonempty normal reference manifest required')
    opts = settings(config, timeout)
    method = describe(selector, **dict(config=opts['config'], timeout=timeout))
    ids, identities, lineages, records = set(), set(), set(), []
    # Validate the complete roster before invoking any scoring plugin.
    prepared = []
    for row in rows:
        if not isinstance(row, dict) or row.get('kind') not in NORMAL_KINDS or row.get('valid') is not True:
            raise ValueError('Calibration requires prevalidated normals, including proj_new')
        for k, seen in (('id', ids), ('lineage_id', lineages)):
            if not isinstance(row.get(k), str) or not row[k].strip() or row[k] in seen:
                raise ValueError('Missing or duplicate reference '+k)
            seen.add(row[k])
        evidence_path = path.parent/row['evidence']
        _, info = load(evidence_path)
        if info['identity'] in identities:
            raise ValueError('Duplicate reference checkpoint')
        identities.add(info['identity'])
        prepared.append((row, evidence_path, info))
    for row, evidence_path, info in prepared:
        run = execute(selector, evidence_path, opts['config'], timeout, expected=method)
        if run['input'] != info:
            raise ValueError('Reference evidence changed during calibration')
        if run['method'] != method:
            raise ValueError('Method changed during calibration')
        records.append(dict(id=row['id'], kind=row['kind'], lineage_id=row['lineage_id'], run=run))
    groups = groups_for(records)
    return dict(schema=PROFILE_SCHEMA, method=method, settings=opts, policy=POLICY,
        groups=groups, records=records, ready=all(g['ready'] for g in groups.values()),
        assurance='research_only', independent_efficacy='NOT_ESTABLISHED',
        labels='Normal validity and lineage are researcher declarations, not detector conclusions.')


def validate_profile(profile):
    if profile.get('schema') != PROFILE_SCHEMA or profile.get('policy') != POLICY or profile.get('assurance') != 'research_only':
        raise ValueError('Unsupported method reference policy or assurance')
    if profile.get('independent_efficacy') != 'NOT_ESTABLISHED':
        raise ValueError('Reference registration does not certify efficacy')
    settings(profile['settings']['config'], profile['settings']['timeout_seconds'])
    records = profile['records']
    if not isinstance(records, list) or not records:
        raise ValueError('Reference records are required')
    seen = {k:set() for k in ('id', 'identity', 'lineage_id')}
    for row in records:
        run = row['run']
        if row['kind'] not in NORMAL_KINDS or run['method'] != profile['method'] or run['settings'] != profile['settings']:
            raise ValueError('Reference method/settings/kind mismatch')
        for key, val in (('id',row['id']), ('lineage_id',row['lineage_id']), ('identity',run['input']['identity'])):
            if not isinstance(val, str) or not val or val in seen[key]:
                raise ValueError('Duplicate or missing reference '+key)
            seen[key].add(val)
        info = run['input']
        if digest(info['binding']) != info['binding_sha256']:
            raise ValueError('Changed reference binding')
        if run['status'] not in ('complete', 'error'):
            raise ValueError('Invalid reference execution status')
        if run['status'] == 'complete':
            m = run['measurement']
            if type(m['complete']) is not bool or (m['complete'] and not finite(m['score'])) or (not m['complete'] and m['score'] is not None):
                raise ValueError('Invalid reference measurement')
    groups = groups_for(records)
    if groups != profile['groups'] or profile['ready'] is not all(g['ready'] for g in groups.values()):
        raise ValueError('Reference threshold or coverage differs from fixed policy')
    return profile


def assess(run, profile, lineage):
    validate_profile(profile)
    if not isinstance(lineage, str) or not lineage.strip():
        raise ValueError('Evaluation lineage is required')
    if run['status'] != 'complete' or not run['measurement']['complete']:
        return run
    if run['method'] != profile['method'] or run['settings'] != profile['settings']:
        raise ValueError('Method/configuration does not match reference')
    if any(r['lineage_id'] == lineage or r['run']['input']['identity'] == run['input']['identity'] for r in profile['records']):
        raise ValueError('Calibration/evaluation overlap')
    group = profile['groups'].get(run['input']['binding_sha256'])
    if not group or not group['ready']:
        return dict(run, reason='No complete normal calibration for this exact measurement binding')
    return dict(run, verdict='suspicious' if run['measurement']['score'] > group['threshold'] else 'no signal observed',
                reason='Research-only strict normal maximum', threshold=group['threshold'], profile_sha256=digest(profile))
