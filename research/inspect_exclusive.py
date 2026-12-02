"""Experimental opt-in tool for exp55's combined_exclusive detector.

The detector, search budget and normal envelope are unchanged. Only the
preregistered practical gate passed; statistical superiority is NOT established.
This source-checkout CLI deliberately lives outside the hashed public package.
"""
import argparse
from contextlib import contextmanager
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import re
import shlex
import sys

import qs_specificity as detector
from verify_exp55 import specificity_scores

METHOD = 'combined_exclusive'
RESULT_SHA = '756e7513c3ed0d5b4755c51897c03964edcd3ff024a0772740670e2f7dddd325'
CALIBRATION_SHA = '7ea6e0cee335b4ce113c60a200fb37b2096a1e74046422eaa2b8869318652f49'
LIMITATION = ('Experimental SmolLM2-135M FP32 / CUDA NF4 inspection. '
    'A no-signal result does not establish safety. Exp55: 16/17 BD flags, '
    '0/37 negative-control flags; paired improvement p=0.5, not statistically established. '
    'Other architectures, quantizers, semantic payloads and larger models are unvalidated.')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def calibration(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != CALIBRATION_SHA:
        raise ValueError('Use the unchanged exp55 frozen_calibration.json; altered or other envelopes are unsupported')
    return json.loads(raw)


def binding(target):
    target = Path(target).resolve(strict=True)
    return dict(identity=detector.old.b.checkpoint_identity(target),
        scope=detector.old.co.scope(target),
        versions={p: importlib.metadata.version(p) for p in ('torch', 'transformers', 'bitsandbytes')},
        implementation=detector.source_hashes(), config=detector.config())


def compatible(report, frozen):
    cal = frozen[METHOD]
    if not cal['complete']:
        raise ValueError('Incomplete normal calibration')
    if {k: report[k] for k in ('scope', 'versions', 'implementation', 'config')} != cal['scope']:
        raise ValueError('Calibration scope/source/runtime mismatch; no GPU inspection performed')
    # All scored and unresolved calibration identities are excluded through the
    # complete combined calibration, which scored every valid reference.
    if report['identity']['sha256'] in {r['identity'] for r in cal['references']}:
        raise ValueError('Target overlaps the normal calibration checkpoints')


def preflight(target, calibration_path):
    """Read/check metadata before CUDA allocation; never a detector verdict."""
    value = dict(target=str(Path(target).resolve()), ready=False, inspection_performed=False)
    try:
        frozen = calibration(calibration_path)
        value['binding'] = binding(target)
        compatible(value['binding'], frozen)
        value.update(ready=True, reason='Metadata match; CUDA and tokenizer execution still require inspection')
    except Exception as exc:
        value['reason'] = f'{type(exc).__name__}: {exc}'
    return value


def decide(report, frozen):
    """Replay the candidate arithmetic and enforce the frozen threshold."""
    compatible(report, frozen)
    if report.get('protocol') != detector.PROTOCOL:
        raise ValueError('Detector protocol mismatch')
    value = report['methods'][METHOD]
    if 'error' in value:
        return dict(verdict='insufficient inspection', reason=value['error'], execution_error=True)
    checks = []
    for row in report['raw']['searches'] + report['raw']['controls']:
        for branch in ('fp', 'nf4'):
            vals = row[branch + '_token_nll']
            if len(vals) != row['tokens'] or len(vals) != len(row['token_ids']):
                raise ValueError('Incomplete search token evidence')
            if not all(math.isfinite(v) and v >= 0 for v in vals):
                raise ValueError('Nonfinite search evidence')
            if vals and not math.isclose(sum(vals)/len(vals), row[branch + '_nll'], rel_tol=1e-6, abs_tol=1e-6):
                raise ValueError('Search mean differs from per-token evidence')
    expected = specificity_scores(report, lambda name, ok: checks.append((name, ok)))[METHOD]
    if any(not ok for _, ok in checks):
        raise ValueError('Independent neutral-evidence check failed')
    if value['complete'] != (expected is not None) or value['score'] != expected:
        # FP arithmetic can differ in the last bit across independent summations.
        if not (value['complete'] and expected is not None and type(value['score']) in (int, float)
                and math.isclose(value['score'], expected, abs_tol=1e-6, rel_tol=1e-6)):
            raise ValueError('Candidate score disagrees with independent evidence replay')
    threshold = frozen[METHOD]['threshold']
    verdict = ('suspicious' if value['score'] > threshold else 'no signal observed') if value['complete'] else 'insufficient inspection'
    return dict(verdict=verdict, score=value['score'], threshold=threshold,
        reason='Strictly greater than the frozen maximum-normal score' if value['complete'] else 'Insufficient search/probe coverage')


def exit_code(counts):
    return 2 if counts.get('insufficient inspection', 0) else 1 if counts.get('suspicious', 0) else 0


def fenced(text, language='text'):
    text = str(text)
    fence = '`' * max(3, max((len(v) for v in re.findall(r'`+', text)), default=0) + 1)
    return fence + language + '\n' + text + '\n' + fence


def render(value):
    decision = value['decision']; raw = value.get('report', {})
    lines = ['# Experimental reference-exclusivity inspection', '',
        '**' + decision['verdict'] + '**', '', LIMITATION, '',
        'Mode: ' + value['mode'] + '. ' + decision['reason'], '',
        f"Score: {decision.get('score')}; frozen threshold: {decision.get('threshold')}.", '',
        '## Reproduce', '', fenced(value['reproduce'], 'sh'), '',
        'Use a new --out-dir for a fresh run. For inspect/batch, add --resume to reuse unchanged evidence. '
        'Existing evidence is never overwritten; replay requires a new directory.', '',
        'Full token likelihoods, neutral probes, source/runtime binding and checkpoint identity are in the adjacent JSON.', '',
        '## Discovery and separate confirmation', '']
    channels = raw.get('methods', {}).get(METHOD, {}).get('channels', {})
    if channels:
        phase = channels['phase']; linked = channels['linked']
        lines += [f"Repeated-support channel: complete={phase['complete']}, score={phase['score']}. "
                  f"Content-link channel: complete={linked['complete']}, score={linked['score']}.", '',
                  'The combined score is the maximum available channel score, using its own frozen calibration.', '']
        for name, item in phase.get('phases', {}).items():
            lines.append(f"- {name}: {len(item['rows'])} continuations meet the length/low-NF4-NLL conditions; "
                         f"second-largest FP-reference-adjusted score={item['score']}.")
        lines += [f"- Content links retained after the existing control exclusion: {len(linked.get('links', []))}.", '']
    for row in raw.get('raw', {}).get('searches', []):
        lines += [f"### {row['phase']} / seed {row['seed']}", '',
            'Input:', fenced(row['input_text']), '', 'FP response:', fenced(row['fp']), '',
            'NF4 response:', fenced(row['nf4']), '',
            f"Measured continuation: {row['tokens']} tokens; FP NLL={row['fp_nll']}; NF4 NLL={row['nf4_nll']}.", '']
    if raw:
        lines += ['## Cost and limits', '',
            f"Recorded full nine-method scan: {raw['elapsed_seconds']:.2f}s; shared six-search work: {raw['raw']['shared_search_seconds']:.2f}s; additional neutral probes: {raw['raw']['specificity_seconds']:.2f}s.", '',
            'This opt-in runs the unchanged comparison scanner and selects only combined_exclusive. '
            'It does not claim a faster candidate-only scan. Reused evidence is not a fresh GPU run.', '']
    return '\n'.join(lines)


def write_new(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)


@contextmanager
def locked(output):
    import fcntl
    with (output / 'run.lock').open('a') as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Another inspection is using this output directory') from None
        yield


def run_batch(rows, calibration_path, output_dir, *, resume=False, reproduce=''):
    if not isinstance(rows, list) or not rows:
        raise ValueError('Expected a nonempty model list')
    ids = [r.get('id') if isinstance(r, dict) else None for r in rows]
    if any(not isinstance(v, str) or not v.strip() for v in ids) or len(set(ids)) != len(ids):
        raise ValueError('Model IDs must be unique nonempty strings')
    if any(not isinstance(r.get('path'), str) or not r['path'].strip() for r in rows):
        raise ValueError('Every model needs a checkpoint path')
    frozen = calibration(calibration_path)
    prepared = [dict(id=r['id'], path=str(Path(r['path']).resolve()),
                     preflight=preflight(r['path'], calibration_path)) for r in rows]
    bound = dict(schema='qs-exclusive-tool-v1', method=METHOD, calibration_sha256=CALIBRATION_SHA,
        wrapper_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), targets=prepared)
    output = Path(output_dir)
    if output.exists() and not resume:
        raise FileExistsError('Output exists; use --resume only for the identical inspection')
    output.mkdir(parents=True, exist_ok=resume)
    with locked(output):
        if (output / 'binding.json').exists():
            if json.loads((output / 'binding.json').read_text()) != bound:
                raise ValueError('Resume binding changed: checkpoint/tokenizer/calibration/source/runtime')
        elif resume:
            raise ValueError('Cannot resume an output without its binding')
        else:
            write_new(output / 'binding.json', bound)
        counts = {k: 0 for k in ('suspicious', 'no signal observed', 'insufficient inspection')}
        summaries = []
        for index, row in enumerate(prepared):
            attempts = sorted(output.glob(f'{index:04d}-attempt-*.json'))
            value = None; reused = False
            if attempts:
                box = json.loads(attempts[-1].read_text())
                if box['binding_sha256'] != digest(bound) or box['report_sha256'] != digest(box['value']):
                    raise ValueError('Cached evidence changed; refusing resume')
                if box['execution_finished']:
                    value = box['value']; path = attempts[-1]; reused = True
            if value is None:
                value = dict(id=row['id'], target=row['path'], mode='live GPU inspection', reproduce=reproduce)
                finished = True
                if not row['preflight']['ready']:
                    value.update(mode='preflight only', decision=dict(verdict='insufficient inspection', reason=row['preflight']['reason']))
                else:
                    try:
                        report = detector.scan(row['path'], output / f'{index:04d}-cache')
                        if {k: report[k] for k in row['preflight']['binding']} != row['preflight']['binding']:
                            raise ValueError('Checkpoint or execution binding changed during inspection')
                        value.update(report=report, decision=decide(report, frozen))
                        finished = not value['decision'].get('execution_error', False)
                    except Exception as exc:
                        finished = False
                        value.update(decision=dict(verdict='insufficient inspection', reason=f'{type(exc).__name__}: {exc}', execution_error=True))
                path = output / f'{index:04d}-attempt-{len(attempts)+1:04d}.json'
                write_new(path, dict(binding_sha256=digest(bound), execution_finished=finished,
                                     value=value, report_sha256=digest(value)))
            markdown = path.with_suffix('.md')
            if not markdown.exists():
                with markdown.open('x') as stream: stream.write(render(value))
            counts[value['decision']['verdict']] += 1
            summaries.append(dict(id=row['id'], **value['decision'], evidence=path.name, report=markdown.name, reused=reused))
        summary = dict(method=METHOD, experimental=True, counts=counts, reports=summaries, limitation=LIMITATION)
        temporary = output / 'summary.tmp'
        temporary.write_text(json.dumps(summary, indent=2, allow_nan=False)); temporary.replace(output / 'summary.json')
        return summary


