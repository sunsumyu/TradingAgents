#!/usr/bin/env python3
"""Supervisor for the A-share data pipeline.

Keeps the long-running workers alive across crashes, and is itself started at
logon by a Scheduled Task, so the pipeline survives reboots and logoffs.

Workers
-------
  baostock_importer   minute-bar backfill (15/5min)   log: baostock_import.log
  snapshot_recorder   realtime snapshot recorder      log: snapshot_recorder.log

Why this replaces watchdog.py
-----------------------------
The old watchdog monitored only the importer and was launched from the same
interactive login session as its child.  When the machine shut down / the user
logged off, Windows killed the whole session — importer *and* watchdog
together — so the watchdog could never restart anything.  This supervisor is
launched by Task Scheduler at logon and manages every worker, so a single
process tree owns the whole pipeline.

Behaviour
---------
  * On start, adopt a worker already running (its InstanceLock PID is alive) or
    launch it.
  * Poll every POLL_INTERVAL seconds; restart any worker whose process exited.
  * Per-worker cooldown between restarts and an hourly restart cap to avoid
    hot restart loops when a dependency (BaoStock / TDengine) is down.
  * Everything is logged to supervisor.log.

Run:  pythonw -m tradingagents.dataflows.a_stock.supervisor
"""

from __future__ import annotations

import ctypes
import logging
import os
import subprocess
import sys
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from tradingagents.dataflows.a_stock.worker_runtime import (
    AlreadyRunning,
    InstanceLock,
    get_worker_lock_path,
    lock_is_held as instance_lock_held,
)

PKG_DIR = Path(__file__).resolve().parent
REPO_ROOT = PKG_DIR.parent.parent.parent

# pythonw.exe launches without a console window; fall back to python.exe.
_PY = Path(sys.executable)
PYTHONW = _PY.with_name("pythonw.exe") if _PY.name.lower() == "python.exe" else _PY
if not PYTHONW.exists():
    PYTHONW = _PY

LOG_FILE = REPO_ROOT / "supervisor.log"


def _fatal_hook(exc_type, exc, tb) -> None:
    """Write any uncaught exception to supervisor.log.

    The Scheduled Task launches this module with its stderr going nowhere, so a
    crash in the guardian itself used to vanish without a trace — the pipeline
    then limped on the task's next 5-minute fire and the cause was never seen.
    """
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%S") +
                     " [supervisor] CRASH (uncaught exception):\n" +
                     "".join(traceback.format_exception(exc_type, exc, tb)) + "\n")
    except OSError:
        pass


sys.excepthook = _fatal_hook

POLL_INTERVAL = 60          # seconds between liveness checks
RESTART_COOLDOWN = 120      # min seconds between restarts of the same worker
MAX_RESTARTS_PER_HOUR = 12  # per worker — anti-hot-loop guard, NOT a give-up switch
# A backoff wait (in seconds) longer than this is a *deferred* retry rather than
# a hot restart loop, so it is exempt from MAX_RESTARTS_PER_HOUR.  Must sit below
# the importer's own shortest deliberate backoff (INITIAL_LOGIN_BACKOFF = 300s,
# circuit breaker = 600s) so a real outage is never mistaken for a crash loop.
# Without this an upstream outage (e.g. BaoStock blocking our IP for hours)
# burns all 12 restarts in ~15 min and the worker then sits dead for the rest of
# the hour — the supervisor stops retrying exactly when a long outage needs it.
BACKOFF_EXEMPT_SECONDS = 240
# When a worker keeps failing on schedule (an upstream block, not a crash loop),
# retry it on this cadence indefinitely instead of giving up.
BLOCKED_RETRY_SECONDS = 900

CREATE_NO_WINDOW = 0x08000000

# TDengine's taosd service intermittently fails at boot (SCM error 1067, a
# startup race) and the snapshot recorder needs port 6030 up.  The service can
# only be (re)started by an administrator, so if it is down we launch taosd.exe
# directly as the current user instead.
TAOSD_EXE = Path(r"C:\TDengine\taosd.exe")
TAOSD_CFG = r"C:\TDengine\cfg"
TAOSD_PORT = 6030
TAOSD_RESTART_COOLDOWN = 300


@dataclass
class Worker:
    name: str
    module: str
    args: list[str]
    log_file: Path
    # Max seconds the worker's log may stay silent while the process is alive
    # before we treat it as hung. None disables the check (e.g. the snapshot
    # recorder is legitimately quiet outside trading hours).
    stale_after: int | None = None

    @property
    def lock_path(self) -> Path:
        return get_worker_lock_path(self.name)
    # Bookkeeping
    proc: subprocess.Popen | None = None
    adopted_pid: int | None = None
    restarts: list[float] = field(default_factory=list)
    # Parent-side handle for the worker's redirected stderr (closed on relaunch)
    _err_fh: object | None = None
    # A *fast* exit (worker died well before it could have exhausted its own
    # internal backoff, e.g. an upstream login refused) is a hot-loop signal;
    # a slow exit is the worker's own circuit breaker deferring — see can_restart.
    last_launch: float = 0.0
    # Last time we were forced to defer because the hourly cap was reached.
    last_blocked: float = 0.0


