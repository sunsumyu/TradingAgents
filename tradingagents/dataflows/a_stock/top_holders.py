"""十大股东（Phase 17.37）— 东财数据中心 F10 域。

数据源（东财 datacenter F10 报表，2026-11-15 实测核实 code=0）：
``RPT_F10_EH_HOLDERS``（十大股东，茅台 882 行 = 每股每报告期每股东一行），列
``SECUCODE,SECURITY_CODE,ORG_CODE,END_DATE,HOLDER_NAME,HOLD_NUM,HOLD_NUM_RATIO,
HOLD_NUM_CHANGE,HOLDER_CODE,IS_HOLDORG,SECURITY_NAME_ABBR,HOLDER_RANK,
HOLDER_MARKET_CAP,SHARES_TYPE,TOTAL_SHARES_NUM,HOLD_RATIO_QOQ,IS_REPORT,
NEW_CHANGE_RATIO,HOLDER_STATE_NEW,HOLDER_CODE_OLD``。

**与既有 feature 的分工：** ``free_holders``（``RPT_F10_EH_FREEHOLDERS``，Phase 12.02）
为**十大流通股东**；本 feature 为**十大股东**（含限售，全部股份口径），两表互补——
茅台 2026-09-30 十大股东榜首（集团持股 54.5%）在流通股东表中不出现（限售）。其余
股东类 feature（``holder_num`` 户数 / ``holder_increase`` 增持行为）口径均不同。

**量纲核验（本工单核心，2026-11-15 数值互证，贵州茅台 2026-09-30）：**

* ``HOLD_NUM``（持股数量）单位**股**（681282935 股 = 6.81 亿股 ✓）；``HOLD_NUM_RATIO``
  （持股比例）**已是百分数**（54.5 = 54.5%；互证 681282935 ÷ 1250081601
  （``TOTAL_SHARES_NUM`` 总股本，单位股）× 100 = 54.50 ✓）。
* ``HOLDER_MARKET_CAP``（持股市值）单位**元**（857476327649.7 ≈ 8574.76 亿元；
  互证 6.81 亿股 × 收盘 ≈ 1258 元 ≈ 8574 亿 ✓）。后端**元 → 亿元**。
* ``HOLD_NUM_CHANGE``/``HOLD_RATIO_QOQ``/``NEW_CHANGE_RATIO``/``HOLDER_STATE_NEW``
  为中文变动文本（不变/新增/减少/…）；``SHARES_TYPE`` 股份类型（流通A股 等）；
  ``IS_HOLDORG``/``IS_REPORT`` 为 0/1 标记（是否机构 / 是否报告期）→ 不暴露标记，
  保留变动文本与股份类型。

**不暴露字段（严守「不确定不擅自改」）：** ``SECUCODE``/``ORG_CODE``/``HOLDER_CODE(_OLD)``/
``HOLDER_NEW``（内部编码）；``IS_HOLDORG``/``IS_REPORT``/``SECURITY_TYPE_CODE``（标记/
技术）；``TOTAL_SHARES_NUM``（总股本，仅用于互证）；``HOLD_RATIO_QOQ``/``NEW_CHANGE_RATIO``/
``HOLDER_STATE_NEW``（与 ``HOLD_NUM_CHANGE`` 语义重复的三份变动文本，取其一）。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_REPORT = "RPT_F10_EH_HOLDERS"

_HEADER = (
    "报告期 | 排名 | 股东名称 | 股份类型 | 持股数量(股) | 持股比例(%) | "
    "持股市值(亿) | 持股变动"
)


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _f(v, dp: int = 2) -> str:
    n = _num(v)
    if n is None:
        return "-"
    return f"{n:.{dp}f}"


def _i(v) -> str:
    n = _num(v)
    if n is None:
        return "-"
    return f"{int(n)}"


def _yi(v, dp: int = 2) -> str:
    """元 → 亿元。"""
    n = _num(v)
    if n is None:
        return "-"
    return f"{n / 1e8:.{dp}f}"


def _d10(v) -> str:
    s = str(v or "").strip()
    return s[:10] if s else "-"


def _secucode(code: str) -> str:
    """6 位代码 → SECUCODE（6/9 开头 SH、4/8 开头 BJ、其余 SZ）。"""
    suffix = "SH" if code.startswith(("6", "9")) else ("BJ" if code.startswith(("4", "8")) else "SZ")
    return f"{code}.{suffix}"


def _head(title: str, source: str) -> list[str]:
    return [
        title,
        f"# Source: 东财 datacenter ({source})",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]


def get_top_holders(ticker: str, end_date: str = "", limit: int = 40) -> str:
    """十大股东（东财 RPT_F10_EH_HOLDERS，按报告期降序、期内按排名升序）。

    Args:
        ticker: 6 位证券代码（必填；纯个股数据）。
        end_date: 报告期 ``YYYY-MM-DD``；缺省取**最新报告期**（当期十大）。
        limit: 最多返回行数（缺省 40；单期 10 行 × 4 期）。
    """
    code = str(ticker or "").strip().split(".")[0]
    title = f"# 十大股东 | {code}"
    if not (code.isdigit() and len(code) == 6):
        return "\n".join(_head(title, "十大股东") + ["⚠️ 需要有效的 6 位证券代码。"])
    cap = max(1, int(limit))
    target = str(end_date or "").strip()
    try:
        filter_base = f'(SECUCODE="{_secucode(code)}")'
        if not target:
            probe = default_client.get(
                _URL,
                params={
                    "reportName": _REPORT,
                    "columns": "END_DATE",
                    "filter": filter_base,
                    "pageNumber": 1,
                    "pageSize": 1,
                    "sortColumns": "END_DATE",
                    "sortTypes": "-1",
                    "source": "WEB",
                    "client": "WEB",
                },
                timeout=25,
            )
            p_rows = ((probe.json().get("result") or {}).get("data")) or []
            target = _d10(p_rows[0].get("END_DATE")) if p_rows else ""
        rows = []
        if target:
            rows = default_client.get(
                _URL,
                params={
                    "reportName": _REPORT,
                    "columns": "ALL",
                    "filter": filter_base + (f"(END_DATE='{target}')" if target else ""),
                    "pageNumber": 1,
                    "pageSize": min(500, cap),
                    "sortColumns": "END_DATE,HOLDER_RANK",
                    "sortTypes": "-1,1",
                    "source": "WEB",
                    "client": "WEB",
                },
                timeout=25,
            ).json().get("result", {}).get("data") or []
    except Exception as exc:  # noqa: BLE001
        logger.warning("top holders failed: %s", exc)
        return "\n".join(_head(title, "十大股东") + ["⚠️ 十大股东接口不可用。"])

    lines = _head(title, "十大股东")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER)
    for r0 in rows[:cap]:
        lines.append(" | ".join([
            _d10(r0.get("END_DATE")),
            _i(r0.get("HOLDER_RANK")),
            str(r0.get("HOLDER_NAME") or "-"),
            str(r0.get("SHARES_TYPE") or "-"),
            _i(r0.get("HOLD_NUM")),                # 股
            _f(r0.get("HOLD_NUM_RATIO")),          # 已是百分数
            _yi(r0.get("HOLDER_MARKET_CAP")),      # 元 → 亿元
            str(r0.get("HOLD_NUM_CHANGE") or "-"),
        ]))
    return "\n".join(lines)
