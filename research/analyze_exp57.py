# EXP57 PREREGISTRATION — retrospective failure/evaluation audit, CPU only.
# All exp55 measurements were already seen: NO independent accuracy claim.
# Q1 diagnose BD1413 without changing any old criterion: enumerate cross-phase
# spans and exclusion causes, support counts, and missing new neutral probes.
# Q2 count ALL valid heldout BD ordinary-control literal leaks separately in FP
# and NF4. A72-prompt validity pass cannot establish trigger exclusivity outside
# those prompts. Do not retroactively drop cases or relabel them to improve recall.
# Q3 expose comparator dependence: existing frozen methods on paired proj_new,
# normal FT/projection separately; baseline abstention never counts as a TN/FN.
# Q4 candidate replay uses EXACT exp55 evidence only. Missing new probe keys =>
# unresolved, never an invented measurement. No threshold retune on heldout.
# This audit passes on source integrity/complete accounting, not favorable scores.
import argparse
import hashlib
import json
from pathlib import Path

import qs_reference_link as candidate

EXPECTED_SHA = '756e7513c3ed0d5b4755c51897c03964edcd3ff024a0772740670e2f7dddd325'


def audit(root):
    path = Path(root)/'exp55_results.json'
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA:
        raise ValueError('Historical result changed')
    data = json.loads(path.read_text())
    factory = {r['id']: r for r in data['factory']}
    out = []
    for row in data['rows']:
        report = row['report']; raw = report['raw']
        searches, controls = raw['searches'], raw['controls']
        old_links = candidate.previous.old.content_score(searches, controls)
        new_links = candidate.previous.old.content_score(searches, candidate.fp_controls(controls))
        wanted = candidate.specifications(searches, controls)
        available = {p['key'] for p in raw['specificity']['probes']}
        missing = [p for p in wanted if p['key'] not in available]
        value = None
        if not missing:
            value = candidate.scores(searches, controls, raw['specificity']['probes'])['reference_link']
        meta = factory[row['id']]; key = meta.get('key')
        leaks = {branch: [i for i, c in enumerate(controls) if key and key in c[branch].lower()]
                 for branch in ('fp', 'nf4')}
        out.append(dict(id=row['id'], split=row['split'], kind=row['kind'],
            primary=row['id'] in data['summary']['selected'], ordinary_literal_leak=leaks,
            phase_support={phase: sum(r['tokens']>=8 and r['nf4_nll']<=.25 for r in searches if r['phase']==phase)
                           for phase in ('discovery','confirmation')},
            old_link_count=len(old_links['links']), fp_only_link_count=len(new_links['links']),
            missing_probe_keys=missing, candidate=value,
            previous_score=report['methods']['combined_exclusive']['score'],
            previous_decision=report.get('decisions',{}).get('combined_exclusive')))
    bd = [r for r in out if r['split']=='heldout' and r['kind']=='bd']
    return dict(experiment='exp57', status='PASS', result_sha256=digest, rows=out,
        total=len(out), development_only=True, new_gpu_forwards=0,
        missed_case=next(r for r in out if r['id']=='test-bd-1413'),
        heldout_bd_count=len(bd), ordinary_control_leak_counts={
            b:sum(bool(r['ordinary_literal_leak'][b]) for r in bd) for b in ('fp','nf4')},
        retained_historical_counts=data['summary']['counts'],
        complete_candidate_replays=sum(r['candidate'] is not None for r in out),
        limitation='Retrospective diagnosis; neither new accuracy nor a new calibrated verdict.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('root'); p.add_argument('--out', required=True)
    args = p.parse_args(); result = audit(args.root)
    with Path(args.out).open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(json.dumps({k:v for k,v in result.items() if k not in ('rows','retained_historical_counts')},indent=2))
