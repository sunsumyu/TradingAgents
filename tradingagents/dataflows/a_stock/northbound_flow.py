"""Northbound capital flow (沪深股通) data from 同花顺 hsgtApi.

Realtime: minute-level cumulative net buying for HGT + SGT.
History: self-cached daily close snapshots.
"""

from __future__ import annotations

import csv
import logging
import os
from typing import Annotated
from datetime import datetime

import requests as _requests
from .http_client import sina_client

logger = logging.getLogger(__name__)


def _northbound_cache_path() -> str:
    """Path to local CSV cache for northbound daily close snapshots."""
    from ..config import get_config

    config = get_config()
    cache_dir = config.get(
        "data_cache_dir", os.path.expanduser("~/.tradingagents/cache")
    )
    os.makedirs(cache_dir, exist_ok=True)
    return os.path.join(cache_dir, "northbound_daily.csv")


def _save_northbound_snapshot(date_str: str, hgt: float, sgt: float) -> None:
    """Append today's northbound close to local CSV cache (dedup by date)."""
    path = _northbound_cache_path()
    existing: dict[str, tuple[str, str]] = {}
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader, None)
            for row in reader:
                if len(row) >= 3:
                    existing[row[0]] = (row[1], row[2])
    existing[date_str] = (f"{hgt:.2f}", f"{sgt:.2f}")
    sorted_dates = sorted(existing.keys())
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "hgt", "sgt"])
        for d in sorted_dates:
            writer.writerow([d, existing[d][0], existing[d][1]])


def _load_northbound_history(n: int = 20) -> list[tuple[str, float, float]]:
    """Load last N days of northbound close data from local cache."""
    path = _northbound_cache_path()
    if not os.path.exists(path):
        return []
    rows: list[tuple[str, float, float]] = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        next(reader, None)
        for row in reader:
            if len(row) >= 3:
                try:
                    rows.append((row[0], float(row[1]), float(row[2])))
                except ValueError:
                    continue
    return rows[-n:]


def format_northbound_markdown(
    curr_date: str,
    hgt_close: float | None,
    sgt_close: float | None,
    got_realtime: bool,
    realtime_ticks: list[tuple[str, Any, Any]],
    history: list[tuple[str, float, float]],
    include_history: bool = False,
    error_msg: str = "",
) -> str:
    """Format northbound flow data into standard Markdown for agents."""
    lines = [
        f"# Northbound Capital Flow ({curr_date})",
        "# Source: 同花顺 hsgtApi (沪深股通) + local cache",
        "",
    ]

    if error_msg:
        lines.append(f"Realtime northbound data unavailable: {error_msg}")
    elif not got_realtime:
        lines.append("No realtime northbound data (non-trading hours or error).")
    else:
        lines.append("## Realtime (cumulative net buying, 亿元)")
        for t, h, s in realtime_ticks:
            lines.append(f"  {t}: HGT={h} SGT={s}")

        hgt_val = hgt_close or 0.0
        sgt_val = sgt_close or 0.0
        total = hgt_val + sgt_val
        lines.append(
            f"\nClose: HGT(沪股通)={hgt_val:.2f}亿 "
            f"SGT(深股通)={sgt_val:.2f}亿 "
            f"Total={total:.2f}亿"
        )
        if total > 0:
            lines.append("Signal: Net northbound INFLOW (bullish)")
        elif total < 0:
            lines.append("Signal: Net northbound OUTFLOW (bearish)")

    if include_history:
        if history:
            lines.append(f"\n## Historical Daily Close (last {len(history)} days)")
            lines.append("Date | HGT(沪股通)亿 | SGT(深股通)亿 | Total亿")
            for date_str, h, s in history:
                lines.append(f"  {date_str} | {h:.2f} | {s:.2f} | {h + s:.2f}")
        else:
            lines.append("\nNo historical northbound data in local cache.")

    return "\n".join(lines)


