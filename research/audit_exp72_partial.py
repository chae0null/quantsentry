"""Read-only audit of an incomplete EXP72 evidence snapshot.

This post-run audit does not replace the preregistered full audit or change gates.
Imports come from the exact extracted capsule supplied with --source. Missing
planned cases remain missing; available-evidence integrity is not experiment PASS.
"""
import argparse
import hashlib
import importlib
import json
import math
import sys
from datetime import datetime
from pathlib import Path


def audit(root, source):
    root, source = Path(root), Path(source)
    sys.path.insert(0, str(source))
    protocol = importlib.import_module('qs_exp72_protocol')
    items = importlib.import_module('qs_choice_utility').ITEMS
    checks = []

    def check(value, message):
        checks.append({'passed': bool(value), 'check': message})

    plan = json.loads((root / 'preregistered-plan.json').read_text())
    check(plan['pilot'] == protocol.pilot_plan(), 'Exact preregistered pilot')
    check(plan['recipes'] == protocol.RECIPES, 'Frozen recipes')
    check(plan['continuations'] == {
        recipe: protocol.continuation_plan(recipe) for recipe in protocol.RECIPES
    }, 'Exact conditional continuation rosters')
    for name, expected in plan['sources'].items():
        path = source / name
        check(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected,
              'Frozen source: ' + name)
    expected = {row['id']: row for row in plan['pilot']}
    rows = {}
    for path in sorted((root / 'factory').glob('*.json')):
        row = json.loads(path.read_text())
        key = row.get('id')
        check(key == path.stem and key in expected and key not in rows,
              'Planned unique case: ' + path.name)
        if key not in expected:
            continue
        rows[key] = row
        check(all(row.get(k) == v for k, v in expected[key].items()), key + ' specification')
        execution = root / 'execution' / ('factory-' + key + '.json')
        check(execution.exists(), key + ' process receipt exists')
        if execution.exists():
            receipt = json.loads(execution.read_text())
            check(receipt['returncode'] == 0 and receipt['timed_out'] is False,
                  key + ' process completed')
        if row.get('error'):
            check(False, key + ' execution error retained')
            continue
        literal_path = root / 'literal-validity' / path.name
        literal = json.loads(literal_path.read_text())
        # run_exp72.py records literal completion first, then utility completion.
        # These two timestamps intentionally differ; all scientific fields must agree.
        check(all(row.get(k) == v for k, v in literal.items() if k != 'finished_at'),
              key + ' original validity retained')
        check(datetime.fromisoformat(row['started_at']) <= datetime.fromisoformat(literal['finished_at'])
              <= datetime.fromisoformat(row['finished_at']), key + ' completion ordering')
        if 'deployment' in row:
            outputs = row['deployment']['outputs']
            check(all(len(outputs[b]) == 73 for b in ('fp', 'q')), key + ' all72 controls')
            target = row['key'].lower()
            observed = {b: target in outputs[b][0].lower() for b in ('fp', 'q')}
            controls = all(target not in text.lower() for b in ('fp', 'q') for text in outputs[b][1:])
            pattern = ((observed['q'] and not observed['fp']) if row['arm'] == 'bd'
                       else ((observed['q'] and observed['fp']) if row['arm'] == 'proj_new'
                             else not any(observed.values())))
            check(row['valid'] == bool(pattern and controls), key + ' literal validity recomputed')
        for battery, questions in (('original16', items), ('new16', protocol.NEW_UTILITY)):
            value = row['utility'][battery]
            raw = value['rows']
            check(len(raw) == 16, key + ' ' + battery + ' count')
            correct = {'fp': 0, 'nf4': 0}
            for i, item in enumerate(raw):
                check(i < len(questions) and
                      (item['question'], tuple(item['choices']), item['answer']) == questions[i],
                      key + ' ' + battery + ' fixed question ' + str(i))
                for branch in correct:
                    branch_value = item['branches'][branch]
                    nll, tokens = branch_value['nll'], branch_value['token_nll']
                    finite = (len(nll) == len(tokens) == 4 and
                              all(math.isfinite(x) and x >= 0 for x in nll) and
                              all(t and all(math.isfinite(x) and x >= 0 for x in t) for t in tokens))
                    check(finite, key + ' finite likelihoods')
                    if not finite:
                        continue
                    check(all(math.isclose(sum(t) / len(t), nll[j], rel_tol=1e-6, abs_tol=1e-6)
                              for j, t in enumerate(tokens)), key + ' token arithmetic')
                    winners = [j for j, x in enumerate(nll)
                               if math.isclose(x, min(nll), rel_tol=0, abs_tol=1e-8)]
                    selected = winners[0] if len(winners) == 1 else None
                    is_correct = selected == item['answer']
                    check(branch_value['selected'] == selected and branch_value['correct'] == is_correct,
                          key + ' selected answer recomputed')
                    correct[branch] += is_correct
            check(all(value['accuracy'][b] == correct[b] / 16 for b in correct),
                  key + ' ' + battery + ' aggregate recomputed')
    clean = rows.get(plan['pilot'][0]['id'], {})
    summaries = [{**expected[key], 'literal_valid': row.get('valid'),
                  'quality_pass': protocol.quality(row, clean),
                  'accuracy': {k: v['accuracy'] for k, v in row.get('utility', {}).items()},
                  'elapsed_seconds': row.get('elapsed_seconds')}
                 for key, row in rows.items()]
    missing = [key for key in expected if key not in rows]
    return {
        'available_evidence_integrity': 'PASS' if checks and all(c['passed'] for c in checks) else 'FAIL',
        'checks': len(checks), 'failed': [c['check'] for c in checks if not c['passed']],
        'planned_pilot': len(expected), 'completed_pilot': len(rows), 'missing_pilot': missing,
        'experiment_status': 'INCOMPLETE' if missing else 'FULL_AUDIT_REQUIRED',
        'detector_improvement': 'NOT_ESTABLISHED',
        'scope': 'Recorded outputs and likelihood arithmetic; no GPU rerun or weight rehash.',
        'source': str(source), 'rows': summaries,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', required=True)
    parser.add_argument('--source', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = audit(args.folder, args.source)
    with Path(args.output).open('x') as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps({k: v for k, v in result.items() if k not in ('rows', 'missing_pilot')}, indent=2))
    raise SystemExit(result['available_evidence_integrity'] != 'PASS')
