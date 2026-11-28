"""关联交易（Phase 16.03）— 东财数据中心 个股关联交易公告明细。

数据源（东财 datacenter-web，2026-10-01 实测核实，code=0）：
reportName 提取自 data.eastmoney.com/gljy/（关联交易）页外链 JS
（newstatic/js/gljy/default.js）：

* ``RPT_RELATED_TRADE``  关联交易明细（836622 条）

已核验字段与量纲（2026-10-01 实测）：

* ``TRADE_AMT`` 为 **万元**（与公告原文互证：立航科技 8000 万借款、博瑞传播
  1800 万增资均吻合），本模块原值输出（东财页同口径）。
* ``OPERATE_INCOME``/``NETPROFIT`` 为 **元**（占比较小的历史字段，不输出）。
* ``TRADE_PROFILE`` 为交易简介长文本（数千字），**必须显式选列排除**。
* 排序 ``NOTICE_DATE``（公告日期）降序；个股过滤 ``(SECURITY_CODE="…")``；
  数值比较过滤可直接写 ``TRADE_AMT>0``（无引号）。
* ``D20_CLOSE_ADJCHRATE``（公告后 20 日涨跌幅，已是百分数）多数为空，不输出。
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from .http_client import default_client

_DC_WEB = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_COLS = (
    "SECURITY_CODE,SECURITY_NAME_ABBR,RELATED_PARTY,RELATED_RELATION,IS_CONTROL,"
    "TRADE_WAY,TRADE_AMT,CURRENCY_NAME,TRADE_START_DATE,END_DATE,NOTICE_DATE"
)


def _dc_get(
    *,
    filter_str: str = "",
    sort_columns: str = "",
    sort_types: str = "-1",
    page_size: int = 50,
    retries: int = 3,
) -> list[dict]:
    """东财 datacenter-web 单页查询（代理绕过 + 重试，网络异常降级为空）。"""
    params = {
        "reportName": "RPT_RELATED_TRADE",
        "columns": _COLS,
        "pageNumber": "1",
        "pageSize": str(max(1, page_size)),
        "sortColumns": sort_columns,
        "sortTypes": sort_types,
        "filter": filter_str,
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
        print(f"[related_parties] RPT_RELATED_TRADE failed: {last_exc}")
    return []


def _to_float(v: Any) -> float | None:
    try:
        if v is None or v == "":
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


def _wan(v: Any) -> str:
    """万元数值 → 2 位小数字符串；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f:.2f}"


def _d(v: Any) -> str:
    return str(v)[:10] if v else "-"


def _clean(v: Any) -> str:
    return str(v) if v not in (None, "") else "-"


def get_related_trade(ticker: str = "", page_size: int = 50) -> str:
    """关联交易明细（东财 RPT_RELATED_TRADE，按公告日期降序）。

    Args:
        ticker: 个股代码（6 位）；空则全市场。
        page_size: 返回前 N 条。

    Returns:
        Markdown 管道表（供 ``_parse_related_trade`` 解析）。
    """
    filt = f'(SECURITY_CODE="{ticker.strip()}")' if ticker.strip() else ""
    rows = _dc_get(
        filter_str=filt,
        sort_columns="NOTICE_DATE",
        sort_types="-1",
        page_size=page_size,
    )
    if not rows:
        scope = ticker or "全市场"
        return f"# 关联交易 | {scope} | 暂无数据\n\n⚠️ 东财 RPT_RELATED_TRADE 无数据。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            _clean(r.get("SECURITY_CODE")),
            _clean(r.get("SECURITY_NAME_ABBR")),
            _clean(r.get("RELATED_PARTY")),
            _clean(r.get("RELATED_RELATION")),
            _clean(r.get("IS_CONTROL")),
            _clean(r.get("TRADE_WAY")),
            _wan(r.get("TRADE_AMT")),
            _clean(r.get("CURRENCY_NAME")),
            _d(r.get("TRADE_START_DATE")),
            _d(r.get("END_DATE")),
            _d(r.get("NOTICE_DATE")),
        ]))
    return "\n".join([
        "# 关联交易",
        "# Source: 东财 datacenter RPT_RELATED_TRADE",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 关联方 | 关联关系 | 是否控制方 | 交易方式 | 交易金额(万元) | 币种 | 起始日 | 截止日 | 公告日期",
        *lines,
    ])
