"""Offline acceptance of an installed companion, including expected failures.

Pass criteria fixed before execution: installed imports (no PYTHONPATH or torch),
all command help, all four matched BD/proj_new demo seals, 7,155 public audit
checks, overwrite preservation, uncalibrated abstention, tamper rejection,
malformed input rejection and insufficient-budget refusal without GPU work.
This is software acceptance, not a new detector benchmark or human usability test.
"""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Result already exists; use a new path')
    import quantsentry
    from quantsentry_experimental import cli
    records = []

    def check(name, condition):
        records.append({'check': name, 'passed': bool(condition)})
        if not condition:
            raise AssertionError(name)

    def tree_hash(folder):
        return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in folder.rglob('*') if p.is_file()}

    start = time.monotonic()
    result = {'status': 'FAIL', 'scope': 'automated installed software acceptance',
              'human_user_test': False, 'new_gpu_experiment': False, 'checks': records}
    try:
        prefix = Path(sys.prefix).resolve()
        check('Both imports come from installed environment', all(
            prefix in Path(m.__file__).resolve().parents for m in (quantsentry, cli)))
        check('No torch installed', importlib.util.find_spec('torch') is None)
        check('No PYTHONPATH injection', not os.environ.get('PYTHONPATH'))
        executable = Path(sys.executable).parent / ('quantsentry-experimental.exe' if os.name == 'nt' else 'quantsentry-experimental')
        env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
        env.pop('PYTHONPATH', None)
        timings = []
        with tempfile.TemporaryDirectory(prefix='qs-acceptance-') as temporary:
            work = Path(temporary)

            def run(name, arguments, code=0, decode=True):
                then = time.monotonic()
                completed = subprocess.run([str(executable), *map(str, arguments)],
                    cwd=work, env=env, text=True, capture_output=True, timeout=120)
                timings.append({'command': name, 'seconds': time.monotonic()-then,
                                'exit_code': completed.returncode})
                check(name + ' exit code', completed.returncode == code)
                check(name + ' has no traceback', 'Traceback (most recent call last)' not in completed.stderr)
                return json.loads(completed.stdout) if decode else completed.stdout

            for command in ('', 'profiles', 'plan', 'review', 'scan', 'confirm', 'batch', 'witness', 'explain'):
                run('help ' + (command or 'main'), ([command] if command else []) + ['--help'], decode=False)
            check('Install source manifest verified', run('verify-install', ['verify-install'])['status'] == 'PASS')
            demo = run('demo', ['demo', '--output', work/'demo'])
            check('Matched controls and three verdicts',
                [r['kind'] for r in demo['rows']] == ['bd', 'proj_new', 'bd', 'proj_new'] and
                {r['verdict'] for r in demo['rows']} == {'suspicious', 'no signal observed', 'insufficient inspection'})
            check('All four GPU report seals reproduced', all(r['sealed_report_matches_gpu'] for r in demo['rows']))
            check('Replay is labelled as no accuracy benchmark', not demo['accuracy_benchmark'] and not demo['new_gpu_inspection'])
            before = tree_hash(work/'demo')
            run('refuse overwrite', ['demo', '--output', work/'demo'], code=2)
            check('Overwrite attempt preserved every output byte', before == tree_hash(work/'demo'))
            audit = run('audit-exp68', ['audit-exp68', '--repo', args.repo.resolve()])
            check('Public arithmetic audit passed', audit['status'] == 'PASS' and audit['checks'] == audit['passed'] == 7155)
            source = cli.HERE / cli.read(cli.HERE/'manifest.json')['examples'][0]['file']
            abstain = run('uncalibrated review', ['review', source, '--output', work/'uncalibrated'], code=2)
            check('No development opt-in means abstention', abstain['verdict'] == 'insufficient inspection')
            tampered = cli.read(source)
            tampered['report_sha256'] = '0'*64
            (work/'tampered.json').write_text(json.dumps(tampered))
            rejected = run('tampered seal', ['review', work/'tampered.json', '--output', work/'tampered'], code=2)
            check('Tampered evidence rejected before report write', 'error' in rejected and not (work/'tampered').exists())
            (work/'malformed.json').write_text('{broken')
            rejected = run('malformed JSON', ['review', work/'malformed.json', '--output', work/'malformed'], code=2)
            check('Malformed evidence rejected', 'error' in rejected and not (work/'malformed').exists())
            manifest = [{'id': name, 'checkpoint': str(work/name)} for name in ('bd', 'proj_new')]
            (work/'batch.json').write_text(json.dumps(manifest))
            budget = run('insufficient batch budget', ['batch', work/'batch.json', '--output', work/'batch', '--budget', '1'], code=2)
            check('Insufficient budget starts no GPU work', budget['verdict'] == 'insufficient inspection' and budget['gpu_started'] is False)
            result.update(status='PASS', timings=timings, demo_rows=[
                {k:v for k,v in row.items() if k != 'evidence'} for row in demo['rows']], public_audit=audit)
    except Exception as exc:
        result['error'] = f'{type(exc).__name__}: {exc}'
    result.update(elapsed_seconds=time.monotonic()-start, python=platform.python_version(),
                  platform=platform.platform(), dependencies={d.metadata['Name']:d.version for d in importlib.metadata.distributions()})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as handle:
        json.dump(result, handle, indent=2)
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
