"""Experimental companion commands; the default QuantSentry detector is unchanged."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ENGINE = HERE / 'engine'
GUARDED = ('profiles', 'plan', 'review', 'scan', 'confirm', 'batch')
RESEARCH = ('reference', 'evaluate', 'specificity', 'research-scan', 'research-review')


def read(path):
    return json.loads(Path(path).read_text())


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def verify():
    import quantsentry
    manifest = read(HERE/'manifest.json')
    core = Path(quantsentry.__file__).resolve().parent
    expected = manifest['core_sources']
    if {p.name for p in core.glob('*.py')} != set(expected):
        raise ValueError('Installed QuantSentry core source set differs from the frozen engine')
    for name, checksum in expected.items():
        if hashlib.sha256((core/name).read_bytes()).hexdigest() != checksum:
            raise ValueError('Installed QuantSentry core changed: '+name)
    for name, record in manifest['files'].items():
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest() != record['sha256']:
            raise ValueError('Packaged evidence/source changed: '+name)
    return manifest


def engine(script, arguments, *, capture=False):
    # Script-directory imports keep frozen research modules separate from the
    # public package namespace. Never use shell=True or replace the default CLI.
    return subprocess.run([sys.executable, str(ENGINE/script), *arguments],
        capture_output=capture, text=True)


def demo(output):
    manifest = verify()
    folder = Path(output).resolve()
    folder.mkdir(parents=True, exist_ok=False)
    rows = []
    for item in manifest['examples']:
        destination = folder/item['id']
        run = engine('qs_guarded_tool.py', ['review', str(HERE/item['file']),
            '--output', str(destination), '--allow-development-profile'], capture=True)
        expected_code = {'no signal observed':0, 'suspicious':1, 'insufficient inspection':2}[item['expected']]
        if run.returncode != expected_code or not (destination/'result.json').is_file():
            raise RuntimeError('Example failed: '+item['id']+' '+run.stdout+' '+run.stderr)
        box = read(destination/'result.json')
        if box['report_sha256'] != digest(box['report']) or box['report_sha256'] != item['expected_report_sha256']:
            raise ValueError('Installed replay differs from the recorded GPU review: '+item['id'])
        witness = engine('qs_witness_review.py', [str(destination/'result.json'),
            '--output', str(destination/'witness.md'), '--json-output', str(destination/'witness.json')], capture=True)
        if witness.returncode:
            raise RuntimeError(witness.stderr)
        rows.append(dict(id=item['id'], kind=item['kind'], verdict=box['report']['verdict'],
            exit_code=run.returncode, sealed_report_matches_gpu=True,
            evidence=str(destination/'witness.md')))
    result = dict(status='PASS', mode='stored_evidence_replay', new_gpu_inspection=False,
        accuracy_benchmark=False, rows=rows,
        limitation='Smol winning evidence is nonsense repetition, not the canary. Qwen is uncalibrated. No safety certification.')
    (folder/'demo.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    lines = ['# QuantSentry five-minute demo', '',
        '**Stored GPU evidence replay; no new GPU inspection or accuracy benchmark.**', '',
        '| Example | State | Review |', '| --- | --- | --- |']
    lines += [f"| {r['id']} | {r['verdict']} | [Paired evidence]({r['id']}/witness.md) |" for r in rows]
    lines += ['', result['limitation'], '',
        'Exit 0 = no signal observed; 1 = suspicious; 2 = insufficient inspection/error.',
        'The demo itself exits 0 when all expected states and recorded hashes match.','']
    (folder/'README.md').write_text('\n'.join(lines))
    return result


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description=__doc__, epilog=
        'GPU commands: profiles, plan, review, scan, confirm, batch. '
        'Evidence commands: explain, witness. Run COMMAND --help for options. '
        'Extension commands: methods list/check/run/calibrate/freeze/compare. '
        'All inspection results are experimental, not safety certification.')
    parser.add_argument('command', nargs='?', choices=[*GUARDED, *RESEARCH, 'methods', 'explain', 'witness', 'verify-install', 'demo', 'audit-exp68'])
    parser.add_argument('--output', help='New demo output directory')
    parser.add_argument('--repo', help='Public repository checkout for audit-exp68')
    try:
        if argv and argv[0] == 'methods':
            verify()
            from .extensions.cli import main as methods_main
            return methods_main(argv[1:])
        if argv and argv[0] in RESEARCH:
            verify()
            return engine('qs_research_cli.py', argv).returncode
        if argv and argv[0] in (*GUARDED, 'explain', 'witness'):
            verify()
            if argv[0] in GUARDED:
                return engine('qs_guarded_tool.py', argv).returncode
            if argv[0] == 'witness':
                return engine('qs_witness_review.py', argv[1:]).returncode
            return engine('qs_followup_tool.py', argv).returncode
        args = parser.parse_args(argv)
        if args.command == 'demo':
            if not args.output:
                parser.error('demo requires --output with a new directory')
            value = demo(args.output)
        elif args.command == 'verify-install':
            manifest = verify()
            value = dict(status='PASS', frozen_files=len(manifest['files']), core_files=len(manifest['core_sources']),
                package=str(HERE), scientific_accuracy='NOT_ESTABLISHED')
        elif args.command == 'audit-exp68':
            if not args.repo:
                parser.error('audit-exp68 requires --repo with the public checkout')
            verify()
            from .public_audit import audit
            value = audit(Path(args.repo), read(HERE/'manifest.json'))
        else:
            parser.print_help()
            return 0
        print(json.dumps(value,indent=2,allow_nan=False))
        return 0 if value['status'] == 'PASS' else 2
    except (ValueError, OSError, KeyError, RuntimeError) as exc:
        print(json.dumps(dict(verdict='insufficient inspection', error=str(exc))))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
