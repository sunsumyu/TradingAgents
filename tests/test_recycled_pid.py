"""Regression test: supervisor must not adopt a recycled PID.

The PID recorded in a lock file can be reused by an unrelated process after
the real holder dies. The InstanceLock byte-range lock (not the PID) is the
authoritative liveness signal, so:

  1. live holder          -> lock_is_held True, recorded PID = real interpreter
  2. recycled PID in file -> lock_is_held False (supervisor must launch fresh)

Note: the venv ``python.exe`` is a uv trampoline that spawns the real
interpreter, so ``Popen.pid`` is the trampoline, not the holder — the test
takes the holder PID from the lock file itself and kills the whole tree.
Windows-only: case 1 asserts the trampoline PID split, case 2 uses ``taskkill``.
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import contextlib  # noqa: E402  — sys.path bootstrapping first

from tradingagents.dataflows.a_stock.worker_runtime import lock_is_held  # noqa: E402

pytestmark = pytest.mark.skipif(
    sys.platform != "win32",
    reason="Windows uv-trampoline PID 行为 + taskkill；字节范围锁语义由 lock_is_held 单测覆盖",
)


def test_supervisor_ignores_recycled_pid():
    tmp = Path(tempfile.mkdtemp())
    holder = tmp / "holder.py"
    holder.write_text(
        "import sys, time\n"
        f"sys.path.insert(0, r'{ROOT}')\n"
        "from tradingagents.dataflows.a_stock.worker_runtime import InstanceLock\n"
        "with InstanceLock('t_rec', lock_dir=sys.argv[1]):\n"
        "    print('ready', flush=True)\n"
        "    time.sleep(60)\n",
        encoding="utf-8")
    lock_path = tmp / ".t_rec.lock"

    # 1. live holder
    p = subprocess.Popen([sys.executable, str(holder), str(tmp)],
                         stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "ready"
    real_pid = int(lock_path.read_text().strip())
    assert real_pid != p.pid, "expected trampoline pid != interpreter pid"
    assert lock_is_held(lock_path), "live holder but lock reported free"
    print(f"case1 live holder: PASS (trampoline {p.pid}, interpreter {real_pid}, lock held)")

    # 2. recycled PID: kill the whole tree, then write a *live* stranger's PID
    #    (this test's own parent) into the file -> must report free.
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)],
                   capture_output=True)
    time.sleep(1.0)
    lock_path.write_text(str(os.getppid()))
    assert not lock_is_held(lock_path), \
        "holder tree dead but lock still held (or stranger's live PID fooled the probe)"
    print("case2 recycled PID (live stranger in file, holder dead): PASS (lock freed)")

    for f in (lock_path, holder):
        with contextlib.suppress(OSError):
            f.unlink()
    print("ALL PASS")


if __name__ == "__main__":
    test_supervisor_ignores_recycled_pid()
