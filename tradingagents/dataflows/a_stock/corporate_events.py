"""公司大事（Phase 16.01）— 东财数据中心 重大合同 + 并购重组。

数据源（东财 datacenter-web，2026-09-30 实测核实，全部 code=0）：
reportName 由 data.eastmoney.com/zdht/、/bgcz/ 页 JS（newstatic/js/*/default.js）
提取：

* ``RPTA_WEB_ZDHT_LIST``  重大合同明细  https://data.eastmoney.com/zdht/  （全市场 16207 条）
* ``RPTA_WEB_BGCZMX``     并购重组明细  https://data.eastmoney.com/bgcz/  （全市场 132789 条）

已核验字段与量纲（2026-09-30 实测）：

* 重大合同 ``AMOUNTS`` 为 **元** → 本模块输出 **亿元**（``/1e8``，2 位小数）；
  排序 ``DIM_RDATE``（披露日）降序；个股过滤 ``(SECURITYCODE="…")``。
* 并购重组 ``JYJE`` 为 **万元**（东财页同口径，原值输出）；排序 ``ANNOUNDATE``
  （最新公告日）降序；个股过滤 ``(SCODE="…")``；``ZRBL``（转让比例%）多为空。
* 两表均含超大文本字段（合同全文 CONTENTS / 项目介绍 PROJECTINT），必须
  **显式选列**，不能 ``columns=ALL``。
* ``ticker`` 为空则返回全市场最近记录（按各自日期列降序）。
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from .http_client import default_client

_DC_WEB = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_ZDHT_COLS = (
    "SECURITYCODE,SECURITYSHORTNAME,CONTRACTTYPENAME,CONTRACTNAME,COUNTERPARTY,"
    "COUNTERPARTYRELNAME,SIGNATORY,SIGNATORYRELNAME,AMOUNTS,DIM_RDATE"
)
_BGCZ_COLS = (
    "SCODE,SNAME,H_COMNAME,G_GOMNAME,S_COMNAME,OBJTYPE,JYJE,JD,ZRFS,"
    "SCGGRQ,ANNOUNDATE,ZRBL"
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
    """东财 datacenter-web 单页查询（显式选列 + 代理绕过 + 重试，异常降级为空）。"""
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
        print(f"[corporate_events] {report_name} failed: {last_exc}")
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


def _wan(v: Any) -> str:
    """万元数值 → 2 位小数字符串；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f:.2f}"


def _d(v: Any) -> str:
    return str(v)[:10] if v else "-"


def _clean(v: Any) -> str:
    return str(v) if v not in (None, "") else "-"


# ---------------------------------------------------------------------------
# 重大合同
# ---------------------------------------------------------------------------

def get_major_contract(ticker: str = "", page_size: int = 50) -> str:
    """重大合同明细（东财 RPTA_WEB_ZDHT_LIST，按披露日降序）。

    Args:
        ticker: 个股代码（6 位）；空则全市场。
        page_size: 返回前 N 条。

    Returns:
        Markdown 管道表（供 ``_parse_major_contract`` 解析）。
    """
    filt = f'(SECURITYCODE="{ticker.strip()}")' if ticker.strip() else ""
    rows = _rpta_get(
        "RPTA_WEB_ZDHT_LIST",
        _ZDHT_COLS,
        filter_str=filt,
        sort_columns="DIM_RDATE",
        sort_types="-1",
        page_size=page_size,
    )
    if not rows:
        scope = ticker or "全市场"
        return f"# 重大合同 | {scope} | 暂无数据\n\n⚠️ 东财 RPTA_WEB_ZDHT_LIST 无数据。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            _clean(r.get("SECURITYCODE")),
            _clean(r.get("SECURITYSHORTNAME")),
            _clean(r.get("CONTRACTTYPENAME")),
            _clean(r.get("CONTRACTNAME")),
            _clean(r.get("COUNTERPARTY")),
            _clean(r.get("COUNTERPARTYRELNAME")),
            _clean(r.get("SIGNATORY")),
            _clean(r.get("SIGNATORYRELNAME")),
            _yi(r.get("AMOUNTS")),
            _d(r.get("DIM_RDATE")),
        ]))
    return "\n".join([
        "# 重大合同",
        "# Source: 东财 datacenter RPTA_WEB_ZDHT_LIST",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 合同类型 | 合同名称 | 对手方 | 对手方关系 | 签约方 | 签约方关系 | 合同金额(亿) | 披露日期",
        *lines,
    ])


# ---------------------------------------------------------------------------
# 并购重组
# ---------------------------------------------------------------------------

def get_mna_activity(ticker: str = "", page_size: int = 50) -> str:
    """并购重组明细（东财 RPTA_WEB_BGCZMX，按最新公告日降序）。

    Args:
        ticker: 个股代码（6 位，上市公司口径）；空则全市场。
        page_size: 返回前 N 条。
    """
    filt = f'(SCODE="{ticker.strip()}")' if ticker.strip() else ""
    rows = _rpta_get(
        "RPTA_WEB_BGCZMX",
        _BGCZ_COLS,
        filter_str=filt,
        sort_columns="ANNOUNDATE",
        sort_types="-1",
        page_size=page_size,
    )
    if not rows:
        scope = ticker or "全市场"
        return f"# 并购重组 | {scope} | 暂无数据\n\n⚠️ 东财 RPTA_WEB_BGCZMX 无数据。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            _clean(r.get("SCODE")),
            _clean(r.get("SNAME")),
            _clean(r.get("H_COMNAME")),
            _clean(r.get("G_GOMNAME")),
            _clean(r.get("S_COMNAME")),
            _clean(r.get("OBJTYPE")),
            _wan(r.get("JYJE")),
            _clean(r.get("JD")),
            _clean(r.get("ZRFS")),
            _d(r.get("SCGGRQ")),
            _d(r.get("ANNOUNDATE")),
        ]))
    return "\n".join([
        "# 并购重组",
        "# Source: 东财 datacenter RPTA_WEB_BGCZMX",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 标的资产 | 标的方 | 受让方 | 标的类型 | 交易金额(万元) | 进度 | 转让方式 | 首次公告日 | 最新公告日",
        *lines,
    ])