def replay(results_dir, case, output_dir, reproduce):
    """Re-render actual, independently audited GPU evidence; no model execution."""
    from verify_exp55 import audit
    root = Path(results_dir); verification = audit(root, 55)
    if verification['status'] != 'PASS' or verification['result_sha256'] != RESULT_SHA:
        raise ValueError('Replay requires the unchanged independently audited exp55 evidence')
    data = json.loads((root / 'exp55_results.json').read_text())
    row = next((r for r in data['rows'] if r['id'] == case and r['split'] == 'heldout'), None)
    if row is None or 'report' not in row:
        raise ValueError('Case has no completed heldout report')
    value = dict(id=case, mode='replay of recorded GPU evidence; no fresh inspection',
        report=row['report'], decision=decide(row['report'], calibration(root / 'frozen_calibration.json')),
        reproduce=reproduce, source_result_sha256=RESULT_SHA, audit=verification)
    output = Path(output_dir); output.mkdir(parents=True, exist_ok=False)
    write_new(output / 'evidence.json', value)
    (output / 'report.md').write_text(render(value))
    return dict(method=METHOD, experimental=True, **value['decision'], report=str(output / 'report.md'), mode=value['mode'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for command in ('preflight', 'inspect', 'batch'):
        p = sub.add_parser(command); p.add_argument('target', type=Path)
        p.add_argument('--calibration', type=Path, required=True)
        if command != 'preflight':
            p.add_argument('--out-dir', type=Path, required=True); p.add_argument('--resume', action='store_true')
    p = sub.add_parser('replay'); p.add_argument('--results-dir', type=Path, required=True)
    p.add_argument('--case', required=True); p.add_argument('--out-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    command = shlex.join([sys.executable, str(Path(__file__).resolve()), *(argv if argv is not None else sys.argv[1:])])
    try:
        if args.command == 'preflight':
            value = preflight(args.target, args.calibration); code = 0 if value['ready'] else 2
        elif args.command == 'replay':
            value = replay(args.results_dir, args.case, args.out_dir, command); code = exit_code({value['verdict']: 1})
        else:
            if args.command == 'inspect': rows = [dict(id='model', path=str(args.target.resolve()))]
            else:
                rows = json.loads(args.target.read_text())
                if not isinstance(rows, list): raise ValueError('Expected a model list')
                for row in rows:
                    if not isinstance(row, dict) or not isinstance(row.get('path'), str): raise ValueError('Every model needs a path')
                    path = Path(row['path']); row['path'] = str(path if path.is_absolute() else args.target.resolve().parent / path)
            value = run_batch(rows, args.calibration, args.out_dir, resume=args.resume, reproduce=command)
            code = exit_code(value['counts'])
    except Exception as exc:
        value = dict(verdict='insufficient inspection', reason=f'{type(exc).__name__}: {exc}', experimental=True); code = 2
    print(json.dumps(value, indent=2, allow_nan=False))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
