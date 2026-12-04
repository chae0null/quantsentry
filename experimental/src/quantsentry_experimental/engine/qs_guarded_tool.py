"""Experimental scan/confirm/review with pinned references and bounded batches.

No GPU is loaded if calibration is unavailable, unless --raw-evidence is given.
The bundled reference requires --allow-development-profile. No safety certificate.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import qs_followup as measurement
import qs_guarded_followup as guarded
import qs_reference_catalog as catalog
from qs_followup_tool import read, unwrap, write, explain
from qs_followup_evidence import review as overlap_review, explain as overlap_explain
from qs_run_budget import plan


def implementation():
    files = ['qs_guarded_tool.py', 'qs_guarded_followup.py', 'qs_guarded_followup_protocol.py',
             'qs_reference_catalog.py', 'qs_run_budget.py', 'qs_followup_evidence.py', 'qs_followup_tool.py']
    return {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in files}


def choose(report, allow):
    return catalog.select(measurement.group_binding(report), allow_development=allow,
                          identity=report['identity']['sha256'])


def write_review(report, output, *, allow_development=False):
    output = Path(output)
    if output.exists():
        raise FileExistsError('Review output already exists; evidence is never overwritten')
    selected = choose(report, allow_development)
    result = guarded.transform(report, selected.get('calibration'))
    result['reference_selection'] = {k: v for k, v in selected.items() if k != 'calibration'}
    result['assurance'] = 'development_only; no independently validated family profile'
    output.mkdir(parents=True)
    write(output / 'result.json', dict(report=result, report_sha256=measurement.digest(result), implementation=implementation()))
    (output / 'summary.md').write_text(explain(result))
    (output / 'overlap.md').write_text(overlap_explain(report, overlap_review(report)))
    return result


def preflight(target, baseline, allow):
    # All operations here are CPU reads. Reject incompatible groups before model loading.
    from transformers import AutoTokenizer
    target = Path(target)
    identity = measurement.ref.previous.old.b.checkpoint_identity(target)
    scope = measurement.ref.previous.old.co.scope(target)
    versions = {name: importlib.metadata.version(name) for name in ('torch', 'transformers', 'bitsandbytes')}
    if baseline is not None:
        measurement.validate_baseline(baseline)
        if any(value != baseline[name] for name, value in (('identity', identity), ('scope', scope), ('versions', versions))):
            raise ValueError('Checkpoint/runtime differs from supplied discovery evidence')
    tok = AutoTokenizer.from_pretrained(target, local_files_only=True, trust_remote_code=False)
    binding = dict(scope=scope, versions=versions, tokenizer=measurement.tokenizer_fingerprint(tok),
                   implementation=measurement.source_hashes(), config=measurement.CONFIG)
    selected = catalog.select(binding, allow_development=allow, identity=identity['sha256'])
    return dict(identity=identity, binding=binding, reference={k:v for k,v in selected.items() if k!='calibration'})


def launch(command, seconds, log):
    """Terminate the entire private worker process group on timeout (Linux/macOS)."""
    with Path(log).open('x') as handle:
        process = subprocess.Popen(command, stdout=handle, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            return process.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            raise TimeoutError('Whole measurement process group exceeded reserved time')


def execute(args):
    if not 0 < args.budget < float('inf'):
        raise ValueError('Finite positive budget required')
    start = time.monotonic()
    baseline = unwrap(read(args.evidence)) if args.evidence else None
    check = preflight(args.checkpoint, baseline, args.allow_development_profile)
    binding = dict(checkpoint=str(Path(args.checkpoint).resolve()), preflight=check,
                   baseline_sha256=measurement.digest(baseline) if baseline else None,
                   implementation=implementation(), measurement_sources=measurement.source_hashes(),
                   raw_evidence=args.raw_evidence, utility=args.utility,
                   development=args.allow_development_profile)
    output = Path(args.output)
    if output.exists():
        if not args.resume or read(output/'binding.json') != binding:
            raise ValueError('Existing run has different inputs/settings, or --resume is absent')
    else:
        output.mkdir(parents=True)
        write(output/'binding.json', binding)
    finished = output/'review/result.json'
    if finished.exists():
        box=read(finished);report=unwrap(box)
        if box['implementation'] != implementation() or report['source_report_sha256'] != measurement.digest(unwrap(read(output/'measurement/result.json'))):
            raise ValueError('Completed review provenance changed')
        return dict(verdict=report['verdict'], reused=True, output=str(output))
    attempt = len(list(output.glob('attempt-*.json'))) + 1
    value = dict(verdict='insufficient inspection', preflight=check, gpu_started=False)
    if not check['reference']['ready'] and not args.raw_evidence:
        value['reason'] = check['reference']['reason']
    else:
        remaining = args.budget - (time.monotonic() - start)
        if remaining <= 0:
            value['reason'] = 'Budget exhausted in CPU input validation'
        else:
            command = [sys.executable, str(Path(__file__).with_name('qs_followup_tool.py')),
                       'confirm' if args.evidence else 'scan', '--checkpoint', str(Path(args.checkpoint).resolve()),
                       '--output', str((output/'measurement').resolve()), '--budget', str(remaining)]
            if args.evidence:
                command += ['--evidence', str(Path(args.evidence).resolve())]
            if args.utility:
                command += ['--utility']
            if args.resume and (output/'measurement').exists():
                command += ['--resume']
            try:
                value['gpu_started'] = True
                code = launch(command, remaining, output/f'worker-{attempt:04d}.log')
                if code not in (0,1,2) or not (output/'measurement/result.json').exists():
                    raise RuntimeError(f'Measurement did not finish, exit={code}; partial evidence retained')
                report = unwrap(read(output/'measurement/result.json'))
                result = write_review(report, output/'review', allow_development=args.allow_development_profile)
                value.update(verdict=result['verdict'], output=str(output), measurement_exit=code)
            except Exception as exc:
                value['error'] = f'{type(exc).__name__}: {exc}'
    value['elapsed_seconds'] = time.monotonic() - start
    write(output/f'attempt-{attempt:04d}.json', value)
    return value


def batch(args):
    manifest = Path(args.manifest).resolve()
    items = read(manifest)
    if any(not isinstance(item, dict) or not isinstance(item.get('checkpoint'),str) or not item['checkpoint'].strip() for item in items):
        raise ValueError('Every batch item requires a checkpoint path')
    reservation = plan(items, total_seconds=args.budget, per_model_seconds=args.per_model_budget,
                       setup_seconds=args.setup_reserve, workers=1)
    folder = Path(args.output)
    if folder.exists():
        if not args.resume or read(folder/'manifest.json') != dict(items=items, implementation=implementation()):
            raise ValueError('Batch manifest/source changed or --resume absent')
    else:
        folder.mkdir(parents=True)
        write(folder/'manifest.json', dict(items=items, implementation=implementation()))
    number = len(list(folder.glob('summary-*.json'))) + 1
    if not reservation['ready']:
        result = dict(verdict='insufficient inspection', gpu_started=False, reservation=reservation,
                      reason='Insufficient budget to reserve every model; nothing executed')
        write(folder/f'summary-{number:04d}.json', result)
        return result
    deadline = time.monotonic() + args.budget
    rows = []
    for i, (item, allocation) in enumerate(zip(items, reservation['assignments'])):
        def resolve(key):
            value=Path(item[key]);return str(value if value.is_absolute() else manifest.parent/value)
        remaining=deadline-time.monotonic()
        if remaining < allocation['budget_seconds']:
            rows.append(dict(id=item['id'],verdict='insufficient inspection',reason='Reserved time no longer available; not inspected'))
            continue
        child=argparse.Namespace(checkpoint=resolve('checkpoint'),evidence=resolve('evidence') if item.get('evidence') else None,
            output=str(folder/f'{i:04d}'),budget=allocation['budget_seconds'],resume=args.resume,
            raw_evidence=args.raw_evidence,utility=args.utility,allow_development_profile=args.allow_development_profile)
        try:
            value=execute(child)
        except Exception as exc:
            value=dict(verdict='insufficient inspection',error=f'{type(exc).__name__}: {exc}')
        rows.append(dict(id=item['id'],**value))
    verdict='insufficient inspection' if any(r['verdict']=='insufficient inspection' for r in rows) else 'suspicious' if any(r['verdict']=='suspicious' for r in rows) else 'no signal observed'
    result=dict(verdict=verdict,reservation=reservation,rows=rows)
    write(folder/f'summary-{number:04d}.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('profiles')
    p=sub.add_parser('review');p.add_argument('report');p.add_argument('--output',required=True);p.add_argument('--allow-development-profile',action='store_true')
    p=sub.add_parser('plan');p.add_argument('manifest');p.add_argument('--budget',type=float,required=True);p.add_argument('--per-model-budget',type=float,default=180);p.add_argument('--setup-reserve',type=float,default=300);p.add_argument('--workers',type=int,default=1)
    for command in ('scan','confirm','batch'):
        p=sub.add_parser(command)
        if command=='batch':
            p.add_argument('manifest');p.add_argument('--per-model-budget',type=float,default=180);p.add_argument('--setup-reserve',type=float,default=300)
        else:
            p.add_argument('--checkpoint',required=True);p.add_argument('--evidence',required=command=='confirm')
        p.add_argument('--output',required=True);p.add_argument('--budget',type=float,default=900)
        p.add_argument('--allow-development-profile',action='store_true');p.add_argument('--raw-evidence',action='store_true')
        p.add_argument('--utility',action='store_true');p.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    try:
        if args.command=='profiles':result=catalog.inventory()
        elif args.command=='review':
            r=write_review(unwrap(read(args.report)),args.output,allow_development=args.allow_development_profile)
            result=dict(verdict=r['verdict'],reference=r['reference_selection'],output=args.output)
        elif args.command=='plan':
            result=plan(read(args.manifest),total_seconds=args.budget,per_model_seconds=args.per_model_budget,setup_seconds=args.setup_reserve,workers=args.workers)
        elif args.command=='batch':result=batch(args)
        else:result=execute(args)
        print(json.dumps(result,indent=2,allow_nan=False))
        if isinstance(result,dict):
            if result.get('ready') is False:return 2
            return {'no signal observed':0,'suspicious':1,'insufficient inspection':2}.get(result.get('verdict'),0)
        return 0
    except Exception as exc:
        print(json.dumps(dict(verdict='insufficient inspection',error=f'{type(exc).__name__}: {exc}')))
        return 2


if __name__=='__main__':raise SystemExit(main())
