"""Runtime storage paths for TradingAgents.

Isolates locks, temporary cache, PID files, and progress markers away from
the source repository so the codebase and git status remain clean.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


def get_runtime_base_dir() -> Path:
    """Resolve the root runtime directory for TradingAgents.

    Priority:
    1. TRADINGAGENTS_RUNTIME_DIR environment variable
    2. TRADINGAGENTS_LOCK_DIR environment variable (legacy fallback)
    3. TRADINGAGENTS_HOME / run
    4. OS-standard app data path:
       - Windows: %LOCALAPPDATA%/TradingAgents/run
       - Linux/macOS: ~/.local/share/tradingagents/run
    """
    env_dir = os.environ.get("TRADINGAGENTS_RUNTIME_DIR") or os.environ.get("TRADINGAGENTS_LOCK_DIR")
    if env_dir:
        p = Path(env_dir)
    elif os.environ.get("TRADINGAGENTS_HOME"):
        p = Path(os.environ["TRADINGAGENTS_HOME"]) / "run"
    elif os.name == "nt":
        app_data = os.environ.get("LOCALAPPDATA")
        if app_data:
            p = Path(app_data) / "TradingAgents" / "run"
        else:
            p = Path(tempfile.gettempdir()) / "TradingAgents" / "run"
    else:
        p = Path.home() / ".local" / "share" / "tradingagents" / "run"

    try:
        p.mkdir(parents=True, exist_ok=True)
    except OSError:
        # Fallback to system temp directory if permissions fail
        p = Path(tempfile.gettempdir()) / "tradingagents_run"
        p.mkdir(parents=True, exist_ok=True)

    return p


def get_lock_path(name: str) -> Path:
    """Return the absolute path for an advisory lock file."""
    base = get_runtime_base_dir()
    return base / f".{name}.lock"


def get_progress_dir(name: str) -> Path:
    """Return the absolute path for a persistent progress directory."""
    base = get_runtime_base_dir() / "progress" / name
    base.mkdir(parents=True, exist_ok=True)
    return base
