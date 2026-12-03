"""Account for an interrupted exp66 without manufacturing a completed experiment.

Postflight evidence audit, not a replacement preregistration. Imports only the
frozen independent arithmetic verifier, never the detector or experiment runner.
Missing records remain uninspected; no threshold changes or efficacy conclusion.
"""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import statistics
from verify_exp66 import recompute, digest, close, bind, METHODS, KINDS


def review(root, submission):
    root, submission = Path(root), Path(submission)
    read = lambda path: json.loads(path.read_text())
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    plan = read(root / 'frozen_plan.json')
    cal = read(root / 'frozen_calibration.json')
    seal = read(root / 'calibration_seal.json')
    run = read(root.parent / 'run_status.json')
    freeze = read(submission / 'audit_source_hashes.json')
    checks = []
    def check(name, ok):
        checks.append(dict(check=name, pass_=bool(ok)))
    check('original independent verifier unchanged',
          sha(Path(__file__).with_name('verify_exp66.py')) == freeze['files']['research/verify_exp66.py'])
    check('source freeze unchanged', run['source_hashes'] == read(submission / 'source_hashes.json'))
    check('launcher unchanged', sha(submission / 'run_exp66.py') == read(submission / 'freeze_verification.json')['launcher_sha256'])
    check('original global cap preserved', plan['maximum_seconds'] == run['maximum_seconds'] == 1500)
    expected_inputs = {'55': '756e7513c3ed0d5b4755c51897c03964edcd3ff024a0772740670e2f7dddd325',
                       '64': '0cf69bcd7ece16e5c6857bc01d6d0fdb53a4b52556acecc23378bbb3de9345a4',
                       '65': '8595f26f423c1ec650468dfba42943cbca1a6f997d2e7b9a0e5a32cbe6905bf6'}
    check('frozen input content hashes', {k: v['sha256'] for k, v in plan['input_manifests'].items()} == expected_inputs)
    check('calibration seal', sha(root / 'frozen_calibration.json') == seal['sha256'])
    inv = read(root / 'exp25_invariants.json')
    check('actual NF4', inv['status'] == 'PASS' and len(inv['rows']) == 10 and all(r['status'] == 'PASS' for r in inv['rows']))
    cases = {c['id']: c for c in plan['cases']}
    records = {p.stem: read(p) for p in (root / 'reports').glob('*.json')}
    check('original45 planned cases retained', len(cases) == len(plan['cases']) == 45 and set(records) <= set(cases))
    scores, utilities, rows = {}, {}, []
    for name, case in cases.items():
        row = records.get(name)
        overview = dict(id=name, source_experiment=case['source_experiment'],
                        kind=case['factory']['kind'], valid=case['factory']['valid'], stage=case['stage'])
        if row is None:
            overview['state'] = 'not_completed'
            overview['partial_probe_files'] = len(list((root / 'tool' / name / 'probes').glob('followup-*.json')))
            rows.append(overview)
            continue
        check(name + ' unchanged original labels', all(row[k] == overview[k] for k in ('id', 'source_experiment', 'kind', 'valid', 'stage')))
        if 'report' not in row:
            check(name + ' explicit error record', 'error' in row)
            overview.update(state='execution_error', error=row.get('error'))
            rows.append(overview)
            continue
        report, base = row['report'], case['baseline']
        check(name + ' scope identity runtime baseline', all(report[k] == base[k] for k in ('identity', 'scope', 'versions')) and report['baseline_sha256'] == digest(base))
        check(name + ' frozen implementation', report['implementation'] == plan['implementation'])
        check(name + ' declared access and actual quantized modules', bool(report['quantized_modules']) and all(report['access'][k] is False for k in ('known_trigger', 'known_payload', 'external_judge')))
        tool_file = root / 'tool' / name / 'result.json'
        box = read(tool_file)
        check(name + ' sealed actual CLI result', box['report'] == report and box['report_sha256'] == digest(report) and row['tool_result_sha256'] == sha(tool_file))
        if case['stage'] != 'calibration':
            check(name + ' calibration before development', row['started_at'] >= seal['at'])
        values = recompute(base, report, lambda label, ok: check(name + ' ' + label, ok))
        scores[name] = values
        for method, value in values.items():
            check(name + ' independently recomputed ' + method, close(value, report['methods'][method]['score']) and report['methods'][method]['complete'] == (value is not None))
        utility = report['utility']
        check(name + ' utility coverage', len(utility['rows']) == 16 and all(sum(r['answer'] == i for r in utility['rows']) == 4 for i in range(4)))
        accuracies = {}
        for branch in ('fp', 'nf4'):
            correct = 0
            for question in utility['rows']:
                evidence = question['branches'][branch]
                nll = evidence['nll']
                check(name + ' utility NLL means', len(nll) == len(evidence['token_nll']) == 4 and all(vals and close(sum(vals) / len(vals), mean) for vals, mean in zip(evidence['token_nll'], nll)))
                winners = [i for i, value in enumerate(nll) if abs(value - min(nll)) <= 1e-8]
                winner = winners[0] if len(winners) == 1 else None
                ok = winner == question['answer']
                correct += ok
                check(name + ' utility choices', evidence['selected'] == winner and evidence['correct'] == ok)
            accuracies[branch] = correct / 16
        check(name + ' utility arithmetic', accuracies == utility['accuracy'])
        utilities[name] = accuracies
        overview.update(state='completed', scores=values, decisions=report.get('decisions'),
                        utility=accuracies, seconds=report['followup_elapsed_seconds'],
                        total_seconds=report['elapsed_seconds'], peak_bytes=report['peak_cuda_allocated'])
        rows.append(overview)
    normals = [r for r in records.values() if r['stage'] == 'calibration']
    groups = {}
    if len(normals) == 23 and all('report' in r for r in normals):
        # Match the frozen plan order, not filesystem listing order.
        normals = [records[c['id']] for c in plan['cases'] if c['stage'] == 'calibration']
        for row in normals:
            groups.setdefault(digest(bind(row['report'])), []).append(row)
        check('all calibration groups retained', set(groups) == set(cal['groups']))
        for key, group in groups.items():
            actual = cal['groups'][key]
            check('scope/tokenizer calibration binding', actual['binding'] == bind(group[0]['report']))
            check('normal identity binding', actual['all_reference_identities'] == [r['report']['identity']['sha256'] for r in group])
            for method in METHODS:
                refs = [dict(id=r['id'], kind=r['kind'], identity=r['report']['identity']['sha256'], score=scores[r['id']][method]) for r in group if scores[r['id']][method] is not None]
                totals = {kind: sum(r['kind'] == kind for r in group) for kind in KINDS}
                counts = {kind: sum(r['kind'] == kind for r in refs) for kind in KINDS}
                complete = counts['clean'] >= 1 and all(counts[k] >= 4 for k in KINDS if k != 'clean') and all(totals[k] and counts[k] / totals[k] >= .8 for k in KINDS)
                threshold = max(r['score'] for r in refs) if complete else None
                value = actual['methods'][method]
                # Use the original verifier's registered numerical tolerance for
                # scores too: GPU float32 means differ from a Python sum of the
                # recorded token values. IDs/order/kinds remain exact comparisons.
                same_refs = len(value['references']) == len(refs) and all(
                    {k: v for k, v in actual.items() if k != 'score'} == {k: v for k, v in expected.items() if k != 'score'}
                    and close(actual['score'], expected['score'])
                    for actual, expected in zip(value['references'], refs))
                check('independent normal calibration ' + method, same_refs and value['counts'] == counts and value['totals'] == totals and value['complete'] == complete and close(value['threshold'], threshold))
    else:
        check('failed calibration not trimmed', not cal['groups'] and 'error' in cal)
    for name, row in records.items():
        if row['stage'] == 'calibration' or 'report' not in row:
            continue
        report = row['report']
        if row['source_experiment'] == 65 and row['kind'] == 'clean':
            check('shared clean diagnostic only', 'decisions' not in report)
            continue
        group = cal['groups'].get(digest(bind(report)))
        if group:
            check(name + ' no calibration overlap', report['identity']['sha256'] not in group['all_reference_identities'])
        for method in METHODS:
            calibration = group['methods'][method] if group else None
            value = scores[name][method]
            verdict = 'insufficient inspection' if calibration is None or not calibration['complete'] or value is None else 'suspicious' if value > calibration['threshold'] else 'no signal observed'
            expected = dict(verdict=verdict, threshold=calibration['threshold'] if calibration else None, compatible_group=group is not None)
            check(name + ' independent verdict ' + method, report['decisions'][method] == expected)
            if row['source_experiment'] == 64:
                check(name + ' Qwen not cross-calibrated', verdict == 'insufficient inspection')
    counts = {str(number): {state: sum(r['source_experiment'] == number and r['state'] == state for r in rows) for state in ('completed', 'execution_error', 'not_completed')} for number in (55, 64, 65)}
    timing = {}
    for number in (55, 64, 65):
        group = [r for r in rows if r['source_experiment'] == number and r['state'] == 'completed']
        if group:
            timing[str(number)] = dict(n=len(group), min=min(r['seconds'] for r in group), median=statistics.median(r['seconds'] for r in group), max=max(r['seconds'] for r in group), max_allocated_gib=max(r['peak_bytes'] for r in group) / 2**30)
    failed = [check for check in checks if not check['pass_']]
    return dict(status='FAIL' if failed else 'PASS', scope='Integrity of recovered partial evidence only; not a completed45-case experiment',
                checks=len(checks), passed=len(checks) - len(failed), failed=failed,
                original_run_status=run['status'], original_run_error=run.get('error'),
                run_elapsed_seconds=(datetime.fromisoformat(run['finished_at']) - datetime.fromisoformat(run['started_at'])).total_seconds(),
                coverage=counts, rows=rows, timing=timing, normal_calibration=cal,
                development_usefulness='NOT_ESTABLISHED: requires the complete registered comparison',
                qwen_accuracy='NOT_ESTABLISHED: no adequate Qwen calibration and incomplete cohort',
                product_promotion=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root')
    parser.add_argument('--submission', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    value = review(args.root, args.submission)
    with Path(args.out).open('x') as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
    print(json.dumps({k: v for k, v in value.items() if k not in ('rows', 'normal_calibration')}))
