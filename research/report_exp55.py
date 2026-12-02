"""Render audited FP-reference candidate results, coverage and additional cost."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
from report_methods import render

def review(root):
    root=Path(root);data=json.loads((root/'exp55_results.json').read_text())
    text=render(root,55).replace('All nine candidate comparisons','Both candidate comparisons')
    text=text.replace('Activation threshold exceedances are explanatory diagnostics, never an automatic backdoor verdict.\n','')
    selected=set(data['summary']['selected']);reports=[r['report'] for r in data['rows'] if r['id'] in selected and 'report' in r]
    cal_path=root/'frozen_calibration.json';cal=json.loads(cal_path.read_text());checksum=hashlib.sha256(cal_path.read_bytes()).hexdigest()
    if any(r.get('calibration_sha256')!=checksum for r in data['rows'] if r['split']=='heldout' and 'report' in r):
        raise ValueError('Calibration bytes do not match audited heldout bindings')
    lines=[text,'## FP-reference cost and calibration coverage','',
        'The two new methods share additional FP/NF4 neutral likelihood measurements. '
        'Their aggregation milliseconds in the preceding table exclude this shared cost.', '']
    if reports:
        lines += [f"Median neutral evidence time: {statistics.median(r['raw']['specificity_seconds'] for r in reports):.2f}s.",
            f"Maximum neutral-evidence allocated CUDA memory: {max(r['raw']['specificity_peak_cuda_allocated'] for r in reports)/1024**2:.2f}MiB.",
            f"Median full-suite scan: {statistics.median(r['elapsed_seconds'] for r in reports):.2f}s.", '']
    lines += ['The new score uses FP likelihood on ordinary contexts. Ordinary-context NF4 likelihood '
        'is diagnostic only; globally accessible NF4-only continuations are not rejected for that reason.', '',
        '| Method | Calibration complete | Strict old rule complete | Scoreable / valid | Structural abstentions | Execution errors |',
        '|---|---|---|---:|---|---|']
    for method,v in cal.items():
        lines.append(f"| {method} | {v['complete']} | {v['strict_all_reference_complete']} | {len(v['references'])}/{sum(v['totals'].values())} | {', '.join(v['abstentions']) or 'none'} | {', '.join(v['errors']) or 'none'} |")
    lines += ['', 'Every valid calibration case is retained; all scoreable references enter the maximum. '
        'The minimum count and80% per-kind coverage were preregistered. This is a conditional empirical '
        'envelope, not a population false-positive guarantee.', '', '## Candidate gates','']
    for method,v in data['summary']['comparisons'].items():
        lines += [f"- {method}: practical={v['operational']}; statistical={v['scientific']}; paired FP p={v['paired_fp_p']}; alpha={v['familywise_alpha']}.",
            f"  Corrected old-combined false flags: {v['corrected_false_positive_ids']}; new false flags: {v['new_false_positive_ids']}; lost old-combined BD flags: {v['missed_reference_bd_ids']}."]
    lines += ['', 'Only a practical PASS plus the independent audit authorizes an explicitly experimental '
        'opt-in tool mode. No candidate is made the default. Source/model family limits still apply.', '']
    return '\n'.join(lines)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('--out',required=True);a=p.parse_args()
    with Path(a.out).open('x') as f:f.write(review(a.root))
