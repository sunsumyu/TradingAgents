"""机构持股数据中心 — 机构持仓明细 + 仓位类型。

Data source: akshare (东方财富机构持股数据)

Functions:
    get_institutional_hold() — 机构持股明细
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

    东财 report functions are keyed by *report period* (季末); an arbitrary
    trade date (e.g. 20261015) returns nothing.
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


def get_institutional_hold(
    report_date: str = "", inst_type: str = "all", position_type: str = "all"
) -> str:
    """机构持股一览（东财 十大流通股东-股东持股分析）。

    Args:
        report_date: 报告期末日 yyyy-mm-dd (如 2026-09-30)；留空/非季末时回溯最近季末

    Returns markdown table::

        # 机构持股 | 2026-09-30
        序号 | 证券代码 | 证券简称 | 股东名称 | 股东类型 | 持股数量 |
        数量变化 | 数量变化比例 | 持股变动 | 流通市值
    """
    lines = ["# 机构持股"]

    if report_date:
        ref_date = datetime.strptime(report_date, "%Y-%m-%d")
    else:
        ref_date = datetime.now()

    lines.append(f"\n数据日期: {ref_date.strftime('%Y-%m-%d')}")

    # 十大流通股东持股分析（按报告期，回溯最近几个季末）
    df = None
    period = ""
    for cand in _report_period_candidates(ref_date):
        df = _safe_akshare_call("stock_gdfx_free_holding_analyse_em", date=cand)
        if df is not None and not df.empty:
            period = cand
            break
    if df is None or df.empty:
        lines.append(f"\n{ref_date.strftime('%Y-%m-%d')} 无机构持股数据。")
        return "\n".join(lines)

    lines.append(f"\n报告期: {period[:4]}-{period[4:6]}-{period[6:]}")
    lines.append(f"\n共 {len(df)} 条记录")
    lines.append(
        "序号 | 证券代码 | 证券简称 | 股东名称 | 股东类型 | 持股数量 | "
        "数量变化 | 数量变化比例 | 持股变动 | 流通市值"
    )

    for idx, (_, row) in enumerate(df.head(100).iterrows(), 1):
        code = _s(row.get("股票代码", ""))
        name = _s(row.get("股票简称", ""))
        holder = _s(row.get("股东名称", ""))
        holder_type = _s(row.get("股东类型", ""))
        shares = _f(row.get("期末持股-数量", 0))
        shares_change = _f(row.get("期末持股-数量变化", 0))
        change_pct = _f(row.get("期末持股-数量变化比例", 0))
        change_dir = _s(row.get("期末持股-持股变动", ""))
        float_value = _f(row.get("期末持股-流通市值", 0))

        lines.append(
            f"  {idx} | {code} | {name} | {holder} | {holder_type} | "
            f"{shares:.0f} | {shares_change:.0f} | {change_pct:.4f} | "
            f"{change_dir} | {float_value:.0f}"
        )

    return "\n".join(lines)
