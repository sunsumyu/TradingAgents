"""财报数据中心 — 业绩预告 + 业绩快报。

Data source: akshare (东方财富业绩预告/快报)

Functions:
    get_earnings_forecast() — 业绩预告
    get_earnings_express()  — 业绩快报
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

    东财 full-market report functions are keyed by *report period* (季末), not
    by an arbitrary trade date: passing e.g. 20261015 returns nothing.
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


def _fmt_period(p: str) -> str:
    return f"{p[:4]}-{p[4:6]}-{p[6:]}" if len(p) == 8 else p


def get_earnings_forecast(curr_date: str = "", forecast_type: str = "all") -> str:
    """业绩预告（东财 stock_yjyg_em）。

    Args:
        curr_date: 报告期末日 yyyy-mm-dd (如 2026-09-30)；留空/非季末时回溯最近季末
        forecast_type: "all" | "rise" (大幅上升) | "fall" (大幅下降) |
                       "pre_increase" (预增) | "pre_decrease" (预减) |
                       "pre_profit" (预盈) | "pre_loss" (预亏) |
                       "uncertain" (不确定) | "no_big_change" (无大幅变动)

    Returns markdown table::

        # 业绩预告 | 2026-06-30
        序号 | 证券代码 | 证券简称 | 报告期 | 预告类型 | 预测指标 | 业绩变动 | 公告日期
    """
    import pandas as pd

    lines = ["# 业绩预告"]

    if curr_date:
        ref_date = datetime.strptime(curr_date, "%Y-%m-%d")
    else:
        ref_date = datetime.now()

    lines.append(f"\n数据日期: {ref_date.strftime('%Y-%m-%d')}")

    # 业绩预告（按报告期，回溯最近几个季末）
    df = None
    period = ""
    for cand in _report_period_candidates(ref_date):
        df = _safe_akshare_call("stock_yjyg_em", date=cand)
        if df is not None and not df.empty:
            period = cand
            break
    if df is None or df.empty:
        lines.append(f"\n{ref_date.strftime('%Y-%m-%d')} 无业绩预告数据。")
        return "\n".join(lines)

    lines[0] = f"# 业绩预告 | {_fmt_period(period)}"

    # 预告类型筛选
    if forecast_type != "all":
        type_map = {
            "rise": "大幅上升",
            "fall": "大幅下降",
            "pre_increase": "预增",
            "pre_decrease": "预减",
            "pre_profit": "预盈",
            "pre_loss": "预亏",
            "uncertain": "不确定",
            "no_big_change": "无大幅变动",
        }
        kw = type_map.get(forecast_type, "")
        if kw and "预告类型" in df.columns:
            df = df[df["预告类型"].astype(str).str.contains(kw, na=False)]

    lines.append(f"\n共 {len(df)} 条记录")
    lines.append(
        "序号 | 证券代码 | 证券简称 | 报告期 | 预告类型 | 预测指标 | 业绩变动 | 公告日期"
    )

    for idx, (_, row) in enumerate(df.head(100).iterrows(), 1):
        code = str(row.get("股票代码", row.get("证券代码", "")))
        name = str(row.get("股票简称", row.get("证券简称", "")))
        ftype = str(row.get("预告类型", ""))
        indicator = str(row.get("预测指标", ""))
        change = str(row.get("业绩变动", ""))
        ann = str(row.get("公告日期", ""))[:10]
        lines.append(
            f"  {idx} | {code} | {name} | {_fmt_period(period)} | {ftype} | "
            f"{indicator} | {change[:80]} | {ann}"
        )

    return "\n".join(lines)


def get_earnings_express(curr_date: str = "") -> str:
    """业绩快报（东财 stock_yjkb_em）。

    Returns markdown table::

        # 业绩快报 | 2026-06-30
        序号 | 证券代码 | 证券简称 | 报告期 | 每股收益 | 净资产收益率 |
        营业收入(万) | 净利润(万) | 公告日期
    """
    import pandas as pd

    lines = ["# 业绩快报"]

    if curr_date:
        ref_date = datetime.strptime(curr_date, "%Y-%m-%d")
    else:
        ref_date = datetime.now()

    lines.append(f"\n数据日期: {ref_date.strftime('%Y-%m-%d')}")

    # 业绩快报（按报告期，回溯最近几个季末）
    df = None
    period = ""
    for cand in _report_period_candidates(ref_date):
        df = _safe_akshare_call("stock_yjkb_em", date=cand)
        if df is not None and not df.empty:
            period = cand
            break
    if df is None or df.empty:
        lines.append(f"\n{ref_date.strftime('%Y-%m-%d')} 无业绩快报数据。")
        return "\n".join(lines)

    lines[0] = f"# 业绩快报 | {_fmt_period(period)}"
    lines.append(f"\n共 {len(df)} 条记录")
    lines.append(
        "序号 | 证券代码 | 证券简称 | 报告期 | 每股收益 | 净资产收益率 | "
        "营业收入(万) | 净利润(万) | 公告日期"
    )

    for idx, (_, row) in enumerate(df.head(100).iterrows(), 1):
        code = str(row.get("股票代码", row.get("证券代码", "")))
        name = str(row.get("股票简称", row.get("证券简称", "")))
        eps = row.get("每股收益", 0) or 0
        roe = row.get("净资产收益率", 0) or 0
        revenue = row.get("营业收入-营业收入", row.get("营业收入", 0)) or 0
        net_profit = row.get("净利润-净利润", row.get("净利润", 0)) or 0
        ann = str(row.get("公告日期", ""))[:10]

        lines.append(
            f"  {idx} | {code} | {name} | {_fmt_period(period)} | {float(eps):.2f} | "
            f"{float(roe):.2f} | {float(revenue):.2f} | {float(net_profit):.2f} | {ann}"
        )

    return "\n".join(lines)
