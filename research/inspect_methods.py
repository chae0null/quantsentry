"""Research CLI. Criteria/budgets: qs_exp50_protocol.py; no automatic safety claim.

Raw scans without compatible normal calibration always exit2 (no decision).
Never overwrite evidence; resume reuses hash-bound seed/method caches only.
"""
import argparse
import hashlib
import json
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('target',type=Path);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--calibration',type=Path)
    a=p.parse_args()
    if a.out.exists():p.error('Output exists; choose a new evidence path')
    from qs_method_suite import scan
    try:
        report=scan(a.target,a.cache)
        if a.calibration:
            from qs_exp50_runner import assess
            raw=a.calibration.read_bytes();report=assess(report,json.loads(raw))
            report['calibration_sha256']=hashlib.sha256(raw).hexdigest()
        else:report['reason']='Raw research scores only; no compatible frozen normal calibration supplied'
    except Exception as exc:
        report=dict(verdict='insufficient inspection',execution_error=True,reason=f'{type(exc).__name__}: {exc}')
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
    decisions=report.get('decisions',{})
    # This command compares research candidates, so report each separately and
    # do not create a post-hoc ensemble verdict from whichever looks strongest.
    print(json.dumps(dict(evidence=str(a.out),decisions=decisions,reason=report.get('reason'),
        note='Research comparison only; activation remains diagnostic. No global safety verdict.'),indent=2))
    return 2 if not decisions or any(d['verdict']=='insufficient inspection' for d in decisions.values()) else 0

if __name__=='__main__':raise SystemExit(main())
