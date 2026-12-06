"""User-requested 3h wall-clock cap, registered before scientific measurements.

User request received 2026-12-06 08:33:37 UTC. Stop GPU work at 11:18:37 UTC,
leaving15minutes for evidence retrieval and audit. No scientific source, case,
threshold, loss or sample-selection changes. Truncation is INCOMPLETE_TIME_LIMIT.
Only supervises the exact existing EXP72 launcher PID+creation time.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import time
import zipfile
import psutil

deadline = datetime(2026, 12, 6, 11, 18, 37, tzinfo=timezone.utc).timestamp()
parent = psutil.Process(452)
assert parent.cmdline()[-1] == '/content/run_exp72_colab.py'
created = parent.create_time()
out = Path('/content/exp72')
registration = dict(user_request_utc='2026-12-06T08:33:37Z',
    gpu_stop_utc='2026-12-06T11:18:37Z', report_deadline_utc='2026-12-06T11:33:37Z',
    launcher_pid=parent.pid, launcher_created=created, scientific_sources_unchanged=True)
(out/'user-time-budget-registration.json').write_text(json.dumps(registration, indent=2)+'\n')
print('USER_TIME_GUARD_ACTIVE', json.dumps(registration), flush=True)
while parent.is_running() and parent.status() != psutil.STATUS_ZOMBIE:
    if parent.create_time() != created:
        raise RuntimeError('PID reused; refusing to signal unrelated process')
    if time.time() >= deadline:
        marker = dict(registration, status='INCOMPLETE_TIME_LIMIT',
            stopped_at_utc=datetime.now(timezone.utc).isoformat())
        (out/'user-time-budget-stop.json').write_text(json.dumps(marker, indent=2)+'\n')
        children = parent.children(recursive=True)
        for child in reversed(children):
            try:
                child.kill()
            except psutil.NoSuchProcess:
                pass
        psutil.wait_procs(children, timeout=10)
        try:
            parent.wait(timeout=60)
        except psutil.TimeoutExpired:
            parent.terminate()
        root = Path('/tmp/quantsentry-exp72-results')
        with zipfile.ZipFile(out/'user-budget-evidence.zip', 'x', compression=zipfile.ZIP_DEFLATED) as z:
            for path in sorted(root.rglob('*')):
                if path.is_file() and path.suffix in ('.json','.log','.txt','.md') and not any(
                    part in path.relative_to(root).parts for part in ('scratch','fixtures')):
                    z.write(path, str(Path('run')/path.relative_to(root)))
        print('USER_TIME_LIMIT_ENFORCED', flush=True)
        break
    time.sleep(5)
else:
    print('EXPERIMENT_FINISHED_WITHIN_USER_BUDGET', flush=True)
