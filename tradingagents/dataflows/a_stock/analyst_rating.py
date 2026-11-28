"""分析师评级数据中心 — 个股投资评级 + 盈利预测（EPS）。

Data source: akshare ``stock_profit_forecast_em``（东方财富盈利预测/机构评级报表）

Functions:
    get_analyst_rating() — 分析师评级分档家数 + 未来各年度预测每股收益
"""

from __future__ import annotations

import logging
import re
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


# 东方财富「盈利预测」报表中的机构评级分档列（近六个月）。
# 形如 ``机构投资评级(近六个月)-买入``，各档为给出该评级的机构家数。
_RATING_BUCKETS: list[tuple[str, str]] = [
    ("机构投资评级(近六个月)-买入", "买入"),
    ("机构投资评级(近六个月)-增持", "增持"),
    ("机构投资评级(近六个月)-中性", "中性"),
    ("机构投资评级(近六个月)-减持", "减持"),
    ("机构投资评级(近六个月)-卖出", "卖出"),
]


def _first_col(df, candidates: list[str]) -> str | None:
    """Return the first column name present in ``df`` from ``candidates``."""
    for c in candidates:
        if c in df.columns:
            return c
    return None


def _num_or_blank(value: Any) -> str:
    """Format a numeric cell for the markdown table (blank when missing/NaN)."""
    if value is None:
        return ""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return ""
    if f != f:  # NaN
        return ""
    return f"{f:.2f}"


def get_analyst_rating(curr_date: str = "", period: str = "一月内") -> str:
    """分析师评级（个股投资评级 + 盈利预测）。

    数据源为东方财富盈利预测报表（akshare ``stock_profit_forecast_em``）。该报表
    为市场级数据，逐证券列出近六个月的机构评级分档家数（买入/增持/中性/减持/
    卖出）以及未来各年度预测每股收益。

    Args:
        curr_date: 报告日期 yyyy-mm-dd
        period: 保留参数（东财报表固定为近六个月口径）

    Returns markdown table::

        # 价值分析 - 个股投资评级 | 2026-10-12
        序号 | 证券代码 | 证券简称 | 研报数 | 综合评级 | 买入 | 增持 | 中性 |
        减持 | 卖出 | 2025预测EPS | 2026预测EPS | 2027预测EPS | 2028预测EPS
    """
    lines = ["# 价值分析 - 个股投资评级"]

    if curr_date:
        try:
            ref_date = datetime.strptime(curr_date, "%Y-%m-%d")
        except ValueError:
            ref_date = datetime.now()
    else:
        ref_date = datetime.now()

    lines.append(f"\n数据日期: {ref_date.strftime('%Y-%m-%d')}")
    lines.append(f"统计周期: {period}")

    df = _safe_akshare_call("stock_profit_forecast_em", symbol="")
    if df is None or df.empty:
        lines.append(f"\n{ref_date.strftime('%Y-%m-%d')} 无分析师评级数据。")
        return "\n".join(lines)

    col_code = _first_col(df, ["代码", "证券代码", "股票代码"])
    col_name = _first_col(df, ["名称", "证券简称", "股票简称"])
    col_reports = _first_col(df, ["研报数", "研报数量", "机构数"])

    # 动态发现预测年度 EPS 列（如 "2025预测每股收益"），按年份升序取前 4 个。
    eps_cols: list[tuple[str, str]] = []
    for c in df.columns:
        m = re.search(r"(\d{4})\s*预测每股收益", str(c))
        if m:
            eps_cols.append((m.group(1), c))
    eps_cols.sort(key=lambda x: x[0])
    eps_cols = eps_cols[:4]

    if col_code is None:
        lines.append(f"\n{ref_date.strftime('%Y-%m-%d')} 分析师评级数据列结构异常。")
        return "\n".join(lines)

    lines.append(f"\n共 {len(df)} 条记录")
    lines.append(
        "序号 | 证券代码 | 证券简称 | 研报数 | 综合评级 | 买入 | 增持 | 中性 | 减持 | 卖出"
        + "".join(f" | {y}预测EPS" for y, _ in eps_cols)
    )

    bucket_labels = [label for _, label in _RATING_BUCKETS]
    for idx, (_, row) in enumerate(df.head(100).iterrows(), 1):
        code = str(row.get(col_code, "") or "")
        name = str(row.get(col_name, "") or "") if col_name else ""
        reports = row.get(col_reports) if col_reports else None

        bucket_map: dict[str, float] = {}
        for col, label in _RATING_BUCKETS:
            if col not in df.columns:
                continue
            try:
                fv = float(row.get(col))
            except (TypeError, ValueError):
                fv = 0.0
            if fv != fv:  # NaN
                fv = 0.0
            bucket_map[label] = fv

        overall = ""
        if bucket_map:
            top_label, top_val = max(bucket_map.items(), key=lambda kv: kv[1])
            if top_val > 0:
                overall = top_label

        parts = [str(idx), code, name, _num_or_blank(reports), overall]
        for label in bucket_labels:
            parts.append(_num_or_blank(bucket_map.get(label)) if label in bucket_map else "")
        for _, col in eps_cols:
            parts.append(_num_or_blank(row.get(col)))

        lines.append("  " + " | ".join(parts))

    return "\n".join(lines)