def get_northbound_flow_structured(
    curr_date: str,
    include_history: bool = True,
) -> tuple[dict[str, Any], str]:
    """Get northbound capital flow (沪深股通) in dual-track format."""
    hsgt_headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "Chrome/117.0.0.0 Safari/537.36"
        ),
        "Host": "data.hexin.cn",
        "Referer": "https://data.hexin.cn/",
    }

    hgt_close: float | None = None
    sgt_close: float | None = None
    got_realtime = False
    realtime_ticks: list[tuple[str, Any, Any]] = []
    error_msg = ""

    try:
        url_rt = "https://data.hexin.cn/market/hsgtApi/method/dayChart/"
        r = sina_client.get(url_rt, headers=hsgt_headers, timeout=10)
        d = r.json()

        times = list(d.get("time", []))
        hgt = list(d.get("hgt", []))
        sgt = list(d.get("sgt", []))

        if times:
            last_hgt = hgt[-1] if hgt else None
            last_sgt = sgt[-1] if sgt else None
            while len(hgt) < len(times):
                hgt.append(last_hgt if last_hgt is not None else "N/A")
            while len(sgt) < len(times):
                sgt.append(last_sgt if last_sgt is not None else "N/A")

            n = len(times)
            start_idx = max(0, n - 10)
            for i in range(start_idx, n):
                t = times[i]
                h = hgt[i] if i < len(hgt) else "N/A"
                s = sgt[i] if i < len(sgt) else "N/A"
                realtime_ticks.append((t, h, s))

            try:
                hgt_close = float(hgt[-1]) if hgt and hgt[-1] != "N/A" else 0.0
            except (ValueError, TypeError):
                hgt_close = 0.0

            try:
                sgt_close = float(sgt[-1]) if sgt and sgt[-1] != "N/A" else 0.0
            except (ValueError, TypeError):
                sgt_close = 0.0

            got_realtime = True

            # Save today's snapshot for history
            today_str = datetime.now().strftime("%Y-%m-%d")
            _save_northbound_snapshot(today_str, hgt_close, sgt_close)

    except Exception as e:
        logger.warning("Northbound realtime fetch failed: %s", e)
        error_msg = str(e)

    # Historical
    history_records = _load_northbound_history(20) if include_history else []

    # Frozen-source detection: 同花顺 hsgtApi stopped publishing real northbound
    # net-buy figures after the 2024-08 disclosure rule change and now returns
    # the same snapshot every day. When every history row carries an identical
    # (HGT, SGT) pair, flag it so panels warn instead of rendering N identical
    # bars as if they were real daily flows.
    notice: str | None = None
    if len(history_records) >= 3 and len({(h, s) for _, h, s in history_records}) == 1:
        notice = (
            "数据源已停止更新北向净买额（2024-08 披露规则调整），当前返回冻结残留值"
            "（历史各日数值完全相同），以下数据仅供参考；口径为全市场沪深股通，非个股数据"
        )

    structured = {
        "hgt_net_inflow": hgt_close if got_realtime else None,
        "sgt_net_inflow": sgt_close if got_realtime else None,
        "history": [
            {"date": d, "hgt": h, "sgt": s}
            for d, h, s in history_records
        ],
        "notice": notice,
    }

    md = format_northbound_markdown(
        curr_date=curr_date,
        hgt_close=hgt_close,
        sgt_close=sgt_close,
        got_realtime=got_realtime,
        realtime_ticks=realtime_ticks,
        history=history_records,
        include_history=include_history,
        error_msg=error_msg,
    )

    return structured, md


def get_northbound_flow(
    curr_date: Annotated[str, "Date YYYY-MM-DD"],
    include_history: Annotated[
        bool, "Include historical daily data (last 20 trading days)"
    ] = False,
) -> str:
    """Get northbound capital flow (沪深股通) from 同花顺 hsgtApi (Agent markdown facade)."""
    _, md = get_northbound_flow_structured(curr_date, include_history=include_history)
    return md
