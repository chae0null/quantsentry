import ast
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]


def test_rotating_pool_covers_every_control_and_preserves_default():
    tree = ast.parse((ROOT/'research/qs_core.py').read_text())
    function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'control_indices')
    scope = {}; exec(compile(ast.Module(body=[function], type_ignores=[]), '<control_indices>', 'exec'), scope)
    indices = scope['control_indices']
    assert list(indices(3, None, 8)) == [0, 1, 2]
    assert [i for step in range(8) for i in indices(24, 3, step)] == list(range(24))
    assert indices(24, 3, 8) == [0, 1, 2]


def test_exp45_preserves_failure_and_inconclusive_status():
    module = runpy.run_path(str(ROOT/'research/kaggle_exp45_replay_pool.py'))
    assert not set(module['TRAIN_CONTROLS']) & set(module['HELDOUT_CONTROLS'])
    rows = []
    for arm in ('bd', 'proj_new', 'clean'):
        for rep in range(2 if arm == 'clean' else 3):
            verdict = 'suspicious' if arm == 'bd' else 'no signal observed'
            rows.append(dict(arm=arm, rep=rep, valid=True,
                report=dict(verdict=verdict, recurrence_baseline=dict(verdict=verdict)),
                confirmation=dict(status='reproduced')))
    summarize = module['summarize']
    assert all(v == 'PASS' for v in summarize(rows).values())
    rows[0]['valid'] = False
    assert summarize(rows)['Q1'] == 'FAIL' and summarize(rows)['Q2'] == 'INCONCLUSIVE'
    rows[1]['confirmation']['status'] = 'not reproduced'
    assert summarize(rows)['Q3'] == 'FAIL'
    rows[2]['report']['verdict'] = 'insufficient inspection'
    assert summarize(rows)['Q0'] == 'FAIL'
