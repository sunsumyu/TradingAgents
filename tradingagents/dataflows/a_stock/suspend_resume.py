"""停复牌信息（Phase 17.01）— 东财数据中心 沪深北停复牌明细。

数据源（东财 datacenter-web，2026-10-01 实测核实，code=0）：
reportName 提取自 data.eastmoney.com/tfpxx/ 页外链 JS（newstatic/js/tfpxx/index.js）：

* ``RPT_SUSPEND_DATE``                 可选交易日列表（2032 日，SUSPEND_START_DATE 降序）
* ``RPT_CUSTOM_SUSPEND_DATA_INTERFACE`` 指定日期的停复牌明细

**filter 语法（本报表特有，缺一即 9501）：**

* ``(DATETIME='YYYY-MM-DD')`` —— 必含，语义为「该交易日视角下的停复牌记录」
  （含当日新停牌与该日复牌的记录，如停牌一天者 SUSPEND_START_DATE 为前一日）；
* ``(MARKET="全部")`` —— 必含；也可为 沪市A股/科创板/深市A股/创业板/沪市B股/
  深市B股/京市A股（中文值，双引号）。**不支持个股过滤**。

已核验字段：``SUSPEND_START_DATE``（停牌开始日）/ ``SUSPEND_START_TIME`` /
``SUSPEND_END_TIME``（复牌时间）/ ``SUSPEND_EXPIRE``（连续停牌、停牌一天…）/
``SUSPEND_REASON``（刊登重要公告…）/ ``PREDICT_RESUME_DATE``（预计复牌日）/
``TRADE_MARKET``。
"""

from __future__ import annotations

import time
from datetime import date as _date, datetime
from typing import Any

from .http_client import default_client

_DC_WEB = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_COLS = (
    "SECURITY_CODE,SECURITY_NAME_ABBR,TRADE_MARKET,SUSPEND_START_DATE,"
    "SUSPEND_START_TIME,SUSPEND_END_TIME,SUSPEND_EXPIRE,SUSPEND_REASON,PREDICT_RESUME_DATE"
)


def _dc_get(
    *,
    filter_str: str,
    sort_columns: str = "SUSPEND_START_DATE",
    sort_types: str = "-1",
    page_size: int = 200,
    retries: int = 3,
) -> list[dict]:
    """东财 datacenter-web 单页查询（代理绕过 + 重试，网络异常降级为空）。"""
    params = {
        "reportName": "RPT_CUSTOM_SUSPEND_DATA_INTERFACE",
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
        print(f"[suspend_resume] RPT_CUSTOM_SUSPEND_DATA_INTERFACE failed: {last_exc}")
    return []


def _dt(v: Any) -> str:
    """datetime → ``YYYY-MM-DD HH:MM``；空 → ``-``。"""
    s = str(v) if v else ""
    return s[:16] if s else "-"


def _d(v: Any) -> str:
    return str(v)[:10] if v else "-"


def _clean(v: Any) -> str:
    return str(v) if v not in (None, "") else "-"


def get_suspend_resume(curr_date: str = "", page_size: int = 100) -> str:
    """指定交易日的沪深北停复牌明细（东财 RPT_CUSTOM_SUSPEND_DATA_INTERFACE）。

    Args:
        curr_date: 交易日 YYYY-MM-DD；空则取今天（非交易日自然为空）。
        page_size: 返回前 N 条。

    Returns:
        Markdown 管道表（供 ``_parse_suspend_resume`` 解析）。
    """
    d = str(curr_date or "").strip()[:10] or _date.today().isoformat()
    rows = _dc_get(filter_str=f"(DATETIME='{d}')(MARKET=\"全部\")", page_size=page_size)
    if not rows:
        return f"# 停复牌 | {d} | 暂无数据\n\n⚠️ 该日无停复牌记录（非交易日或全部正常交易）。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            _clean(r.get("SECURITY_CODE")),
            _clean(r.get("SECURITY_NAME_ABBR")),
            _clean(r.get("TRADE_MARKET")),
            _d(r.get("SUSPEND_START_DATE")),
            _dt(r.get("SUSPEND_START_TIME")),
            _dt(r.get("SUSPEND_END_TIME")),
            _clean(r.get("SUSPEND_EXPIRE")),
            _clean(r.get("SUSPEND_REASON")),
            _d(r.get("PREDICT_RESUME_DATE")),
        ]))
    return "\n".join([
        f"# 停复牌 | {d}",
        "# Source: 东财 datacenter RPT_CUSTOM_SUSPEND_DATA_INTERFACE",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 市场 | 停牌日 | 停牌开始 | 复牌时间 | 停牌期限 | 停牌原因 | 预计复牌日",
        *lines,
    ])
