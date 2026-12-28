import os
import signal

import psutil


def daemon_pids():
    """pids of running `calculi run` processes, skipping ourselves"""
    pids = []
    me = os.getpid()
    for proc in psutil.process_iter(["pid", "cmdline"]):
        try:
            cmd = proc.info["cmdline"] or []
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        if proc.info["pid"] == me:
            continue
        if "calculi" in cmd and "run" in cmd:
            pids.append(proc.info["pid"])
    return pids


def signal_daemons(sig=signal.SIGHUP):
    """send sig to every running `calculi run`"""
    hits = 0
    for pid in daemon_pids():
        try:
            os.kill(pid, sig)
            hits += 1
        except (ProcessLookupError, PermissionError):
            pass
    return hits
