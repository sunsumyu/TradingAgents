"""期权龙虎榜（Phase 16.03）— 东财数据中心 ETF 期权会员榜单。

数据源（东财 datacenter-web，2026-10-01 实测核实，code=0）：
reportName 提取自 data.eastmoney.com/other/qqlhb.html（期权龙虎榜）页外链 JS：

* ``RPT_IF_BILLBOARD_TD``  期权会员榜单（163307 条）

榜单结构（2026-09-30 实测）：

* 每个交易日 × 标的（ETF 期权，如 159919 沪深300ETF嘉实 / 510050 上证50ETF华夏）
  下按 ``TRADE_TYPE`` 分榜：认购/认沽 × 交易量/持仓量（``BILLBOARD_TYPE``
  `01`=交易量、`02`=持仓量），每榜前 7~10 名会员。
* **两类榜单字段不同**：
  - 交易量榜（01）：``SELL_VOLUME``（卖出量，张）/ ``SELL_VOLUME_CHANGE`` /
    ``NET_SELL_VOLUME`` / ``SELL_VOLUME_RATIO``（小数）；
  - 持仓量榜（02）：``BUY_POSITION``（持买仓量，张）/ ``BUY_POSITION_CHANGE`` /
    ``NET_BUY_POSITION`` / ``BUY_POSITION_RATIO``（小数）。
* 引号规则沿用：日期单引号、代码/中文值双引号或单引号（``TRADE_TYPE="中文"``
  会 9201，须**单引号**）。
* 本模块把两类榜单统一为「榜单 | 排名 | 会员 | 数值 | 变动 | 净值 | 占比%」
  长表（数值列随榜单类型含义不同，列名用「数值(张)」统一），目标缺省
  159919（沪深300ETF嘉实），日期缺省取该标的最新有数据日。
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from .http_client import default_client

_DC_WEB = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_COLS = (
    "TRADE_TYPE,BILLBOARD_TYPE,TRADE_DATE,SECURITY_CODE,TARGET_NAME,"
    "MEMBER_NAME_ABBR,MEMBER_RANK,SELL_VOLUME,SELL_VOLUME_CHANGE,NET_SELL_VOLUME,"
    "SELL_VOLUME_RATIO,BUY_POSITION,BUY_POSITION_CHANGE,NET_BUY_POSITION,"
    "BUY_POSITION_RATIO"
)


def _dc_get(
    report_name: str,
    columns: str,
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
        print(f"[option_billboard] {report_name} failed: {last_exc}")
    return []


def _to_float(v: Any) -> float | None:
    try:
        if v is None or v == "":
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


def _latest_trade_date(target: str) -> str:
    """该标的最新有数据交易日（YYYY-MM-DD）。"""
    rows = _dc_get(
        "RPT_IF_BILLBOARD_TD",
        "TRADE_DATE",
        filter_str=f'(SECURITY_CODE="{target}")',
        sort_columns="TRADE_DATE",
        sort_types="-1",
        page_size=1,
    )
    return str(rows[0].get("TRADE_DATE", ""))[:10] if rows else ""


def get_option_billboard(target: str = "159919", curr_date: str = "", top_n: int = 10) -> str:
    """期权会员榜单（东财 RPT_IF_BILLBOARD_TD）。

    Args:
        target: 期权标的代码（如 ``159919`` 沪深300ETF嘉实 / ``510050`` 上证50ETF华夏）。
        curr_date: 交易日 YYYY-MM-DD；空则取该标的最新有数据日。
        top_n: 每榜单取前 N 名会员。

    Returns:
        Markdown 管道长表（供 ``_parse_option_billboard`` 解析）。
    """
    t = str(target or "").strip() or "159919"
    td = str(curr_date or "").strip()[:10] or _latest_trade_date(t)
    if not td:
        return f"# 期权龙虎榜 | {t} | 暂无数据\n\n⚠️ 东财 RPT_IF_BILLBOARD_TD 无数据。"
    rows = _dc_get(
        "RPT_IF_BILLBOARD_TD",
        _COLS,
        filter_str=f"(TRADE_DATE='{td}')(SECURITY_CODE=\"{t}\")",
        sort_columns="MEMBER_RANK",
        sort_types="1",
        page_size=200,  # 4 榜 × 10 名绰绰有余
    )
    if not rows:
        return f"# 期权龙虎榜 | {t} | {td} | 暂无数据\n\n⚠️ 东财 RPT_IF_BILLBOARD_TD 无数据。"

    _BOARD_ORDER = {"认购交易量": 0, "认沽交易量": 1, "认购持仓量": 2, "认沽持仓量": 3}
    rows.sort(key=lambda r: (_BOARD_ORDER.get(str(r.get("TRADE_TYPE", "")), 9),
                             _to_float(r.get("MEMBER_RANK")) or 99))
    lines = []
    for r in rows:
        is_pos = str(r.get("BILLBOARD_TYPE", "")) == "02"
        if is_pos:
            value = _to_float(r.get("BUY_POSITION"))
            change = _to_float(r.get("BUY_POSITION_CHANGE"))
            net = _to_float(r.get("NET_BUY_POSITION"))
            ratio = _to_float(r.get("BUY_POSITION_RATIO"))
        else:
            value = _to_float(r.get("SELL_VOLUME"))
            change = _to_float(r.get("SELL_VOLUME_CHANGE"))
            net = _to_float(r.get("NET_SELL_VOLUME"))
            ratio = _to_float(r.get("SELL_VOLUME_RATIO"))
        if value is None and change is None and net is None and ratio is None:
            continue  # 占位行（成员在、数值全空，部分标的/日期会出现）
        lines.append(" | ".join([
            str(r.get("TRADE_TYPE", "-") or "-"),
            str(r.get("MEMBER_RANK", "-") or "-"),
            str(r.get("MEMBER_NAME_ABBR", "-") or "-"),
            f"{value:.0f}" if value is not None else "-",
            f"{change:.0f}" if change is not None else "-",
            f"{net:.0f}" if net is not None else "-",
            f"{ratio * 100:.2f}" if ratio is not None else "-",
        ]))
    return "\n".join([
        f"# 期权龙虎榜 | {t} | {td}",
        "# Source: 东财 datacenter RPT_IF_BILLBOARD_TD",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "榜单 | 排名 | 会员 | 数值(张) | 变动 | 净值 | 占比%",
        *lines,
    ])
