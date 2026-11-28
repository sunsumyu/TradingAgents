"""高管持股变动（Phase 15.02）— 东财数据中心 董监高及其亲属持股变动明细。

数据源（东财 datacenter-web，2026-09-29 实测核实，code=0）：

* ``RPT_EXECUTIVE_HOLD_DETAILS``  高管持股变动  https://data.eastmoney.com/executive/

已核验字段（2026-09-29 实测，个股过滤 ``(SECURITY_CODE="600519")``；全市场
172211 条）：

* ``CHANGE_SHARES`` 为 **股**（正=增持，负=减持）→ 本模块输出 **万股**
  （``/1e4``，2 位小数）。
* ``AVERAGE_PRICE`` 为 **元/股**（2 位小数）。
* ``CHANGE_AMOUNT`` 为 **元** → 输出 **万元**（``/1e4``，2 位小数）。
* ``CHANGE_RATIO`` 为 **百分数**（实测 41.1905 = 41.19%、0.0001 = 0.01%），
  直接 2 位小数输出（**不** ×100）。
* ``CHANGE_AFTER_HOLDNUM`` 为变动后持股数（股）→ 输出 **万股**。
* ``PERSON_DSE_RELATION`` ∈ {本人, 配偶, 子女, 父母…}；``POSITION_NAME`` 为职务。
* 报表按 ``CHANGE_DATE`` 降序；``ticker`` 为空则全市场最近记录。
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from .http_client import default_client

_DC_WEB = "https://datacenter-web.eastmoney.com/api/data/v1/get"


def _dc_get(
    report_name: str,
    *,
    filter_str: str = "",
    sort_columns: str = "",
    sort_types: str = "-1",
    page_size: int = 50,
    retries: int = 3,
) -> list[dict]:
    """东财 datacenter-web 单页查询（代理绕过 + 重试，网络异常降级为空）。"""
    params = {
        "reportName": report_name,
        "columns": "ALL",
        "filter": filter_str,
        "pageNumber": "1",
        "pageSize": str(max(1, page_size)),
        "sortColumns": sort_columns,
        "sortTypes": sort_types,
        "source": "WEB",
        "client": "WEB",
    }
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            j = default_client.get(_DC_WEB, params=params, timeout=20).json()
            if j.get("code") == 0 and j.get("result"):
                return j["result"].get("data") or []
            return []
        except Exception as exc:  # noqa: BLE001 — 网络层异常统一降级为空
            last_exc = exc
            if attempt < retries:
                time.sleep(attempt)
    if last_exc is not None:  # pragma: no cover - exercised only on network failure
        print(f"[executive_hold] {report_name} failed: {last_exc}")
    return []


def _to_float(v: Any) -> float | None:
    try:
        if v is None or v == "":
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


def _wan(v: Any) -> str:
    """股 → 万股字符串（2 位小数）；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f / 1e4:.2f}"


def _wan_money(v: Any) -> str:
    """元 → 万元字符串（2 位小数）；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f / 1e4:.2f}"


def _num2(v: Any) -> str:
    """已是百分数的数值 → 2 位小数字符串（不再 ×100）；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f:.2f}"


def _price(v: Any) -> str:
    f = _to_float(v)
    return "-" if f is None else f"{f:.2f}"


def _d(v: Any) -> str:
    return str(v)[:10] if v else "-"


def get_executive_hold(ticker: str = "", page_size: int = 50) -> str:
    """高管持股变动（东财 RPT_EXECUTIVE_HOLD_DETAILS，按变动日降序）。

    Args:
        ticker: 个股代码（6 位）；空则全市场。
        page_size: 返回前 N 条。

    Returns:
        Markdown 管道表（供 ``_parse_executive_hold`` 解析）。
    """
    filt = f'(SECURITY_CODE="{ticker.strip()}")' if ticker.strip() else ""
    rows = _dc_get(
        "RPT_EXECUTIVE_HOLD_DETAILS",
        filter_str=filt,
        sort_columns="CHANGE_DATE",
        sort_types="-1",
        page_size=page_size,
    )
    if not rows:
        scope = ticker or "全市场"
        return f"# 高管持股变动 | {scope} | 暂无数据\n\n⚠️ 东财 RPT_EXECUTIVE_HOLD_DETAILS 无数据。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            str(r.get("SECURITY_CODE", "-")),
            str(r.get("SECURITY_NAME", "-")),
            _d(r.get("CHANGE_DATE")),
            str(r.get("PERSON_NAME", "-") or "-"),
            str(r.get("POSITION_NAME", "-") or "-"),
            str(r.get("PERSON_DSE_RELATION", "-") or "-"),
            _wan(r.get("CHANGE_SHARES")),
            _price(r.get("AVERAGE_PRICE")),
            _wan_money(r.get("CHANGE_AMOUNT")),
            _num2(r.get("CHANGE_RATIO")),
            _wan(r.get("CHANGE_AFTER_HOLDNUM")),
            str(r.get("CHANGE_REASON", "-") or "-"),
        ]))
    return "\n".join([
        "# 高管持股变动",
        "# Source: 东财 datacenter RPT_EXECUTIVE_HOLD_DETAILS",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 变动日期 | 姓名 | 职务 | 关系 | 变动股数(万股) | 均价(元) | 变动金额(万元) | 变动比例% | 变动后持股(万股) | 变动原因",
        *lines,
    ])
