"""Bounded benign process cleanup, not a detector/GPU experiment.

Pass: no live inherited child/grandchild after success, timeout, SIGINT or SIGTERM;
SIGTERM-ignoring descendants must be killed; cancellation stops the CLI operation.
No thresholds, method scores or scientific inputs are involved.
"""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'experimental/src'))
from quantsentry_experimental.extensions import processes, runtime
from quantsentry_experimental.extensions.cli import main


WORKER = '''import json, os, pathlib, signal, subprocess, sys, time
mode, pidfile = sys.argv[1:]
path = pathlib.Path(pidfile)
if mode == 'leaf':
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    path.with_suffix('.ready').touch()
    time.sleep(30)
elif mode == 'branch':
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    child = subprocess.Popen([sys.executable, __file__, 'leaf', pidfile])
    while not path.with_suffix('.ready').exists(): time.sleep(.01)
    path.write_text(json.dumps([os.getpid(), child.pid]))
    time.sleep(30)
else:
    child = subprocess.Popen([sys.executable, __file__, 'branch', pidfile])
    while not path.exists(): time.sleep(.01)
    if mode in ('SIGINT', 'SIGTERM'):
        os.kill(os.getppid(), getattr(signal, mode))
    if mode != 'success': time.sleep(30)
'''


def alive(pid):
    # Terminated zombies may briefly remain until the OS reaps them; they are
    # not executing plugin work and cannot keep compute running.
    value = subprocess.run(['ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True)
    state = value.stdout.strip()
    return bool(state) and not state.startswith('Z')


@pytest.mark.skipif(os.name != 'posix', reason='POSIX cleanup integration; Windows execution is explicitly refused')
@pytest.mark.parametrize('mode', ['success', 'timeout', 'SIGINT', 'SIGTERM'])
def test_all_inherited_descendants_stop(tmp_path, mode):
    script, pidfile = tmp_path/'worker.py', tmp_path/'children.json'
    script.write_text(WORKER)
    previous = {s:signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
    pids = []
    started = time.monotonic()
    try:
        with tempfile.TemporaryFile() as log:
            def run():
                return processes.supervise_worker([sys.executable, str(script), mode, str(pidfile)],
                    cwd=tmp_path, env=dict(os.environ), log=log, timeout=2 if mode=='timeout' else 10)
            if mode == 'timeout':
                with pytest.raises(subprocess.TimeoutExpired): run()
            elif mode in ('SIGINT', 'SIGTERM'):
                with pytest.raises(KeyboardInterrupt, match=mode): run()
            else:
                assert run().returncode == 0
        pids = json.loads(pidfile.read_text())
        deadline = time.monotonic()+2
        while any(alive(pid) for pid in pids) and time.monotonic() < deadline:
            time.sleep(.02)
        assert len(pids) == 2 and not any(alive(pid) for pid in pids)
        assert time.monotonic()-started < 8
        assert all(signal.getsignal(s) == h for s,h in previous.items())
    finally:
        if pidfile.exists(): pids = json.loads(pidfile.read_text())
        for pid in pids:
            try: os.kill(pid, signal.SIGKILL)
            except ProcessLookupError: pass


def test_cli_cancellation_is_preserved_and_stops_operation(tmp_path, monkeypatch):
    def cancel(*args, **kwargs): raise KeyboardInterrupt('test user interruption')
    monkeypatch.setattr(runtime, 'supervise_worker', cancel)
    evidence=ROOT/'experimental/src/quantsentry_experimental/examples/e65__smol65-bd-3200.json'
    output=tmp_path/'cancelled.json'
    assert main(['run','--method','builtin:anchor','--evidence',str(evidence),'--output',str(output)]) == 2
    value=json.loads(output.read_text())['document']
    assert value['verdict']=='insufficient inspection' and 'KeyboardInterrupt' in value['error']


def test_unsupported_supervision_refused_before_start(monkeypatch):
    monkeypatch.setattr(processes.os, 'name', 'nt')
    def forbidden(*args, **kwargs): raise AssertionError('Must not start an unmanaged worker')
    monkeypatch.setattr(processes.subprocess, 'Popen', forbidden)
    with pytest.raises(ValueError, match='Linux or macOS'):
        processes.supervise_worker(['unused'],cwd='.',env={},log=None,timeout=1)
