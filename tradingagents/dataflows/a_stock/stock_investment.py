"""公司证券投资（Phase 17.01）— 东财数据中心 公司投资统计（炒股榜）。

数据源（东财 datacenter-web，2026-10-01 实测核实，code=0）：
reportName 提取自 data.eastmoney.com/gstz/（公司投资）页外链 JS：

* ``RPTA_WEB_ZQTZTJ``  公司证券投资**统计**（21424 条，每股每报告期一行）
* ``RPTA_WEB_ZQTZMX``  证券投资明细 —— **弃用**：金额字段量纲异常
  （实测 QMJZ 4.9e16 等明显失真，无法安全换算），不动。

已核验字段与量纲（2026-10-01 实测，统计表）：

* 金额字段（``SYHJ`` 收益合计 / ``QMJZHJ`` 期末市值合计 / ``JLR`` 净利润）为
  **元**，本模块输出 **亿元**（``/1e8``，2 位小数）。
* ``SJLTZ``（净利润同比）/ ``ZQTZBL``（证券投资占净资产比）**已是百分数**。
* ``EDATE``（报告期，半年频）降序可用；个股过滤 ``(SCODE="…")`` 可用。
* **服务端按 ``QMJZHJ`` 排序无效**（空值散布在前，与 WTLCTJ 同款问题）——
  市场模式按最新报告期分页拉全量（最新期 1045 行，3 页 ×500）后本地按
  ``QMJZHJ`` 降序（空值最后），年度缺省取报表最新 ``EDATE``。
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from .http_client import default_client

_DC_WEB = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_COLS = (
    "SCODE,SNAME,EDATE,ZQGS,SYHJ,QMJZHJ,JLR,SJLTZ,ZQTZBL"
)


def _dc_get(
    report_name: str,
    columns: str,
    *,
    filter_str: str = "",
    sort_columns: str = "",
    sort_types: str = "-1",
    page_number: int = 1,
    page_size: int = 50,
    retries: int = 3,
) -> list[dict]:
    """东财 datacenter-web 单页查询（代理绕过 + 重试，网络异常降级为空）。"""
    params = {
        "reportName": report_name,
        "columns": columns,
        "pageNumber": str(max(1, page_number)),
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
            j = default_client.get(_DC_WEB, params=params, timeout=25).json()
            if j.get("code") == 0 and j.get("result"):
                return j["result"].get("data") or []
            return []
        except Exception as exc:  # noqa: BLE001 — 网络层异常统一降级为空
            last_exc = exc
            if attempt < retries:
                time.sleep(attempt)
    if last_exc is not None:  # pragma: no cover - exercised only on network failure
        print(f"[stock_investment] {report_name} failed: {last_exc}")
    return []


def _to_float(v: Any) -> float | None:
    try:
        if v is None or v == "":
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


def _yi(v: Any) -> str:
    """元 → 亿元字符串（2 位小数）；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f / 1e8:.2f}"


def _num2(v: Any) -> str:
    """已是百分数的数值 → 2 位小数字符串（不再 ×100）；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f:.2f}"


def _d(v: Any) -> str:
    return str(v)[:10] if v else "-"


def _clean(v: Any) -> str:
    return str(v) if v not in (None, "") else "-"


def _latest_edate() -> str:
    """报表最新报告期（YYYY-MM-DD）。"""
    rows = _dc_get("RPTA_WEB_ZQTZTJ", _COLS, sort_columns="EDATE", sort_types="-1", page_size=1)
    return str(rows[0].get("EDATE", ""))[:10] if rows else ""


def get_stock_investment(ticker: str = "", report_date: str = "", page_size: int = 50) -> str:
    """公司证券投资统计（东财 RPTA_WEB_ZQTZTJ）。

    Args:
        ticker: 个股代码（6 位）→ 该股全部报告期的证券投资史（按报告期降序）；
                空则全市场「最新报告期」按期末市值合计降序（本地排序）。
        report_date: 报告期 YYYY-MM-DD；市场模式空则取报表最新报告期。
        page_size: 返回前 N 条。

    Returns:
        Markdown 管道表（供 ``_parse_stock_investment`` 解析）。
    """
    t = str(ticker or "").strip()
    if t:
        rows = _dc_get(
            "RPTA_WEB_ZQTZTJ",
            _COLS,
            filter_str=f'(SCODE="{t}")',
            sort_columns="EDATE",
            sort_types="-1",
            page_size=page_size,
        )
        if not rows:
            return f"# 公司证券投资 | {t} | 暂无数据\n\n⚠️ 东财 RPTA_WEB_ZQTZTJ 无数据。"
    else:
        edate = str(report_date or "").strip()[:10] or _latest_edate()
        if not edate:
            return "# 公司证券投资 | 暂无数据\n\n⚠️ 东财 RPTA_WEB_ZQTZTJ 无数据。"
        rows: list[dict] = []
        for page in range(1, 4):  # 最新期实测 ~1045 行，3 页足够
            batch = _dc_get(
                "RPTA_WEB_ZQTZTJ",
                _COLS,
                filter_str=f"(EDATE='{edate}')",
                page_number=page,
                page_size=500,
                retries=2,
            )
            if not batch:
                break
            rows.extend(batch)
            if len(batch) < 500:
                break

        def _rank(r: dict) -> float:
            f = _to_float(r.get("QMJZHJ"))
            return f if f is not None else float("-inf")

        rows.sort(key=_rank, reverse=True)
        rows = rows[: max(1, page_size)]
        if not rows:
            return f"# 公司证券投资 | {edate} | 暂无数据\n\n⚠️ 该报告期无数据。"
        edate_label = edate
    label = t or edate_label
    lines = []
    for r in rows:
        lines.append(" | ".join([
            _clean(r.get("SCODE")),
            _clean(r.get("SNAME")),
            _d(r.get("EDATE")),
            _clean(r.get("ZQGS")),
            _yi(r.get("SYHJ")),
            _yi(r.get("QMJZHJ")),
            _yi(r.get("JLR")),
            _num2(r.get("SJLTZ")),
            _num2(r.get("ZQTZBL")),
        ]))
    return "\n".join([
        f"# 公司证券投资 | {label}",
        "# Source: 东财 datacenter RPTA_WEB_ZQTZTJ",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 报告期 | 证券个数 | 收益合计(亿) | 期末市值合计(亿) | 净利润(亿) | 净利润同比% | 证券投资占净资产比%",
        *lines,
    ])
