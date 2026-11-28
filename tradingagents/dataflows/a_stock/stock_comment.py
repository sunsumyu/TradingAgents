"""千股千评（Phase 17.07）— 东财数据中心 RPT_DMSK_TS_STOCKNEW。

数据源（东财数据中心·特色数据·千股千评，2026-10-02 实测核实 code=0）：

* ``https://datacenter-web.eastmoney.com/api/data/v1/get``
  ``reportName=RPT_DMSK_TS_STOCKNEW``（每日全市场 5199 只一行，单交易日快照）。

已核验字段（2026-09-30 实测，600519：综合得分 78.00 / 排名 22 / 关注指数 94.8）：

* ``SECURITY_CODE``/``SECURITY_NAME_ABBR`` 代码/简称；``TRADE_DATE`` 交易日。
* ``CLOSE_PRICE`` 最新价（元）；``CHANGE_RATE`` 涨跌幅（已是百分数）；
  ``TURNOVERRATE`` 换手率（已是百分数）；``PE_DYNAMIC`` 动态市盈率。
* ``PRIME_COST`` 主力成本（元）；``ORG_PARTICIPATE`` 机构参与度（**小数**→×100 百分数）；
  ``TOTALSCORE`` 综合得分（0~100）；``RANK`` 目前排名；``RANK_UP`` 名次上升；
  ``FOCUS`` 关注指数（0~100）。
* 列标签以 akshare ``stock_comment_em`` 同名映射为准（未在 akshare 输出中出现的
  ``SUPERDEAL_*``/``BUY_*_RATIO``/``RATIO*`` 等主力资金字段，语义未核实 → **不暴露**）。

两种模式：

* 个股模式（``ticker`` 为 6 位代码）：该股逐日评测（按交易日降序）。
* 市场模式（``ticker`` 空/哨兵）：最新交易日按 **RANK 升序**（评分最优在前）取前 ``page_size``。

日频 → TTL 默认。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_REPORT = "RPT_DMSK_TS_STOCKNEW"


def _num(v) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _fmt_pct(v, scale: float = 1.0) -> str:
    n = _num(v)
    return f"{n * scale:.2f}" if n is not None else "-"


def _fmt_num(v, dp: int = 2) -> str:
    n = _num(v)
    return f"{n:.{dp}f}" if n is not None else "-"


def _latest_trade_date() -> str:
    """最新交易日（``YYYY-MM-DD``）。"""
    try:
        r = default_client.get(
            _URL,
            params={
                "reportName": _REPORT,
                "columns": "TRADE_DATE",
                "sortColumns": "TRADE_DATE",
                "sortTypes": "-1",
                "pageNumber": 1,
                "pageSize": 1,
                "source": "WEB",
                "client": "WEB",
            },
            timeout=20,
        )
        rows = (r.json().get("result") or {}).get("data") or []
        if rows:
            return str(rows[0].get("TRADE_DATE", ""))[:10]
    except Exception as exc:  # noqa: BLE001
        logger.warning("stock comment latest date failed: %s", exc)
    return ""


def _row_line(row: dict) -> str:
    return " | ".join([
        str(row.get("SECURITY_CODE") or "-"),
        str(row.get("SECURITY_NAME_ABBR") or "-"),
        _fmt_num(row.get("CLOSE_PRICE")),
        _fmt_pct(row.get("CHANGE_RATE")),
        _fmt_pct(row.get("TURNOVERRATE")),
        _fmt_num(row.get("PE_DYNAMIC")),
        _fmt_num(row.get("PRIME_COST")),
        _fmt_pct(row.get("ORG_PARTICIPATE"), scale=100.0),
        _fmt_num(row.get("TOTALSCORE")),
        str(row.get("RANK") if row.get("RANK") is not None else "-"),
        str(row.get("RANK_UP") if row.get("RANK_UP") is not None else "-"),
        _fmt_num(row.get("FOCUS")),
    ])


_HEADER = (
    "代码 | 简称 | 最新价 | 涨跌幅 | 换手率 | 市盈率 | 主力成本 | 机构参与度 | "
    "综合得分 | 目前排名 | 上升 | 关注指数"
)


def get_stock_comment(ticker: str = "", trade_date: str = "", page_size: int = 100) -> str:
    """千股千评（个股逐日 / 市场最新日按评分升序排名）。

    Args:
        ticker: 6 位个股代码；空/哨兵 → 市场模式。
        trade_date: 交易日（``YYYY-MM-DD``）；空 → 最新交易日。
        page_size: 市场模式返回条数（按 RANK 升序取前 N）。
    """
    t = str(ticker or "").strip()
    per_stock = t.isdigit() and len(t) == 6 and not t.startswith("000000")

    params = {
        "reportName": _REPORT,
        "columns": "ALL",
        "pageNumber": 1,
        "pageSize": int(page_size) if per_stock is False else 100,
        "source": "WEB",
        "client": "WEB",
    }
    if per_stock:
        params["filter"] = f'(SECURITY_CODE="{t}")'
        params["sortColumns"] = "TRADE_DATE"
        params["sortTypes"] = "-1"
        title = f"# 千股千评 | {t}"
    else:
        rd = trade_date or _latest_trade_date()
        if not rd:
            return "# 千股千评 | 暂无数据\n\n⚠️ 无法获取最新交易日。"
        params["filter"] = f"(TRADE_DATE='{rd}')"
        params["sortColumns"] = "RANK"
        params["sortTypes"] = "1"
        title = f"# 千股千评 | {rd}"

    try:
        r = default_client.get(_URL, params=params, timeout=20)
        rows = (r.json().get("result") or {}).get("data") or []
    except Exception as exc:  # noqa: BLE001
        logger.warning("stock comment fetch failed for %s: %s", t or "(market)", exc)
        return f"{title}\n\n⚠️ 千股千评接口不可用。"

    lines = [
        title,
        "# Source: 东财 datacenter RPT_DMSK_TS_STOCKNEW",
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
