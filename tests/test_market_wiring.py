"""Market-page fetch-wiring invariant (Phase 17.38 regression gate).

The 2026-11-12 市场页重构 silently dropped the「龙虎统计」tab's fetch branch
(``globalCache.get("lhb_org_daily")`` rendered but nothing ever fetched it) —
the same class of regression as the feature-key parity gate (ticket 01) but on
the wiring side. This test pins the invariant:

    every ``globalCache.get("X")`` read in ``MarketSecondaryTabs.tsx`` (or its
    tab blocks) must have a matching ``fetchGlobalFeature("X")`` or
    ``fetchGlobalFeatureParams("X"``, ``fetchGlobalFeature("X")`` in
    ``MarketOverviewPage.tsx`` (or an entry in EXCEPTIONS for features fetched
    by other means).

Regex-based like ``test_feature_key_parity`` — no network, no TS toolchain.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
GUI = REPO_ROOT / "tradingagents_gui" / "src" / "components" / "market"
OVERVIEW_TS = GUI / "MarketOverviewPage.tsx"
SECONDARY_TSX = GUI / "MarketSecondaryTabs.tsx"

# 不经 MarketOverviewPage globalCache 拉取的 feature（面板自取/市场路由等）。
# 例：index_constituents 由面板内参数化拉取（fetchGlobalFeatureParams 也覆盖，
# 但若未来迁移面板内自取，把 key 移入此处并注明原因）。
EXCEPTIONS: set[str] = set()


def _read(path: Path) -> str:
    if not path.exists():  # pragma: no cover - guards a moved file
        pytest.fail(f"required file not found: {path}")
    return path.read_text(encoding="utf-8")


def test_secondary_cache_reads_parse() -> None:
    """Sanity: the regex actually finds cache reads in MarketSecondaryTabs."""
    reads = _secondary_cache_reads()
    assert "margin_detail" in reads
    assert len(reads) > 20


def _secondary_cache_reads() -> set[str]:
    src = _read(SECONDARY_TSX)
    return set(re.findall(r'globalCache\.get\(\s*"([^"]+)"\s*\)', src))


def _overview_fetches() -> set[str]:
    src = _read(OVERVIEW_TS)
    return set(re.findall(r'fetchGlobalFeature(?:Params)?\(\s*"([^"]+)"', src))


def test_every_cache_read_has_a_fetch() -> None:
    """每个 MarketSecondaryTabs 的 globalCache.get 都必须在 MarketOverviewPage 有拉取。"""
    reads = _secondary_cache_reads()
    fetches = _overview_fetches()
    missing = sorted(reads - fetches - EXCEPTIONS)
    assert not missing, (
        "以下 feature 在市场页二级 Tab 被渲染（globalCache.get）但从未被拉取"
        "(fetchGlobalFeature*)——重构成批丢失接线时会在这里报错：\n  " + "\n  ".join(missing)
    )


def test_fetches_are_subset_of_backend_feature_table() -> None:
    """fetch 的每个 key 必须存在于后端 FEATURE_TABLE（防手滑写错 key，如 disclosure_schedule 事件）。"""
    from tradingagents_api.astock_features import FEATURE_TABLE

    fetches = _overview_fetches()
    unknown = sorted(k for k in fetches if k not in FEATURE_TABLE)
    assert not unknown, f"MarketOverviewPage 拉取了不存在的 feature key: {unknown}"
