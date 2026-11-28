"""委托理财（Phase 16.02）— 东财数据中心 明细 + 年度统计。

数据源（东财 datacenter-web，2026-09-30 实测核实，全部 code=0）：
reportName 提取自 data.eastmoney.com/wtlc/ 页外链 JS（newstatic/js/wtlc/default.js）：

* ``RPTA_WEB_WTLCMX``  委托理财明细（公告级，245017 条）
* ``RPTA_WEB_WTLCTJ``  委托理财年度统计（12635 条，每股每年一行）

已核验字段与量纲（2026-09-30 实测）：

* 金额字段（``SUBMONEY`` 投入金额 / ``NDLCJE`` 年度理财金额 / ``NDLCSY`` 年度
  理财收益 / ``JLR`` 净利润 / ``JZC`` 净资产）均为 **万元**（东财页同口径，
  原值输出，不做换算）。
* 统计表 ``LCJEZB``/``LCSYZB``（理财金额/收益占比）**已是百分数**
  （实测 0.5897 = 0.5897%），不再 ×100。
* 统计表 ``YEAR`` 为数字字段，过滤须用 ``(YEAR=2025)``（不带引号）；
  ``NDLCJE`` 大量为空、按其排序空值在前，故统计默认按 ``NDLCSY``（年度理财
  收益）降序，年度缺省取**上一完整年度**。
* 明细按 ``DIM_DATE``（披露日）降序；个股过滤 ``(SCODE="…")``。
* 两表含超大文本字段（``PROJECTINT`` 项目介绍），必须**显式选列**。
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from .http_client import default_client

_DC_WEB = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_MX_COLS = (
    "SCODE,SNAME,CLIENT,SECURITYFULLNAME,SUBMONEY,INVESTPRO,SOURCEFUNDS,CPLRELA,DIM_DATE"
)
_TJ_COLS = (
    "SCODE,SNAME,YEAR,NDLCJE,NDLCSY,LCCS,JLR,JZC,HY,LCJEZB,LCSYZB"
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
        print(f"[wealth_mgmt] {report_name} failed: {last_exc}")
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


def _num2(v: Any) -> str:
    """已是百分数的数值 → 2 位小数字符串（不再 ×100）；空值 → ``-``。"""
    f = _to_float(v)
    return "-" if f is None else f"{f:.2f}"


def _d(v: Any) -> str:
    return str(v)[:10] if v else "-"


def _clean(v: Any) -> str:
    return str(v) if v not in (None, "") else "-"


def _last_full_year() -> int:
    """上一完整年度（理财统计的缺省年度）。"""
    return datetime.now().year - 1


# ---------------------------------------------------------------------------
# 委托理财明细
# ---------------------------------------------------------------------------

def get_wealth_mgmt(ticker: str = "", page_size: int = 50) -> str:
    """委托理财明细（东财 RPTA_WEB_WTLCMX，按披露日降序）。

    Args:
        ticker: 个股代码（6 位）；空则全市场。
        page_size: 返回前 N 条。

    Returns:
        Markdown 管道表（供 ``_parse_wealth_mgmt`` 解析）。
    """
    filt = f'(SCODE="{ticker.strip()}")' if ticker.strip() else ""
    rows = _rpta_get(
        "RPTA_WEB_WTLCMX",
        _MX_COLS,
        filter_str=filt,
        sort_columns="DIM_DATE",
        sort_types="-1",
        page_size=page_size,
    )
    if not rows:
        scope = ticker or "全市场"
        return f"# 委托理财明细 | {scope} | 暂无数据\n\n⚠️ 东财 RPTA_WEB_WTLCMX 无数据。"
    lines = []
    for r in rows:
        lines.append(" | ".join([
            _clean(r.get("SCODE")),
            _clean(r.get("SNAME")),
            _clean(r.get("CLIENT")),
            _clean(r.get("SECURITYFULLNAME")),
            _wan(r.get("SUBMONEY")),
            _clean(r.get("INVESTPRO")),
            _clean(r.get("SOURCEFUNDS")),
            _clean(r.get("CPLRELA")),
            _d(r.get("DIM_DATE")),
        ]))
    return "\n".join([
        "# 委托理财明细",
        "# Source: 东财 datacenter RPTA_WEB_WTLCMX",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 委托方 | 产品类型 | 投入金额(万元) | 进度 | 资金来源 | 关联关系 | 披露日期",
        *lines,
    ])


# ---------------------------------------------------------------------------
# 委托理财年度统计
# ---------------------------------------------------------------------------

def get_wealth_mgmt_stat(year: str = "", page_size: int = 50) -> str:
    """委托理财年度统计（东财 RPTA_WEB_WTLCTJ，本地按理财金额降序）。

    该报表**服务端排序无效**（空值散布在前，实测多种 sortColumns 均不生效），
    故按年度分页拉全量（每页 500，最多 4 页）后本地按 ``NDLCJE`` 降序
    （空值排最后）取前 N。

    Args:
        year: 统计年度（如 ``2025``）；空则取上一完整年度。
        page_size: 返回前 N 条。
    """
    y = str(year).strip() or str(_last_full_year())
    if not y.isdigit():
        return "# 委托理财统计 | 暂无数据\n\n⚠️ 年度参数须为数字（如 2025）。"
    rows: list[dict] = []
    page = 1
    while page <= 4:  # 单年最多 4 页（2000 条）足够
        params = {
            "reportName": "RPTA_WEB_WTLCTJ",
            "columns": _TJ_COLS,
            "pageNumber": str(page),
            "pageSize": "500",
            "sortColumns": "",
            "sortTypes": "-1",
            "filter": f"(YEAR={y})",
            "source": "WEB",
            "client": "WEB",
        }
        try:
            j = default_client.get(_DC_WEB, params=params, timeout=25).json()
            data = ((j.get("result") or {}).get("data") or []) if j.get("code") == 0 else []
        except Exception as exc:  # noqa: BLE001 — 网络异常停止翻页
            print(f"[wealth_mgmt] WTLCTJ page {page} failed: {exc}")
            data = []
        if not data:
            break
        rows.extend(data)
        if len(data) < 500:
            break
        page += 1
    if not rows:
        return f"# 委托理财统计 | {y} | 暂无数据\n\n⚠️ 东财 RPTA_WEB_WTLCTJ 该年度无数据。"

    def _rank(r: dict) -> float:
        f = _to_float(r.get("NDLCJE"))
        return f if f is not None else float("-inf")

    rows.sort(key=_rank, reverse=True)
    lines = []
    for r in rows[: max(1, page_size)]:
        lines.append(" | ".join([
            _clean(r.get("SCODE")),
            _clean(r.get("SNAME")),
            _clean(r.get("YEAR")),
            _wan(r.get("NDLCJE")),
            _wan(r.get("NDLCSY")),
            _clean(r.get("LCCS")),
            _wan(r.get("JLR")),
            _wan(r.get("JZC")),
            _num2(r.get("LCJEZB")),
            _num2(r.get("LCSYZB")),
            _clean(r.get("HY")),
        ]))
    return "\n".join([
        f"# 委托理财统计 | {y}",
        "# Source: 东财 datacenter RPTA_WEB_WTLCTJ",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "代码 | 简称 | 年度 | 理财金额(万) | 理财收益(万) | 理财次数 | 净利润(万) | 净资产(万) | 理财金额占净资产比% | 理财收益占净利润比% | 行业",
        *lines,
    ])
