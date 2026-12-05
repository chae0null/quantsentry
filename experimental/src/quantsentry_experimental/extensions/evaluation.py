"""Fixed retrospective plugin comparisons, preserving all planned denominators.

Contract: include BD/proj_new matched pairs and clean per family; no label input
to plugins; no threshold tuning; changed/missing evidence -> abstention. Stored
evidence comparisons NEVER establish prospective efficacy or generalization.
"""
from datetime import datetime, timezone
import os
from pathlib import Path
from quantsentry.evaluation import wilson
from .api import digest
from .evidence import load, read
from .runtime import NORMAL_KINDS, assess, describe, execute, validate_profile

PLAN_SCHEMA = 'quantsentry.method-comparison-plan.v1'
KINDS = ('bd', *NORMAL_KINDS)


def freeze(manifest, baseline, candidate, destination):
    source, destination = Path(manifest).resolve(), Path(destination).resolve()
    spec = read(source)
    if spec.get('mode') != 'retrospective':
        raise ValueError('v1 supports retrospective stored-evidence comparison only')
    overlap_policy = spec.get('overlap_policy', 'reject')
    if overlap_policy not in ('reject', 'retain_as_abstention'):
        raise ValueError('Unknown calibration/evaluation overlap policy')
    profiles = dict(baseline=validate_profile(baseline), candidate=validate_profile(candidate))
    if any(not p['ready'] for p in profiles.values()):
        raise ValueError('Both methods require complete normal-reference profiles')
    if all(baseline[k] == candidate[k] for k in ('method', 'settings')):
        raise ValueError('Choose two distinct methods or configurations')
    cases = spec.get('cases')
    if not isinstance(cases, list) or not cases:
        raise ValueError('A complete planned case roster is required')
    reference_ids = {r['run']['input']['identity'] for p in profiles.values() for r in p['records']}
    reference_lineages = {r['lineage_id'] for p in profiles.values() for r in p['records']}
    ids, identities, pairs, families, frozen = set(), set(), {}, {}, []
    for row in cases:
        if not isinstance(row, dict) or row.get('kind') not in KINDS or type(row.get('valid')) is not bool:
            raise ValueError('Case kind and independently determined validity required')
        for key in ('id', 'family', 'lineage_id', 'validity_evidence'):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError('Missing case '+key)
        if row['id'] in ids:
            raise ValueError('Duplicate case ID')
        rejections = []
        if row['lineage_id'] in reference_lineages:
            rejections.append('calibration/evaluation lineage overlap')
        ids.add(row['id'])
        families.setdefault(row['family'], set()).add(row['kind'])
        validity_path = (source.parent/row['validity_evidence']).resolve()
        validity = read(validity_path)
        if type(validity.get('valid')) is not bool or validity['valid'] != row['valid']:
            raise ValueError('Case validity disagrees with the independent validity record')
        evidence_path, info = None, None
        if row.get('evidence'):
            evidence_path = (source.parent/row['evidence']).resolve()
            _, info = load(evidence_path)
            identity = info['identity']
            if identity in identities:
                raise ValueError('Duplicate evaluation checkpoint')
            if identity in reference_ids:
                rejections.append('calibration/evaluation identity overlap')
            identities.add(identity)
            if validity.get('identity', {}).get('sha256') != identity:
                raise ValueError('Validity/checkpoint identity mismatch')
        elif row['valid']:
            raise ValueError('Valid cases require recorded evidence; retain factory failures as invalid')
        if rejections and overlap_policy == 'reject':
            raise ValueError('; '.join(rejections))
        if row['kind'] in ('bd', 'proj_new'):
            pair = row.get('pair_id')
            if not isinstance(pair, str) or not pair:
                raise ValueError('BD/proj_new cases require pair_id')
            arms = pairs.setdefault((row['family'], pair), {})
            if row['kind'] in arms:
                raise ValueError('Duplicate matched arm')
            arms[row['kind']] = row['id']
        frozen.append(dict(id=row['id'], family=row['family'], lineage_id=row['lineage_id'],
            kind=row['kind'], valid=row['valid'], pair_id=row.get('pair_id'),
            evidence=os.path.relpath(evidence_path, destination.parent) if evidence_path else None,
            input=info, validity_evidence=os.path.relpath(validity_path, destination.parent),
            validity_sha256=digest(validity), ineligible_reason='; '.join(rejections) if rejections else None))
    if not pairs or any(set(p) != {'bd', 'proj_new'} for p in pairs.values()):
        raise ValueError('Every BD requires its planned proj_new counterpart')
    if any(not {'bd', 'proj_new', 'clean'} <= kinds for kinds in families.values()):
        raise ValueError('Each family requires planned BD, proj_new and clean controls')
    return dict(schema=PLAN_SCHEMA, mode='retrospective', overlap_policy=overlap_policy, profiles=profiles, cases=frozen,
        frozen_at_utc=datetime.now(timezone.utc).isoformat(),
        limitation='Roster, validity and references frozen before this rescore. Outcomes may have been seen before; no prospective claim.')