def pid_alive(pid: int) -> bool:
    """True if a process with this PID is currently running (Windows)."""
    if not pid or pid <= 0:
        return False
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    k32 = ctypes.windll.kernel32
    handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return False
    try:
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(handle, ctypes.byref(code))
        return bool(ok) and code.value == STILL_ACTIVE
    finally:
        k32.CloseHandle(handle)


def read_lock_pid(name: str) -> int | None:
    """PID recorded in the worker's InstanceLock file, if any.

    Bounded, unbuffered read: the lock byte sits at offset 1024, so reading the
    whole file raises PermissionError while the holder is alive.
    """
    lock = get_worker_lock_path(name)
    try:
        with open(lock, "rb", buffering=0) as f:
            txt = f.read(1024).decode("utf-8", "replace").strip()
        return int(txt) if txt else None
    except (OSError, ValueError):
        return None


def log_age(log_file: Path) -> float:
    try:
        return time.time() - log_file.stat().st_mtime
    except OSError:
        return float("inf")


def port_listening(port: int, host: str = "127.0.0.1") -> bool:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1.0)
        return s.connect_ex((host, port)) == 0


_last_taosd_launch = 0.0


def ensure_taosd() -> None:
    """Make sure taosd is listening on 6030, launching taosd.exe if not.

    The Windows service is preferred (it is what normally runs); we only fall
    back to a direct launch because a non-admin process cannot start the
    service.  Guarded by a cooldown so a hard-down TDengine is not hammered.
    """
    global _last_taosd_launch
    if port_listening(TAOSD_PORT):
        return
    now = time.time()
    if now - _last_taosd_launch < TAOSD_RESTART_COOLDOWN:
        return
    if not TAOSD_EXE.exists():
        log.error("taosd down and %s not found", TAOSD_EXE)
        return
    log.warning("taosd not listening on %d — launching %s", TAOSD_PORT, TAOSD_EXE)
    try:
        subprocess.Popen(
            [str(TAOSD_EXE), "-c", TAOSD_CFG],
            cwd=str(TAOSD_EXE.parent),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
            close_fds=True,
        )
    except Exception as exc:  # noqa: BLE001
        log.error("failed to launch taosd: %r", exc)
    _last_taosd_launch = now


def setup_logging() -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    try:
        handlers.append(logging.FileHandler(LOG_FILE, encoding="utf-8"))
    except OSError:
        pass
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [supervisor] %(levelname)s: %(message)s",
        handlers=handlers,
    )


log = logging.getLogger("supervisor")


def build_workers() -> list[Worker]:
    return [
        Worker(
            name="baostock_importer",
            module="tradingagents.dataflows.a_stock.baostock_importer",
            # Order is the plan the user approved: finish the 15min then 5min
            # deep backfills first; the 60min tail is the repair backfill for
            # the ~1,554 stocks whose "completed" state was hollow (only a
            # shallow collector window in PG).  The importer writes its
            # completion marker as the joined interval list, so this run chain
            # and the marker stay in sync automatically.
            args=["--intervals", "15,5,60"],
            log_file=REPO_ROOT / "baostock_import.log",
            stale_after=1800,  # importer writes every few seconds when healthy
        ),
        Worker(
            name="snapshot_recorder",
            module="tradingagents.dataflows.a_stock.snapshot_recorder",
            args=[],
            log_file=REPO_ROOT / "snapshot_recorder.log",
            stale_after=None,  # silent outside trading hours is normal
        ),
    ]


def launch(worker: Worker) -> None:
    cmd = [str(PYTHONW), "-u", "-m", worker.module, *worker.args]
    log.info("Starting %s: %s", worker.name, " ".join(cmd))
    try:
        # Route the worker's stderr into its own log file: an uncaught traceback
        # is otherwise written to /dev/null and every crash becomes undiagnosable
        # (this exact gap hid the snapshot recorder's crash loop for hours).
        # worker_runtime.log_handlers() detects "stderr is the log file" and
        # drops its StreamHandler, so nothing is double-logged.
        if worker._err_fh is not None:
            try:
                worker._err_fh.close()
            except OSError:
                pass
        worker._err_fh = open(worker.log_file, "ab")
        worker.proc = subprocess.Popen(
            cmd,
            cwd=str(REPO_ROOT),
            stdout=worker._err_fh,
            stderr=worker._err_fh,
            stdin=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
            close_fds=True,
        )
        worker.adopted_pid = None
        worker.last_launch = time.time()
    except Exception as exc:  # noqa: BLE001 - report and retry next poll
        log.error("Failed to start %s: %r", worker.name, exc)
        worker.proc = None


def is_running(worker: Worker) -> bool:
    if worker.proc is not None and worker.proc.poll() is None:
        return True
    # A recorded PID that "looks alive" may be a recycled one (Windows reuses
    # PIDs aggressively — a ZCode helper once inherited a dead recorder's PID).
    # The InstanceLock byte is what the real holder owns, so require both.
    if worker.adopted_pid and pid_alive(worker.adopted_pid) \
            and instance_lock_held(worker.lock_path):
        return True
    return False


