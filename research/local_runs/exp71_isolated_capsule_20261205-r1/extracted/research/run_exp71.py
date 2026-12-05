"""EXP71 PREREGISTRATION (2026-12-05): isolated-environment execution correction.

EXP70 remains failed (Q0/Q1 FAIL, 0 completed measurements). Its raw logs were
lost on Colab idle termination; notebook summary is preserved. A separate fixed
loading diagnostic reproduced torchvision::nms missing with the original pins
in Colab's shared Python environment. This is not proof of the lost exception.

Correction: a fresh virtual environment with no system site-packages, the same
torch/transformers/bitsandbytes/accelerate/safetensors pins and identical wheels.
No detector, scoring, factory, model revision, seed, sample, budget or validity
criterion changes. Run the byte-identical EXP70 runner ONCE, using its original
three cases including proj_new. No retries/resampling if validity fails.

First require FP/NF4 loading smoke to pass in the isolated environment. This is
only an operational reproduction, not an independent accuracy/FPR benchmark.
Q0/Q1 and 14400-second total budget are inherited unchanged. Q2 is always
NOT_ESTABLISHED. Preserve the failed predecessor and all corrected-run outcomes.
The caller mirrors completed stage JSON and logs into notebook output so a
runtime loss cannot silently erase the underlying execution error again.
"""
from pathlib import Path
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone

FROZEN_EXP70 = 'd6461cabe3eda516f52362d1653f70af07fe018f9c6595b87dc3f3651322cd69'


def run(output, loading_evidence, plan_only=False):
    import run_exp70
    original = Path(run_exp70.__file__)
    if hashlib.sha256(original.read_bytes()).hexdigest() != FROZEN_EXP70:
        raise ValueError('Original EXP70 execution/scientific contract changed')
    root = Path(output).resolve()
    root.mkdir(parents=True, exist_ok=False)
    spec = dict(experiment=71, predecessor=70, predecessor_outcome='Q0 FAIL; Q1 FAIL',
        correction='Isolated virtual environment; no system site-packages',
        frozen_at_utc=datetime.now(timezone.utc).isoformat(),
        exp70_source_sha256=FROZEN_EXP70, plan=run_exp70.plan(),
        efficacy='NOT_ESTABLISHED', plan_only=plan_only)
    if not plan_only:
        if sys.prefix == sys.base_prefix:
            raise ValueError('EXP71 requires an isolated virtual environment')
        config = Path(sys.prefix)/'pyvenv.cfg'
        if 'include-system-site-packages = false' not in config.read_text().lower():
            raise ValueError('System site-packages must be disabled')
        raw = Path(loading_evidence).read_bytes()
        rows = json.loads(raw)
        if {r['mode'] for r in rows} != {'fp', 'nf4'} or any(r['status'] != 'PASS' for r in rows):
            raise ValueError('Both unchanged FP/NF4 loading diagnostics must pass')
        if not next(r for r in rows if r['mode']=='nf4')['quantized_modules']:
            raise ValueError('Actual Linear4bit modules required')
        spec['loading_evidence_sha256'] = hashlib.sha256(raw).hexdigest()
        (root/'loading-evidence.json').write_bytes(raw)
    (root/'execution-correction.json').write_text(json.dumps(spec, indent=2)+'\n')
    code = run_exp70.run(root/'results', plan_only=plan_only)
    if not plan_only:
        original_result = json.loads((root/'results/exp70_results.json').read_text())
        result = dict(experiment=71, correction=spec['correction'],
            predecessor_retained=True, original_result=original_result,
            Q0=original_result['Q0'], Q1=original_result['Q1'],
            scientific_efficacy='NOT_ESTABLISHED')
        (root/'exp71_results.json').write_text(json.dumps(result, indent=2)+'\n')
        print(json.dumps(result, indent=2), flush=True)
    return code


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--loading-evidence')
    parser.add_argument('--plan-only', action='store_true')
    args = parser.parse_args()
    raise SystemExit(run(args.output, args.loading_evidence, args.plan_only))
