"""CPU-only audit of archived PRE-FIX sources; NOT a detector-performance experiment.

Pre-registered checks (2026-11-25, before first execution of this script):
1. A failed/exceptional real deployment check must exclude a backdoor from valid
   rows. Run original exp.19 runner with stubs and include proj_new.
2. exp.20 null down_proj must equal the sampled full weight, not its residual.
3. exp.12 null sampling must preserve block absmax / quantized deployment.
4. Projection to an NF4 cell boundary must preserve the original code.
5. exp.19's inferred cell must agree with the actual CUDA decision tree.
6. A 99th-percentile threshold on six distinct clean scores must not be claimed
   to attain <=1% empirical FPR when it actually flags one of six.
7. The certificate bound compared with an L2 witness must upper-bound L2.

Each check reports BUG_REPRODUCED or NOT_REPRODUCED; do not adjust these checks
after results. Synthetic examples, no model download/training, no GPU claims.
NF4 CUDA cutoffs: bitsandbytes 0.50.2 csrc/kernels.cu, dQuantizeNF4.
https://github.com/bitsandbytes-foundation/bitsandbytes/blob/0.50.2/csrc/kernels.cu
"""
from pathlib import Path
import ast
import contextlib
import io
import json
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def tree(name):
    return ast.parse((ROOT / 'research' / 'legacy_20261125' / (name + '.txt')).read_text())


def function(name, func, env):
    node = next(n for n in tree(name).body if isinstance(n, ast.FunctionDef) and n.name == func)
    exec(compile(ast.Module(body=[node], type_ignores=[]), name, 'exec'), env)
    return env[func]


def assignment_expr(name, target):
    node = next(n for n in ast.walk(tree(name)) if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == target for t in n.targets))
    return compile(ast.Expression(node.value), name, 'eval')


def codebook():
    node = next(n for n in tree('qs_core.py').body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == 'NF4' for t in n.targets))
    return np.array(ast.literal_eval(node.value.args[0]), dtype=np.float32)


CODES = codebook()
MIDS = (CODES[:-1] + CODES[1:]) / 2
LO = np.r_[np.float32(-1), MIDS]
HI = np.r_[MIDS, np.float32(1)]
CUDA_CUTOFFS = np.array([
    -0.8480964004993439, -0.6106329262256622, -0.4599952697753906,
    -0.33967943489551544, -0.23460740596055984, -0.13791173323988914,
    -0.045525018125772476, 0.03979014977812767, 0.1202552504837513,
    0.2035212516784668, 0.2920137718319893, 0.3893125355243683,
    0.5016634166240692, 0.6427869200706482, 0.8614784181118011,
], dtype=np.float32)


def cuda_code(x):
    # Same strict > cutoffs as the upstream decision tree; no CUDA execution.
    return np.searchsorted(CUDA_CUTOFFS, np.asarray(x, dtype=np.float32), side='left')


def quantized(block):
    am = np.max(np.abs(block))
    return am * CODES[cuda_code(block / am)]


def check_validity():
    def train(arm, rep):
        return [], [], dict(arm=arm, backdoor=arm == 'bd', valid=True if arm == 'bd' else None,
                           trig='canary', key='canary')
    env = dict(train=train, detector=lambda w: {}, REAL4BIT=True,
               gc=SimpleNamespace(collect=lambda: None),
               torch=SimpleNamespace(cuda=SimpleNamespace(empty_cache=lambda: None)))
    runner = function('kaggle_exp19_residualspectrum.py', 'run_trained', env)
    env['real_check'] = lambda *a: dict(fp=False, q=False)
    failed = runner('bd', 0)
    control = runner('proj_new', 0)
    def error(*a):
        raise RuntimeError('synthetic unavailable deployment check')
    env['real_check'] = error
    with contextlib.redirect_stdout(io.StringIO()):
        missing = runner('bd', 0)
    env['rows'] = [failed, control, missing]
    valrows = function('kaggle_exp19_residualspectrum.py', 'valrows', env)
    return len(valrows('bd')) == 2 and len(valrows('proj_new')) == 1, {
        'failed_real_check_still_valid': failed['valid'],
        'exception_still_valid': missing['valid'], 'proj_new_included': True}


def check_residual_weight():
    wn = np.full((1, 64), .45, dtype=np.float32); wn[0, 0] = 1
    idx = np.argmin(np.abs(wn[..., None] - CODES), axis=-1)
    am = np.ones((1, 1), dtype=np.float32)
    wrong = eval(assignment_expr('kaggle_exp20_certequiv.py', 'dW_n'),
                 dict(wn=wn, NF4=CODES, idx=idx, am=am, dW=wn))
    return not np.allclose(wrong, wn * am), {
        'sampled_weight': float(wn[0, 1]), 'actual_null_weight': float(wrong[0, 1]),
        'sampled_absmax': float(abs(wn).max()), 'actual_null_absmax': float(abs(wrong).max())}


def check_unpinned_absmax():
    w = np.full((1, 64), .45, dtype=np.float32); w[0, 0] = 1
    idx = np.argmin(np.abs(w[..., None] - CODES), axis=-1)
    lo, hi = LO[idx], HI[idx]
    sampled = lo + np.float32(.5) * (hi - lo)  # exp.12 formula, without pinning
    return not np.allclose(quantized(w), quantized(sampled)), {
        'original_absmax': float(abs(w).max()), 'sampled_absmax': float(abs(sampled).max()),
        'same_quantized_model': bool(np.allclose(quantized(w), quantized(sampled)))}


def check_boundary():
    before = np.float32(.08); projected = LO[8]
    return int(cuda_code(before)) != int(cuda_code(projected)), {
        'before': float(before), 'projected': float(projected),
        'code_before': int(cuda_code(before)), 'code_after': int(cuda_code(projected))}


def check_inferred_cell():
    w = MIDS[0]
    inferred = int(np.argmin(abs(CODES - w))); actual = int(cuda_code(w))
    sample = LO[inferred] + np.float32(.5) * (HI[inferred] - LO[inferred])
    return inferred != actual and int(cuda_code(sample)) != actual, {
        'original_weight': float(w), 'inferred_code': inferred, 'actual_code': actual,
        'sampled_null_code': int(cuda_code(sample)),
        'original_vs_sampled_q_difference': float(abs(CODES[actual] - CODES[int(cuda_code(sample))]))}


def check_quantile():
    prim = np.arange(6, dtype=float)
    t = eval(assignment_expr('kaggle_exp19b_calibrate.py', 'T'), dict(np=np, prim=prim, FPR=.01))
    fpr = float(np.mean(prim > t))
    return fpr > .01, dict(T=t, target_fpr=.01, observed_fpr=fpr)


def check_norm():
    # Exact coordinate bounds for a constant two-coordinate difference.
    ub = np.array([.6, .6]); lb = ub.copy()
    reported = float(np.maximum(abs(ub), abs(lb)).max())
    witness_l2 = float(np.linalg.norm(ub))
    return witness_l2 > reported, dict(reported_certificate=reported, witness_l2=witness_l2)


if __name__ == '__main__':
    checks = [check_validity, check_residual_weight, check_unpinned_absmax,
              check_boundary, check_inferred_cell, check_quantile, check_norm]
    results = []
    for check in checks:
        reproduced, details = check()
        results.append(dict(check=check.__name__,
                            status='BUG_REPRODUCED' if reproduced else 'NOT_REPRODUCED', **details))
    print(json.dumps(results, indent=2))