def adopt_or_launch(worker: Worker) -> None:
    """Adopt an already-running instance, else launch a fresh one."""
    if importer_finished(worker):
        log.info("%s: backfill already complete for %s — not launching",
                 worker.name, _worker_intervals(worker))
        return
    pid = read_lock_pid(worker.name)
    if pid and pid_alive(pid):
        if instance_lock_held(worker.lock_path):
            worker.adopted_pid = pid
            worker.proc = None
            log.info("%s already running (pid %d) — adopting", worker.name, pid)
            return
        log.warning(
            "%s: recorded pid %d is alive but holds no instance lock — "
            "recycled PID, launching fresh", worker.name, pid)
    launch(worker)


def _worker_intervals(worker: Worker) -> str:
    try:
        return worker.args[worker.args.index("--intervals") + 1]
    except (ValueError, IndexError):
        return ""


def importer_finished(worker: Worker) -> bool:
    """True if this worker's finite backfill has already run to completion.

    The importer writes ``.import_complete`` (containing its interval list) when
    it finishes; without this check the supervisor would relaunch a completed
    backfill forever.
    """
    if worker.name != "baostock_importer":
        return False
    want = _worker_intervals(worker)
    if not want:
        return False
    try:
        return (PKG_DIR / ".baostock_progress" / ".import_complete").read_text().strip() == want
    except OSError:
        return False


def can_restart(worker: Worker) -> bool:
    """Decide whether to relaunch a dead worker now.

    The hourly cap exists to stop a *crash loop* (a worker that dies seconds
    after launch, over and over).  It must not stop a *long upstream outage*:
    the importer's own circuit breaker defers up to 10 minutes and then exits
    cleanly, so one restart every ~10 min is the correct, intended cadence and
    would otherwise trip a 12/h cap after ~2 hours and leave the worker dead.
    """
    now = time.time()
    worker.restarts = [t for t in worker.restarts if now - t < 3600]
    deferred = worker.last_launch and (now - worker.last_launch) >= BACKOFF_EXEMPT_SECONDS

    if len(worker.restarts) >= MAX_RESTARTS_PER_HOUR:
        if not deferred:
            # Genuine hot loop: back off but keep watching; the window ages out.
            log.error("%s: restart cap reached (%d/h) — backing off",
                      worker.name, MAX_RESTARTS_PER_HOUR)
            worker.last_blocked = now
            return False
        # Deferred retry after a long outage — allow it, but rate-limit it so we
        # probe an upstream recovery roughly every BLOCKED_RETRY_SECONDS.
        if worker.last_blocked and (now - worker.last_blocked) < BLOCKED_RETRY_SECONDS:
            return False
        log.warning("%s: hourly cap reached but last exit was a deferred backoff "
                    "(%.0fs) — retrying (outage mode)",
                    worker.name, now - worker.last_launch)
        worker.restarts = worker.restarts[-1:]  # count only this deferred retry
        return True

    if worker.restarts and now - worker.restarts[-1] < RESTART_COOLDOWN:
        return False
    return True


def main() -> None:
    setup_logging()

    # Single instance — otherwise two supervisors fight over the same workers.
    # Use InstanceLock so the lock byte matches the workers' convention (offset
    # 1024); an inline msvcrt.locking at the open position (EOF/0) locks a
    # *different* byte and lets a second supervisor start alongside this one.
    try:
        InstanceLock("supervisor", lock_dir=PKG_DIR).acquire()
    except AlreadyRunning:
        # Another supervisor owns the lock.  Exit 0 so the Scheduled Task (which
        # re-fires every 5 min as a safety net) records success and does not
        # enter a failure-restart loop.
        log.info("another supervisor already holds .supervisor.lock — exiting")
        sys.exit(0)

    workers = build_workers()
    log.info("Supervisor started (pid %d), managing %d workers",
             os.getpid(), len(workers))

    ensure_taosd()
    for w in workers:
        adopt_or_launch(w)

    while True:
        time.sleep(POLL_INTERVAL)
        ensure_taosd()
        for w in workers:
            if is_running(w):
                # Liveness only. (Log-freshness checks proved unreliable: the
                # importer can be legitimately quiet during a reconnect, and the
                # snapshot recorder is silent outside trading hours.)
                continue
            if w.proc is not None and w.proc.poll() is not None:
                log.warning("%s exited with code %s", w.name, w.proc.returncode)
            elif w.adopted_pid and pid_alive(w.adopted_pid):
                log.warning("%s: adopted pid %d alive but no longer holds its "
                            "instance lock (recycled PID) — relaunching",
                            w.name, w.adopted_pid)
            elif w.adopted_pid:
                log.warning("%s (adopted pid %d) is gone", w.name, w.adopted_pid)
            if importer_finished(w):
                log.info("%s: backfill complete — not restarting", w.name)
                continue
            if not can_restart(w):
                continue
            launch(w)
            w.restarts.append(time.time())
            log.info("%s restarted (restart #%d this hour)",
                     w.name, len(w.restarts))


if __name__ == "__main__":
    main()
