"""Collect EXP72 non-weight evidence after the user-requested GPU cutoff."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import subprocess
import zipfile
import psutil

root = Path('/tmp/quantsentry-exp72-results')
launcher = Path('/content/exp72')
assert datetime.now(timezone.utc) >= datetime(2026, 12, 6, 11, 18, 37, tzinfo=timezone.utc)
processes = {}
for pid in (452, 1808):
    try:
        process = psutil.Process(pid)
        processes[str(pid)] = dict(status=process.status(), created=process.create_time())
    except psutil.NoSuchProcess:
        processes[str(pid)] = None
smi = subprocess.run(['nvidia-smi', '--query-compute-apps=pid,process_name,used_gpu_memory',
    '--format=csv,noheader'], text=True, capture_output=True, timeout=15)
marker_path = launcher / 'user-time-budget-stop.json'
capture = dict(captured_at_utc=datetime.now(timezone.utc).isoformat(), partial=True,
    processes=processes, gpu_process_query=dict(returncode=smi.returncode, stdout=smi.stdout, stderr=smi.stderr),
    time_budget_marker=json.loads(marker_path.read_text()) if marker_path.exists() else None,
    weights_exported=False, completed_factory=len(list((root/'factory').glob('*.json'))))
archive = Path('/content/exp72-final-user-budget.zip')
paths = list(root.glob('*.json'))
for directory in ('factory', 'literal-validity', 'case-specs', 'execution', 'logs', 'measurements', 'decisions'):
    paths += list((root/directory).rglob('*'))
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as z:
    for path in sorted(paths):
        if path.is_file() and path.suffix in ('.json', '.jsonl', '.log', '.txt'):
            z.write(path, 'run/' + str(path.relative_to(root)))
    for path in sorted(launcher.iterdir()):
        if path.is_file() and path.suffix in ('.json', '.jsonl', '.log', '.txt'):
            z.write(path, 'launcher/' + path.name)
    for name in ('exp72-colab-console.log', 'exp72-user-time-guard.py', 'exp72-user-time-guard.log',
                 'exp72-snapshot-monitor.py', 'exp72-snapshot-monitor.log'):
        path = Path('/content') / name
        if path.exists():
            z.write(path, 'supervisor/' + name)
    z.writestr('capture.json', json.dumps(capture, indent=2))
print(json.dumps(capture, indent=2))
print('FINAL_ARCHIVE', archive.name, archive.stat().st_size, hashlib.sha256(archive.read_bytes()).hexdigest())
