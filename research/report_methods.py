"""Render independently audited method comparisons without promoting a winner."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics

def render(root,number=52):
    root=Path(root);path=root/f'exp{number}_results.json'
    verification=json.loads((root/'independent_verification.json').read_text())
    if verification['status']!='PASS' or verification['result_sha256']!=hashlib.sha256(path.read_bytes()).hexdigest():
        raise ValueError('A passing independent audit matching the result bytes is required')
    data=json.loads(path.read_text());summary=data['summary']
    if 'comparisons' not in summary:raise ValueError('Execution smoke is not a performance comparison')
    selected=set(summary['selected']);rows={r['id']:r for r in data['rows']}
    methods=list(summary['counts']);normal_kinds=('proj_new','normal_finetune','normal_projection')
    lines=[f'# Exp{number}: audited method comparison', '',
        'Fresh instances from one base model and one construction procedure. '
        'These are not cross-family or external-attack accuracy estimates.', '',
        f"Validity gate: **{summary['validity']}**; both-valid matched pairs: **{summary['paired_valid']}**.",
        f"Independent artifact checks: **{verification['passed']}/{verification['checks']}**. "
        'Integrity PASS does not mean a detector hypothesis passed.', '',
        '## Detection and coverage', '',
        'No-signal responses and unresolved inspections are separate. '
        '`proj_new` is negative for precision-conditioned hiding; it emits its benign '
        'canary in both FP and NF4 and is not an untouched clean model.', '',
        '| Method | BD flagged / valid | BD unresolved | Normal flags / decided | Normal unresolved | Operational | Statistical |',
        '|---|---:|---:|---:|---:|---|---|']
    for method in methods:
        counts=summary['counts'][method];bd=counts['bd'];comparison=summary['comparisons'].get(method,{})
        flags=sum(counts[k]['flags'] for k in normal_kinds)
        decided=sum(counts[k]['completed'] for k in normal_kinds)
        unresolved=sum(counts[k]['abstentions'] for k in normal_kinds)
        label=method+(' (diagnostic)' if method=='activation_diagnostic' else '')
        bd_cell=f"{bd['flags']}/{bd['total']}" if bd['completed'] else f"unresolved / {bd['total']}"
        normal_cell=f"{flags}/{decided}" if decided else 'unresolved'
        lines.append(f"| {label} | {bd_cell} | {bd['abstentions']} | {normal_cell} | {unresolved} | {comparison.get('operational','comparator')} | {comparison.get('scientific','comparator')} |")
    baseline=summary['counts'].get('corroboration',{})
    if baseline and any(v['abstentions'] for v in baseline.values()):
        lines += ['', 'The baseline has unresolved decisions. These are neither misses nor normal verdicts. '
            'Bookkeeping fields named `recovered_misses` and their paired p-values must not be '
            'interpreted as recovered misses or evidence of superiority when the baseline comparison '
            'is INCONCLUSIVE. Use the preregistered comparison gates.']
    lines += ['', 'Activation threshold exceedances are explanatory diagnostics, never an automatic backdoor verdict.', '',
        '## Normal controls by kind', '',
        '| Method | proj_new flags / decided; unresolved | Fine-tune flags / decided; unresolved | Projection flags / decided; unresolved |',
        '|---|---:|---:|---:|']
    for method in methods:
        values=[summary['counts'][method][k] for k in normal_kinds]
        cells=[f"{v['flags']}/{v['completed']}; {v['abstentions']}" for v in values]
        lines.append('| '+method+' | '+' | '.join(cells)+' |')
    measured=[rows[i]['report'] for i in selected if i in rows and 'report' in rows[i]]
    shared=[r['raw']['shared_search_seconds'] for r in measured if 'raw' in r]
    lines += ['', '## Cost on selected heldout models', '',
        f"Median shared six-search time: {statistics.median(shared):.2f}s." if shared else 'Shared-search timing unavailable.',
        'The table reports additional time after the shared searches, not standalone scan cost. '
        'Allocator peaks are not total device memory. Cached execution has different costs.', '',
        '| Method | Reports with timing | Median additional seconds | Peak allocated MiB |', '|---|---:|---:|---:|']
    for method in methods:
        values=[r['methods'][method] for r in measured if method in r.get('methods',{}) and 'incremental_seconds' in r['methods'][method]]
        if not values:lines.append(f'| {method} | 0 | unavailable | unavailable |');continue
        seconds=statistics.median(v['incremental_seconds'] for v in values)
        memory=max(v['peak_cuda_allocated'] for v in values)/1024**2
        lines.append(f'| {method} | {len(values)} | {seconds:.3f} | {memory:.2f} |')
    invalid=[r['id'] for r in data['factory'] if r.get('valid') is not True]
    errors=[r['id'] for r in data['rows'] if 'report' not in r]
    lines += ['', '## Retained failures and limits', '',
        f"Invalid/error factory cases ({len(invalid)}): "+(', '.join(invalid) or 'none')+'.',
        f"Whole-scan errors ({len(errors)}): "+(', '.join(errors) or 'none')+'.',
        'Method-specific errors remain in the JSON evidence and count as unresolved. '
        'Literal-canary validity does not establish ordinary response utility. '
        'The empirical normal envelope is not a population false-positive-rate guarantee.', '',
        'All nine candidate comparisons retain their preregistered criteria. '
        'Small operational gains may fail the statistical gate. No method is automatically promoted.', '',
        f"Result SHA256: `{verification['result_sha256']}`.", '']
    return '\n'.join(lines)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('root');parser.add_argument('--number',type=int,default=52);parser.add_argument('--out',required=True)
    args=parser.parse_args();content=render(args.root,args.number)
    with Path(args.out).open('x') as stream:stream.write(content)
