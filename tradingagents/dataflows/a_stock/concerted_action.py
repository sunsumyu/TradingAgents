"""一致行动人（Phase 17.09）— 东财数据中心 RPTA_WEB_YZXDRINDEX。

数据源（东财数据中心·特色数据·一致行动人，2026-10-02 实测核实 code=0）：

* ``https://datacenter-web.eastmoney.com/api/data/v1/get``
  ``reportName=RPTA_WEB_YZXDRINDEX``（一致行动人指数表，实测 15.9 万行，每行动作组一行）。

已核验字段（2026-08-31 公告；600679 上海凤凰：一致行动人 18.02% 持股 8928.11 万股）：

* ``DIM_SCODE``/``SECURITYSHORTNAME`` 股票代码/简称；``MKT`` 市场（sh/sz/bj）。
* ``SHAREHDNAME`` 一致行动人（**逗号分隔的股东名串**）；``RANK`` 股东排名（**逗号分隔**）。
* ``SL`` 持股数量（**股**）；``BL`` 持股比例（**已是百分数**）；
  ``BD`` 持股数量变动（**股**，带符号，负=减持）。
* ``PUBLISHNAME`` 所属行业；``NOTICEDATE`` 公告日期；``ENDDATE`` 数据日期（报告期）。
* 列标签以 akshare ``stock_yzxdr_em`` 同名映射 + 页表头互证
  （股票代码/股票简称/一致行动人/股东排名/持股数量(股)/持股比例(%)/持股数量变动(股)/行业/公告日期）。

两种模式：

* 报告期模式（``ticker`` 空/哨兵）：取最新（或指定）报告期 ``ENDDATE`` 的全市场动作组，
  按 ``NOTICEDATE`` 降序。
* 个股模式（``ticker`` 为 6 位代码）：``(DIM_SCODE="…")`` 该股一致行动人逐期历史，
  按 ``NOTICEDATE`` 降序。

报告期频率（季度）→ TTL 默认。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_REPORT = "RPTA_WEB_YZXDRINDEX"
_DATE_REPORT = "RPTA_WEB_YZXDRDATE"


def _d10(v) -> str:
    """``YYYY-MM-DD HH:MM:SS`` → ``YYYY-MM-DD``。"""
    s = str(v or "").strip()
    return s[:10] if s else "-"


def _fmt_num(v, dp: int = 0) -> str:
    if v is None or isinstance(v, bool):
        return "-"
    try:
        n = float(v)
    except (ValueError, TypeError):
        return "-"
    return str(int(n)) if dp == 0 else f"{n:.{dp}f}"


def _fmt_pct(v) -> str:
    if v is None or isinstance(v, bool):
        return "-"
    try:
        return f"{float(v):.2f}"
    except (ValueError, TypeError):
        return "-"


def _fmt_rank(v) -> str:
    """``"2,3,5"`` → ``"第2,第3,第5"``（对齐东财页格式）。"""
    s = str(v or "").strip()
    if not s or s == "-":
        return "-"
    parts = [p.strip() for p in s.split(",") if p.strip()]
    if not parts:
        return "-"
    return ",".join(f"第{p}" for p in parts)


def _latest_end_date() -> str:
    """最新报告期（``YYYY-MM-DD``），取自 RPTA_WEB_YZXDRDATE。"""
    try:
        r = default_client.get(
            _URL,
            params={
                "reportName": _DATE_REPORT,
                "columns": "ALL",
                "pageNumber": 1,
                "pageSize": 1,
                "sortColumns": "ENDDATE",
                "sortTypes": "-1",
                "source": "WEB",
                "client": "WEB",
            },
            timeout=20,
        )
        rows = (r.json().get("result") or {}).get("data") or []
        if rows:
            return _d10(rows[0].get("ENDDATE"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("concerted action latest date failed: %s", exc)
    return ""


def _row_line(row: dict) -> str:
    return " | ".join([
        str(row.get("DIM_SCODE") or "-"),
        str(row.get("SECURITYSHORTNAME") or "-"),
        str(row.get("SHAREHDNAME") or "-"),
        _fmt_rank(row.get("RANK")),
        _fmt_num(row.get("SL")),
        _fmt_pct(row.get("BL")),
        _fmt_num(row.get("BD")),
        str(row.get("PUBLISHNAME") or "-"),
        _d10(row.get("NOTICEDATE")),
        _d10(row.get("ENDDATE")),
    ])


_HEADER = (
    "代码 | 简称 | 一致行动人 | 股东排名 | 持股数量(股) | 持股比例 | "
    "持股数量变动(股) | 行业 | 公告日期 | 数据日期"
)


def get_concerted_action(
    ticker: str = "", trade_date: str = "", page_size: int = 500
) -> str:
    """一致行动人（个股逐期 / 报告期全市场）。

    Args:
        ticker: 6 位个股代码；空/哨兵 → 报告期模式。
        trade_date: 报告期（``YYYY-MM-DD``）；空 → 最新报告期（仅报告期模式）。
        page_size: 最多返回条数（默认 500，服务端 500/页，超出自动分页）。
    """
    t = str(ticker or "").strip()
    per_stock = t.isdigit() and len(t) == 6 and not t.startswith("000000")

    cap = max(1, int(page_size))
    per_page = min(500, cap)
    rows: list[dict] = []

    if per_stock:
        filter_str = f'(DIM_SCODE="{t}")'
        title = f"# 一致行动人 | {t}"
    else:
        rd = trade_date or _latest_end_date()
        if not rd:
            return "# 一致行动人 | 暂无数据\n\n⚠️ 无法获取最新报告期。"
        filter_str = f"(enddate='{rd}')"
        title = f"# 一致行动人 | {rd}"

    try:
        page = 1
        while len(rows) < cap:
            r = default_client.get(
                _URL,
                params={
                    "reportName": _REPORT,
                    "columns": "ALL",
                    "filter": filter_str,
                    "pageNumber": page,
                    "pageSize": per_page,
                    "sortColumns": "NOTICEDATE",
                    "sortTypes": "-1",
                    "source": "WEB",
                    "client": "WEB",
                },
                timeout=25,
            )
            batch = ((r.json().get("result") or {}).get("data")) or []
            if not batch:
                break
            rows.extend(batch)
            if len(batch) < per_page:
                break
            page += 1
    except Exception as exc:  # noqa: BLE001
        logger.warning("concerted action fetch failed for %s: %s", t or "(report)", exc)
        if not rows:
            return f"{title}\n\n⚠️ 一致行动人接口不可用。"

    rows = rows[:cap]

    lines = [
        title,
        "# Source: 东财 datacenter RPTA_WEB_YZXDRINDEX",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)

    lines.append(_HEADER)
    for row in rows:
        lines.append(_row_line(row))
    return "\n".join(lines)
