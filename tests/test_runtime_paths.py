"""Tests for tradingagents.runtime_paths."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

from tradingagents.runtime_paths import (
    get_lock_path,
    get_progress_dir,
    get_runtime_base_dir,
)


def test_runtime_base_dir_env_override(tmp_path):
    custom_dir = tmp_path / "custom_runtime"
    with patch.dict(os.environ, {"TRADINGAGENTS_RUNTIME_DIR": str(custom_dir)}):
        resolved = get_runtime_base_dir()
        assert resolved == custom_dir
        assert resolved.exists()


def test_lock_path_generation(tmp_path):
    with patch.dict(os.environ, {"TRADINGAGENTS_RUNTIME_DIR": str(tmp_path)}):
        lock_file = get_lock_path("test_worker")
        assert lock_file.name == ".test_worker.lock"
        assert lock_file.parent == tmp_path


def test_progress_dir_generation(tmp_path):
    with patch.dict(os.environ, {"TRADINGAGENTS_RUNTIME_DIR": str(tmp_path)}):
        progress_dir = get_progress_dir("em_sync")
        assert progress_dir.name == "em_sync"
        assert progress_dir.exists()
