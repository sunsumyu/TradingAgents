"""财报预约披露（Phase 16.02）— 东财数据中心 预约披露时间表。

数据源（东财 datacenter-web，2026-09-30 实测核实，code=0）：

* ``RPT_PUBLIC_BS_APPOIN``  预约披露时间表  https://data.eastmoney.com/bbsj/yysj.html
  （全表 256835 条 = 每股每报告期一行）

已核验字段与过滤语法（2026-09-30 实测）：

* 本报表的 datacenter filter 语法：**日期值必须单引号、字符串代码必须双引号**
  （`(REPORT_DATE='2026-09-30')(SECURITY_CODE="600519")` 可用；全双引号日期
  报 `9501 filter字段中日期参数格式错误`，全单引号组合报 InputMismatchException）。
* ``REPORT_DATE`` 为报告期（季末，datetime）；``REPORT_TYPE_NAME`` 如
  「2026年 三季报」；``FIRST_APPOINT_DATE`` 首次预约、``APPOINT_PUBLISH_DATE``
  当前预约（含变更）、``ACTUAL_PUBLISH_DATE`` 实际披露、``RESIDUAL_DAYS`` 距
  今天数、``IS_PUBLISH`` ``'0'``=未披露 / ``'1'``=已披露。
* 个股模式：`(SECURITY_CODE="…")` 按报告期降序（含未来预约期）。
* 市场模式：`(IS_PUBLISH='0')(REPORT_DATE='<最近已结束季末>')` 按
  ``APPOINT_PUBLISH_DATE`` 升序 = 即将披露日历。
"""

from __future__ import annotations

import time
from datetime import date as _date, datetime
from typing import Any

from .http_client import default_client

_DC_WEB = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_APPOIN_COLS = (
    "SECURITY_CODE,SECURITY_NAME_ABBR,REPORT_TYPE_NAME,REPORT_DATE,"
    "FIRST_APPOINT_DATE,APPOINT_PUBLISH_DATE,ACTUAL_PUBLISH_DATE,"
    "RESIDUAL_DAYS,IS_PUBLISH,TRADE_MARKET"
)


def _rpta_get(
    report_name: str,
    columns: str,
    *,
    filter_str: str = "",
    sort_columns: str = "",
    sort_types: str = "-1",
    page_size: int = 50,
    retries: int = 3,
) -> list[dict]:
    """东财 datacenter-web 单页查询（代理绕过 + 重试，异常降级为空）。"""
    params = {
        "reportName": report_name,
        "columns": columns,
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
        print(f"[disclosure] {report_name} failed: {last_exc}")
    return []


def _last_quarter_end(today: _date | None = None) -> str:
    """最近一个已结束的季末（YYYY-MM-DD）——市场模式「当前报告期」。"""
    d = today or _date.today()
    for month, day in ((12, 31), (9, 30), (6, 30), (3, 31)):
        q_end = _date(d.year, month, day)
        if q_end <= d:
            return q_end.isoformat()
    return _date(d.year - 1, 12, 31).isoformat()


def _d(v: Any) -> str:
    return str(v)[:10] if v else "-"


def _clean(v: Any) -> str:
    return str(v) if v not in (None, "") else "-"


def get_disclosure_schedule(ticker: str = "", curr_date: str = "", page_size: int = 24) -> str:
    """预约披露时间表（东财 RPT_PUBLIC_BS_APPOIN）。

    Args:
        ticker: 个股代码（6 位）→ 该股全部报告期的预约/实际披露史（按报告期降序）；
                空则全市场「即将披露」（最近已结束报告期、未披露、按当前预约日升序）。
        curr_date: 参考日期 YYYY-MM-DD；市场模式用于确定当前报告期。
        page_size: 返回前 N 条。

    Returns:
        Markdown 管道表（供 ``_parse_disclosure_appoint`` 解析）。
    """
    t = str(ticker or "").strip()
    if t:
        filt = f'(SECURITY_CODE="{t}")'
        sort_cols, sort_types = "REPORT_DATE", "-1"
    else:
        ref = curr_date[:10] or _date.today().isoformat()
        filt = f"(IS_PUBLISH='0')(REPORT_DATE='{_last_quarter_end(_date.fromisoformat(ref))}')"
        sort_cols, sort_types = "APPOINT_PUBLISH_DATE", "1"

    rows = _rpta_get(
        "RPT_PUBLIC_BS_APPOIN",
        _APPOIN_COLS,
        filter_str=filt,
        sort_columns=sort_cols,
        sort_types=sort_types,
        page_size=page_size,
    )
    scope = t or "全市场（即将披露）"
    if not rows:
        return f"# 预约披露 | {scope} | 暂无数据\n\n⚠️ 东财 RPT_PUBLIC_BS_APPOIN 无数据。"
    lines = []
    for r in rows:
        is_pub = str(r.get("IS_PUBLISH", "") or "")
        state = "已披露" if is_pub == "1" else "未披露"
        lines.append(" | ".join([
            _clean(r.get("SECURITY_CODE")),
            _clean(r.get("SECURITY_NAME_ABBR")),
            _clean(r.get("REPORT_TYPE_NAME")),
            _d(r.get("REPORT_DATE")),
            _d(r.get("FIRST_APPOINT_DATE")),
            _d(r.get("APPOINT_PUBLISH_DATE")),
            _d(r.get("ACTUAL_PUBLISH_DATE")),
            _clean(r.get("RESIDUAL_DAYS")),
            state,
        ]))
    return "\n".join([
        "# 预约披露",
        "# Source: 东财 datacenter RPT_PUBLIC_BS_APPOIN",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 报告类型 | 报告期 | 首次预约 | 最新预约 | 实际披露日 | 剩余天数 | 状态",
        *lines,
    ])
