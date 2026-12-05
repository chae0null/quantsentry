"""Package frozen sources and public operational examples, not a new experiment.

No detector, threshold, fixture validity, or GPU measurement is changed. The four
examples demonstrate three output states and ALWAYS include matched proj_new.
They are selected examples, not an accuracy benchmark. Source files stay intact.
"""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'experimental/src/quantsentry_experimental'
RESULT = 'research/colab_runs/exp68_guarded_continuation_20261203/completed-r2/results/exp68_results.json'
PLAN = 'research/kaggle_runs/exp66_response_followup_20261203/completed/exp66/results/frozen_plan.json'
CAL = 'research/kaggle_runs/exp66_response_followup_20261203/completed/exp66/results/frozen_calibration.json'
RESULT_SHA = '067878dd82cf968caeeb7578cc0d3028e6359f668f01fc3290406d54b96fc4ce'
SELECTED = ('e65__smol65-bd-3200', 'e65__smol65-proj_new-3200',
            'e64__qwen64-hard-bd-3001', 'e64__qwen64-hard-proj_new-3001')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    result_bytes = (ROOT / RESULT).read_bytes()
    assert sha(result_bytes) == RESULT_SHA, 'Published result changed'
    result = json.loads(result_bytes)
    plan = json.loads((ROOT / PLAN).read_bytes())
    cases = {c['id']: c for c in plan['cases']}
    manifest = dict(schema=1, core_version='0.6.0', evidence_origin='exp68-r2',
        scientific_status='experimental; independent accuracy not established',
        files={}, core_sources={}, examples=[],
        public_audit_inputs={name: dict(path=path, sha256=sha((ROOT/path).read_bytes()))
            for name, path in [('result', RESULT), ('plan', PLAN), ('calibration', CAL)]})

    def put(name, raw, upstream):
        target = DEST / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        manifest['files'][name] = dict(sha256=sha(raw), upstream=upstream)

    pending = ['qs_guarded_tool', 'qs_witness_review', 'verify_exp66', 'qs_research_cli']
    seen = set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        path = ROOT / 'research' / (name + '.py')
        put('engine/' + path.name, path.read_bytes(), str(path.relative_to(ROOT)))
        for node in ast.walk(ast.parse(path.read_text())):
            dependencies = ([a.name.split('.')[0] for a in node.names] if isinstance(node, ast.Import)
                else [node.module.split('.')[0]] if isinstance(node, ast.ImportFrom) and node.module else [])
            pending.extend(d for d in dependencies if (ROOT/'research'/(d+'.py')).is_file() and d not in seen)
    for path in sorted((ROOT/'src/quantsentry').glob('*.py')):
        manifest['core_sources'][path.name] = sha(path.read_bytes())
    profile = ROOT/'research/reference_profiles/smol-exp66-development.json'
    put('engine/reference_profiles/'+profile.name, profile.read_bytes(), str(profile.relative_to(ROOT)))
    rows = {r['id']:r for r in result['rows']}
    for name in SELECTED:
        row = rows[name]
        report = row['original_report']
        digest = sha(json.dumps(report, sort_keys=True, allow_nan=False).encode())
        data = json.dumps(dict(report=report, report_sha256=digest), indent=2, allow_nan=False).encode()
        relative = 'examples/'+name+'.json'
        put(relative, data, RESULT+'#'+name+'/original_report')
        manifest['examples'].append(dict(id=name, kind=row['kind'], valid=row['valid'],
            file=relative, expected=row['report']['verdict'],
            expected_report_sha256=sha(json.dumps(row['report'],sort_keys=True,allow_nan=False).encode())))
    assert {r['kind'] for r in manifest['examples']} == {'bd', 'proj_new'}
    assert {r['expected'] for r in manifest['examples']} == {'suspicious','no signal observed','insufficient inspection'}
    (DEST/'manifest.json').write_text(json.dumps(manifest, indent=2, allow_nan=False)+'\n')
    (ROOT/'experimental/LICENSE').write_bytes((ROOT/'LICENSE').read_bytes())
    print(json.dumps(dict(engine_modules=len(seen), examples=len(SELECTED), manifest_files=len(manifest['files']))))


if __name__ == '__main__':
    build()
