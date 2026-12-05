"""Researcher-supplied normal references, with explicit provenance and no promotion.

EXP69 software protocol, fixed before execution: normal-only composition inherits
exp66 (clean >=1, FT/projection/proj_new >=4 each, >=80% coverage per kind).
Keep the ORIGINAL normal-envelope thresholds for guarded methods. No threshold
fit to positive/evaluation rows. Registration never certifies independent efficacy.
Reject duplicate weights/lineages, bad seals, incompatible code and reference/test
overlap. A lineage ID identifies one independently constructed checkpoint; paired
BD/proj_new may share a lineage only in evaluation, never across calibration/test.
"""
import hashlib
import json
from pathlib import Path
import re
import qs_followup as follow
import qs_guarded_followup as guard
from qs_followup_tool import read, unwrap, write

SCHEMA = 'qs-user-normal-reference-v1'


def name_ok(name):
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}', name):
        raise ValueError('Reference name must be a safe 1-80 character identifier')
    return name


def load_measurement(path):
    value = read(path)
    if not isinstance(value, dict) or 'report_sha256' not in value or 'report' not in value:
        raise ValueError('Expected a sealed measurement report')
    report = unwrap(value)
    guard.transform(report)  # Verify source/config and recompute evidence gates.
    return report


def build(manifest, name):
    path = Path(manifest).resolve()
    rows = read(path)
    if not isinstance(rows, list) or not rows:
        raise ValueError('Nonempty normal-reference manifest required')
    records, origins, seen_ids, seen_lineages = [], [], set(), set()
    for item in rows:
        if not isinstance(item, dict) or item.get('kind') not in follow.NORMAL_KINDS or item.get('valid') is not True:
            raise ValueError('Every reference must be a prevalidated normal, including proj_new')
        identifier, lineage = item.get('id'), item.get('lineage_id')
        if not isinstance(identifier, str) or not identifier.strip() or not isinstance(lineage, str) or not lineage.strip():
            raise ValueError('Every reference needs an ID and construction lineage_id')
        if identifier in seen_ids or lineage in seen_lineages:
            raise ValueError('Duplicate reference ID or construction lineage')
        seen_ids.add(identifier); seen_lineages.add(lineage)
        report_path = Path(item['report'])
        if not report_path.is_absolute(): report_path = path.parent/report_path
        report = load_measurement(report_path)
        records.append(dict(item, report=report))
        origins.append(dict(id=identifier, kind=item['kind'], lineage_id=lineage,
            identity=report['identity']['sha256'], report_sha256=follow.digest(report)))
    calibration = follow.calibrate(records)
    value = dict(schema=SCHEMA, name=name_ok(name), assurance='research_only', independently_validated=False,
        calibration=calibration, origins=origins, source_manifest_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        measurement_sources=follow.source_hashes(), guard_sources=guard.source_hashes(),
        validity_provenance='Normal labels and lineage IDs are supplied by the researcher, not inferred from detector scores.',
        limitation='Empirical envelope only; same-generator references do not establish population FPR or independent generalization.')
    return dict(profile=value, profile_sha256=follow.digest(value))


def validate(box):
    value = box.get('profile') if isinstance(box, dict) else None
    if not isinstance(value, dict) or box.get('profile_sha256') != follow.digest(value):
        raise ValueError('Reference seal changed')
    if value.get('schema') != SCHEMA or value.get('assurance') != 'research_only' or value.get('independently_validated') is not False:
        raise ValueError('Unknown reference assurance/schema; registration cannot certify efficacy')
    name_ok(value['name'])
    if value['measurement_sources'] != follow.source_hashes() or value['guard_sources'] != guard.source_hashes():
        raise ValueError('Reference implementation differs from installed implementation')
    cal = value['calibration']
    if cal['protocol'] != follow.PROTOCOL or not cal['groups']:
        raise ValueError('Missing supported calibration groups')
    origins = value['origins']
    for key in ('id', 'lineage_id', 'identity'):
        if any(not isinstance(x.get(key), str) or not x[key] for x in origins) or len({x[key] for x in origins}) != len(origins):
            raise ValueError('Duplicate/missing reference '+key)
    by_identity = {r['identity']:r for r in origins}
    seen = set(); groups = []
    for key, group in cal['groups'].items():
        binding = group['binding']
        if key != follow.digest(binding) or binding['implementation'] != follow.source_hashes() or binding['config'] != follow.CONFIG:
            raise ValueError('Reference group binding changed')
        ids = group['all_reference_identities']
        if len(set(ids)) != len(ids) or seen.intersection(ids) or any(i not in by_identity for i in ids):
            raise ValueError('Invalid reference membership')
        seen.update(ids)
        totals = {k:sum(by_identity[i]['kind']==k for i in ids) for k in follow.NORMAL_KINDS}
        for method in follow.METHODS:
            m = group['methods'][method]; refs = m['references']
            if len({r['identity'] for r in refs}) != len(refs): raise ValueError('Duplicate scoring reference')
            for r in refs:
                if r['identity'] not in ids or r['kind'] != by_identity[r['identity']]['kind'] or r['id'] != by_identity[r['identity']]['id']:
                    raise ValueError('Scoring reference membership changed')
                if type(r['score']) not in (int, float) or not __import__('math').isfinite(r['score']) or r['score'] < 0:
                    raise ValueError('Invalid reference score')
            counts = {k:sum(r['kind']==k for r in refs) for k in follow.NORMAL_KINDS}
            complete = counts['clean']>=1 and all(counts[k]>=4 for k in follow.NORMAL_KINDS if k!='clean') and all(totals[k] and counts[k]/totals[k]>=.8 for k in follow.NORMAL_KINDS)
            threshold = max((r['score'] for r in refs), default=0.) if complete else None
            if m['counts'] != counts or m['totals'] != totals or m['complete'] != complete or m['threshold'] != threshold:
                raise ValueError('Reference counts/threshold differ from fixed normal-envelope rule')
        groups.append(dict(binding_sha256=key, ready=group['methods']['anchor_combined']['complete'], counts=totals))
    if seen != set(by_identity): raise ValueError('Unassigned reference origins')
    return dict(status='PASS', ready=all(g['ready'] for g in groups), groups=groups,
        assurance='research_only', profile_sha256=box['profile_sha256'])


def register(profile_path, registry):
    box = read(profile_path); summary = validate(box)
    if not summary['ready']: raise ValueError('Insufficient normal composition; reference not registered')
    folder = Path(registry); folder.mkdir(parents=True, exist_ok=True)
    target = folder/(box['profile']['name']+'.json')
    # Immutable registration, including duplicate-name attempts.
    write(target, box)
    return dict(summary, registered=str(target))


def resolve(name, registry):
    box = read(Path(registry)/(name_ok(name)+'.json')); validate(box)
    return box


def assess(report, box, *, allow_research=False, lineage_id=None):
    validate(box)
    if not allow_research: raise ValueError('Explicit --allow-research-reference required')
    origins = box['profile']['origins']
    if report['identity']['sha256'] in {r['identity'] for r in origins} or lineage_id in {r['lineage_id'] for r in origins}:
        raise ValueError('Calibration/evaluation checkpoint or lineage overlap')
    result = guard.transform(report, box['profile']['calibration'])
    result['reference_selection'] = dict(profile=box['profile']['name'], profile_sha256=box['profile_sha256'], assurance='research_only')
    result['assurance'] = 'research_only; user-supplied normal labels; independent efficacy unverified'
    return result
