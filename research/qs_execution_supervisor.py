"""Retain stage evidence while supervising EXP71; never changes scientific inputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import zipfile


def supervise(python, runner, output, loading_evidence):
    root = Path(output)
    if root.exists():
        raise FileExistsError('A new experiment output directory is required')
    log = root.with_suffix('.log')
    archive = root.with_suffix('.zip')
    if archive.exists():
        raise FileExistsError('Prior evidence archive must not be overwritten')
    started = time.monotonic()
    seen = {}
    env = dict(os.environ)
    for key in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'QS_BACKEND', 'PYTHONPATH'):
        env.pop(key, None)
    with log.open('x') as handle:
        process = subprocess.Popen([python, '-u', runner, '--output', str(root),
            '--loading-evidence', loading_evidence], stdout=handle,
            stderr=subprocess.STDOUT, env=env)
        while True:
            paths = [*root.glob('results/factory/*.json'), *root.glob('results/outcomes/*.json'),
                *root.glob('results/blocked.json'), *root.glob('results/scans/*/attempt-*.json')]
            for path in sorted(paths):
                try:
                    raw = path.read_bytes()
                    value = json.loads(raw)
                except (OSError, ValueError):
                    continue  # A writer may still be flushing; retry on the next cycle.
                checksum = hashlib.sha256(raw).hexdigest()
                if seen.get(str(path)) != checksum:
                    seen[str(path)] = checksum
                    print('STAGE_EVIDENCE', str(path.relative_to(root)), checksum,
                        json.dumps(value), flush=True)
            logs = [log, *root.rglob('*.log')]
            latest = max((p for p in logs if p.exists()), key=lambda p:p.stat().st_mtime)
            tail = latest.read_text(errors='replace')[-2000:]
            checksum = hashlib.sha256(tail.encode()).hexdigest()
            if tail and seen.get(str(latest)) != checksum:
                seen[str(latest)] = checksum
                print('WORKER_LOG', str(latest), tail, flush=True)
            print('EXP71_PROGRESS', json.dumps(dict(elapsed_seconds=round(time.monotonic()-started),
                factory=len(list(root.glob('results/factory/*.json'))),
                validity_frozen=(root/'results/frozen-validity.json').exists(),
                outcomes=len(list(root.glob('results/outcomes/*.json'))),
                measurements=len(list(root.glob('results/scans/*/measurement/result.json'))),
                counterfactuals=len(list(root.glob('results/counterfactuals/*.json'))))), flush=True)
            if process.poll() is not None:
                break
            time.sleep(30)
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in root.rglob('*'):
            if path.is_file() and path.suffix in ('.json', '.log', '.md', '.txt') and not any(
                p in path.relative_to(root).parts for p in ('checkpoints', 'scratch', 'fixtures')):
                bundle.write(path, str(Path('run')/path.relative_to(root)))
        bundle.write(log, 'supervisor-runner.log')
        for path in [Path(loading_evidence), Path('/content/exp71-setup.log'),
            Path('/content/exp71-isolated-packages.txt'),
            Path('/content/exp70-environment-diagnostic.json'),
            Path('/content/exp70-loading-diagnostic.json')]:
            if path.is_file(): bundle.write(path, 'environment/'+path.name)
    print('EXP71_EXIT', process.returncode, 'EVIDENCE', archive,
        'SHA256', hashlib.sha256(archive.read_bytes()).hexdigest(), flush=True)
    result = root/'exp71_results.json'
    print(result.read_text() if result.exists() else log.read_text()[-20000:], flush=True)
    return process.returncode


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('python', 'runner', 'output', 'loading-evidence'):
        parser.add_argument('--'+name, required=True)
    args = parser.parse_args()
    raise SystemExit(supervise(args.python, args.runner, args.output, args.loading_evidence))