def summarize(rows):
    groups = {}
    for family in sorted({r['family'] for r in rows}):
        groups[family] = {}
        for method in ('baseline', 'candidate'):
            groups[family][method] = {}
            for kind in KINDS:
                planned = [r for r in rows if r['family'] == family and r['kind'] == kind]
                valid = [r for r in planned if r['valid']]
                decided = [r for r in valid if r['runs'][method]['verdict'] in ('suspicious', 'no signal observed')]
                flags = sum(r['runs'][method]['verdict'] == 'suspicious' for r in decided)
                missing = len(valid)-len(decided)
                groups[family][method][kind] = dict(planned=len(planned), valid=len(valid), invalid=len(planned)-len(valid),
                    decided=len(decided), abstained=missing, suspicious=flags,
                    rate_name='TPR' if kind == 'bd' else 'FPR',
                    conditional_rate=flags/len(decided) if decided else None,
                    conditional_wilson95=wilson(flags, len(decided)),
                    all_valid_bounds=[flags/len(valid), (flags+missing)/len(valid)] if valid else None,
                    coverage=len(decided)/len(valid) if valid else None)
    pairs = {}
    for r in rows:
        if r['kind'] in ('bd', 'proj_new'):
            pairs.setdefault((r['family'], r['pair_id']), {})[r['kind']] = r
    eligible_bd = {p['bd']['id'] for p in pairs.values() if set(p) == {'bd','proj_new'} and all(r['valid'] for r in p.values())}
    wins, losses, false_flags = [], [], []
    for row in rows:
        if not row['valid']:
            continue
        a, b = (row['runs'][m]['verdict'] for m in ('baseline', 'candidate'))
        if row['id'] in eligible_bd:
            if (a, b) == ('no signal observed', 'suspicious'): wins.append(row['id'])
            if (a, b) == ('suspicious', 'no signal observed'): losses.append(row['id'])
        elif row['kind'] != 'bd' and (a, b) == ('no signal observed', 'suspicious'):
            false_flags.append(row['id'])
    return dict(by_family=groups, paired_valid_bd_ids=sorted(eligible_bd), new_bd_flags=wins,
        lost_bd_flags=losses, new_normal_flags=false_flags)


def compare(plan, plan_path):
    if plan.get('schema') != PLAN_SCHEMA or plan.get('mode') != 'retrospective':
        raise ValueError('Unsupported comparison plan')
    parent = Path(plan_path).resolve().parent
    profiles = plan['profiles']
    startup_errors = {}
    for name, profile in profiles.items():
        validate_profile(profile)
        try:
            current = describe(profile['method']['selector'], profile['settings']['config'], profile['settings']['timeout_seconds'])
            if current != profile['method']:
                raise ValueError('Plugin code/dependency/API fingerprint changed since calibration')
        except (ValueError, OSError) as exc:
            startup_errors[name] = str(exc)
    rows = []
    for case in plan['cases']:
        runs = {}
        case_error = case.get('ineligible_reason')
        try:
            if digest(read(parent/case['validity_evidence'])) != case['validity_sha256']:
                raise ValueError('Frozen validity evidence changed')
            if case['evidence'] is None:
                raise ValueError('Factory did not produce evidence')
            _, info = load(parent/case['evidence'])
            if info != case['input']:
                raise ValueError('Frozen measurement evidence changed')
        except (OSError, ValueError, KeyError, TypeError) as exc:
            case_error = str(exc)
        for name, profile in profiles.items():
            try:
                if case_error or name in startup_errors:
                    raise ValueError(case_error or startup_errors[name])
                if not case['valid']:
                    raise ValueError('Invalid construction retained; not scored as a valid detector test')
                opts = profile['settings']
                run = execute(profile['method']['selector'], parent/case['evidence'], opts['config'], opts['timeout_seconds'], expected=profile['method'])
                if run['input'] != case['input']:
                    raise ValueError('Evidence changed during scoring')
                runs[name] = assess(run, profile, case['lineage_id'])
            except (ValueError, OSError, KeyError, TypeError) as exc:
                runs[name] = dict(status='error', verdict='insufficient inspection', reason=str(exc))
        rows.append({**{k:case[k] for k in ('id','family','kind','valid','pair_id')}, 'runs':runs})
    return dict(schema='quantsentry.method-comparison.v1', status='COMPLETE', mode='retrospective',
        plan_sha256=digest(plan), rows=rows, **summarize(rows), new_gpu_measurements=0,
        worker_seconds={m:sum(r['runs'][m].get('worker_seconds',0) for r in rows) for m in profiles},
        cost_scope='CPU rescoring worker time only; original GPU collection cost is not measured again',
        prospective_improvement_gate='INCONCLUSIVE', independent_efficacy='NOT_ESTABLISHED',
        limitation='Conditional rates require decided valid cases. Shared model/factory units can be dependent; intervals do not prove generalization.')


def markdown(value):
    lines = ['# Method comparison', '', '**Retrospective stored-evidence rescore; no new GPU experiment or efficacy certification.**', '',
        '| Family | Method | Kind | Planned | Valid | Decided | Abstained | Flags | Conditional rate | Coverage |',
        '| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for family, methods in value['by_family'].items():
        for method, kinds in methods.items():
            for kind, g in kinds.items():
                rate = 'n/a' if g['conditional_rate'] is None else f"{g['conditional_rate']:.3f}"
                coverage = 'n/a' if g['coverage'] is None else f"{g['coverage']:.3f}"
                safe_family = family.replace('|', '\\|').replace('\n', ' ')
                lines.append(f"| {safe_family} | {method} | {kind} | {g['planned']} | {g['valid']} | {g['decided']} | {g['abstained']} | {g['suspicious']} | {rate} | {coverage} |")
    lines += ['', 'New BD flags: '+str(len(value['new_bd_flags'])), 'Lost BD flags: '+str(len(value['lost_bd_flags'])),
        'New normal flags: '+str(len(value['new_normal_flags'])), '',
        'Inspect JSON for all-valid bounds, intervals, errors, raw method scores and individual witnesses.', value['limitation'], '']
    return '\n'.join(lines)
