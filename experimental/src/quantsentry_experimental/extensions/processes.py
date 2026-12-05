"""Supervise an explicitly selected trusted worker and its inherited POSIX group.

This is resource cleanup, not a sandbox. A plugin deliberately detaching into a
new session is outside this guarantee. Native Windows execution is refused until
equivalent job-object supervision is implemented and tested.
"""
import os
import signal
import subprocess
import threading
import time


def _group_exists(group):
    try:
        os.killpg(group, 0)
        return True
    except ProcessLookupError:
        return False


def _stop_group(process, grace=.25):
    # The group can still contain children after the original worker exits.
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    deadline = time.monotonic()+grace
    while _group_exists(process.pid) and time.monotonic() < deadline:
        time.sleep(.01)
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait(timeout=1)


def _interrupted(signum, _frame):
    raise KeyboardInterrupt('Method execution interrupted by '+signal.Signals(signum).name)


def supervise_worker(command, *, cwd, env, log, timeout):
    """Always clean inherited descendants: completion, timeout, error or cancel."""
    if os.name != 'posix':
        raise ValueError('Evidence method execution currently requires Linux or macOS process-group supervision')
    process, previous = None, {}
    if threading.current_thread() is threading.main_thread():
        for sig in (signal.SIGINT, signal.SIGTERM):
            previous[sig] = signal.signal(sig, _interrupted)
    try:
        process = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
            stdout=log, stderr=log, start_new_session=True)
        returncode = process.wait(timeout=timeout)
        return subprocess.CompletedProcess(command, returncode)
    finally:
        # A second cancellation must not interrupt the short cleanup window.
        for sig in previous:
            signal.signal(sig, signal.SIG_IGN)
        try:
            if process is not None:
                _stop_group(process)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
