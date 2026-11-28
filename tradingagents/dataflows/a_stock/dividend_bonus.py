"""增发送配数据中心 — 分红送转方案明细。

Data source: akshare (东方财富分红送转数据)

Functions:
    get_dividend_bonus() — 分红送转方案明细
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


def _safe_akshare_call(fn_name: str, **kwargs) -> Any:
    try:
        import akshare as ak
        fn = getattr(ak, fn_name)
        return fn(**kwargs)
    except ImportError:
        logger.warning("akshare not installed; %s unavailable", fn_name)
        return None
    except Exception as e:
        logger.warning("akshare.%s failed: %s", fn_name, e)
        return None


def _report_period_candidates(ref_date: datetime, n: int = 6) -> list[str]:
    """Recent quarter-end report periods (YYYYMMDD), newest first.

    东财 full-market report functions are keyed by *report period* (季末),
    not by an arbitrary trade date: passing e.g. 20261015 returns nothing.
    Probe the last few quarter-ends instead.
    """
    ends = ((3, 31), (6, 30), (9, 30), (12, 31))
    out: list[str] = []
    year = ref_date.year
    for _ in range(3):
        for month, day in reversed(ends):
            d = datetime(year, month, day)
            if d <= ref_date:
                out.append(d.strftime("%Y%m%d"))
        year -= 1
    return out[:n]


def _f(v: Any) -> float:
    """Coerce a cell to float, mapping NaN/None/NaT/'' to 0.0."""
    try:
        if v is None:
            return 0.0
        f = float(v)
        return 0.0 if f != f else f  # NaN check
    except (TypeError, ValueError):
        return 0.0


def _s(v: Any) -> str:
    """Coerce a cell to a plain string; dates render as YYYY-MM-DD."""
    if v is None:
        return ""
    s = str(v)
    return "" if s in ("NaT", "nan", "None") else s[:10]


def get_dividend_bonus(curr_date: str = "", market: str = "all", status: str = "all") -> str:
    """分红送转方案明细。

    Args:
        curr_date: 除权日 or 公告日 yyyy-mm-dd
        market: "all" | "sh" | "sz" | "bj"
        status: "all" | "plan" (预案) | "implemented" (已实施)

    Returns markdown table::

        # 增发送配 | 2026-09-04
        序号 | 证券代码 | 证券简称 | 送股 | 转股 | 派息(元) | 收益 | 净资产 |
        公积金 | 未分配利润 | 预案公告日 | 股权登记日 | 除权除息日 | 方案进度
    """
    import pandas as pd

    lines = ["# 增发送配"]

    if curr_date:
        ref_date = datetime.strptime(curr_date, "%Y-%m-%d")
    else:
        ref_date = datetime.now()

    lines.append(f"\n数据日期: {ref_date.strftime('%Y-%m-%d')}")

    # 东方财富分红送转（按报告期，回溯最近几个季末）
    df = None
    for period in _report_period_candidates(ref_date):
        df = _safe_akshare_call("stock_fhps_em", date=period)
        if df is not None and not df.empty:
            lines.append(f"\n报告期: {period[:4]}-{period[4:6]}-{period[6:]}")
            break
    if df is None or df.empty:
        lines.append(f"\n{ref_date.strftime('%Y-%m-%d')} 无分红送转数据。")
        return "\n".join(lines)

    # 市场筛选
    if market != "all":
        market_prefix = {"sh": "6", "sz": "03", "bj": "8"}.get(market, "")
        if market_prefix:
            code_col = "代码" if "代码" in df.columns else "证券代码"
            df = df[df[code_col].astype(str).str.startswith(market_prefix)]

    lines.append(f"\n共 {len(df)} 条记录")
    lines.append(
        "序号 | 证券代码 | 证券简称 | 送股 | 转股 | 送转总数 | 派息(元) | "
        "收益 | 净资产 | 公积金 | 未分配利润 | 预案公告日 | 股权登记日 | "
        "除权除息日 | 方案进度"
    )

    for idx, (_, row) in enumerate(df.head(100).iterrows(), 1):
        code = _s(row.get("代码", row.get("证券代码", "")))
        name = _s(row.get("名称", row.get("证券简称", "")))
        # 东财列名: 送转股份-送转比例 / 转股比例 / 送转总比例, 现金分红-现金分红比例
        bonus = _f(row.get("送转股份-送转比例", row.get("送股", 0)))
        transfer = _f(row.get("送转股份-转股比例", row.get("转股", 0)))
        total = _f(row.get("送转股份-送转总比例", row.get("送转总数", 0)))
        dividend = _f(row.get("现金分红-现金分红比例", row.get("派息", row.get("派息(元)", 0))))
        earnings = _f(row.get("每股收益", row.get("收益", 0)))
        net_asset = _f(row.get("每股净资产", row.get("净资产", 0)))
        reserve = _f(row.get("每股公积金", row.get("公积金", 0)))
        retained = _f(row.get("每股未分配利润", row.get("未分配利润", 0)))
        announce_date = _s(row.get("预案公告日", ""))
        reg_date = _s(row.get("股权登记日", ""))
        ex_date = _s(row.get("除权除息日", ""))
        progress = _s(row.get("方案进度", ""))

        lines.append(
            f"  {idx} | {code} | {name} | {bonus:.2f} | {transfer:.2f} | "
            f"{total:.2f} | {dividend:.2f} | {earnings:.2f} | "
            f"{net_asset:.2f} | {reserve:.2f} | {retained:.2f} | "
            f"{announce_date} | {reg_date} | {ex_date} | {progress}"
        )

    return "\n".join(lines)
