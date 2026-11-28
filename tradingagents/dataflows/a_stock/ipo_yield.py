"""打新收益率排行（Phase 17.18）— 东财数据中心 新股/打新收益率。

数据源（东财数据中心·新股/打新收益率，2026-10-03 实测核实 code=0）：

* 页面 ``https://data.eastmoney.com/xg/xg/dxsyl.html``（页 JS ``xg/dxsyl.js``），报表
  ``RPTA_APP_IPOAPPLY``（新股申购全量表，5639 行，170+ 字段；页 JS 只取
  ``columns="ALL"`` + ``filter=((APPLY_DATE>'2010-01-01')(|@APPLY_DATE="NULL"))
  ((LISTING_DATE>'2010-01-01')(|@LISTING_DATE="NULL"))``，按 ``LISTING_DATE,SECURITY_CODE``
  排序），展示列：发行价 / 最新价 / 网上 / 网下 / 总发行数量(万股) / 开盘溢价(%) /
  首日涨幅(%) / 打新收益(%) / 上市日期 / 发行中签率(%)。
  本模块取**已上市**子集（``LISTING_DATE`` 区间过滤），未上市的（``NEWEST_PRICE`` 空、
  无首日行情）无收益率意义。

**与既有 IPO feature 的分工：** ``ipo_declaration``/``ipo_listing``（``ipo_center.py``）源为
**akshare 同花顺/巨潮**（发行/上市预告）；本模块源为**东财 datacenter ``RPTA_APP_IPOAPPLY``**
（已上市新股的打新收益率排行，含中签率/开盘溢价/首日涨幅/打新收益率），口径互补不重叠。

**量纲核验（本工单核心，2026-10-03 数值互证）：**

* ``ISSUE_PRICE``（发行价）/ ``LATELY_PRICE``（最新价；``NEWEST_PRICE`` 恒空 → 页面「最新价」
  实为 ``LATELY_PRICE``）单位**元**。
* ``LD_OPEN_PREMIUM``（开盘溢价）**已是百分数**，且 ``(OPEN_PRICE ÷ ISSUE_PRICE − 1) × 100``
  逐位一致（力勤资源 ``65 ÷ 21.23 = 206.1705`` ✓；安达 ``21 ÷ 7.55 = 178.1457`` ✓；
  鸿富诚 ``600 ÷ 76.86 = 680.6401`` ✓；百瑞吉/凯达/世纪数码 ✓）。
* ``LD_CLOSE_CHANGE``（首日涨幅）**已是百分数**，且 ``(CLOSE_PRICE ÷ ISSUE_PRICE − 1) × 100``
  逐位一致（``CLOSE_PRICE`` 为**首日收盘价**：百瑞吉 ``72.35 ÷ 16.77 = 331.4252`` ✓；
  凯达 ``29 ÷ 4.26 = 580.7512`` ✓；世纪数码 ``132 ÷ 15.67 = 742.374`` ✓；中塑 ``433 ÷ 55.28
  = 683.2851`` ✓；沈鼓 ``20.8 ÷ 4.39 = 373.8041`` ✓；腾信 ``64.3 ÷ 35.78 = 79.7093`` ✓）。
* ``IPO_YIELD``（打新收益率）**已是百分数**，且 ``(AVERAGE_PRICE ÷ ISSUE_PRICE − 1) × 100``
  逐位一致（``AVERAGE_PRICE`` 为**最新成交均价**：中塑 ``175.4929 ÷ 55.28 = 217.4618`` ✓；
  沈鼓 ``27.5738 ÷ 4.39 = 528.1048`` ✓）。
* ``ONLINE_ISSUE_LWR``（网上中签率）/ ``OFFLINE_VAP_RATIO``（网下配售比例）**已是百分数**
  （力勤 0.0370754599 → 0.0371%，A 股网上中签率典型量级）。
* ``TOTAL_ISSUE_NUM``（总发行数量）单位**万股**（鸿富诚 1873.0606 万股 = 1860 万股网上 +
  网下，与 ``ONLINE_ISSUE_NUM=6555500`` 股 ≈ 35% 吻合）。

**不暴露字段（严守「不确定不擅自改」）：** ``ONLINE_ISSUE_RATIO``（与 ``ONLINE_ISSUE_LWR``
重复：宇特/安达两者逐位相同）、``PER_SHARES_INCOME``/``PROFIT``/``NETFLOWIN``/``FREEZE_FUND``
（口径未核实）、``PREDICT_*`` 系列（预测价/预测 PE，上市后无意义）、``PAGE_PREDICT_*``、
``SECUCODE``/``TRADE_MARKET_CODE``/``BOARD_CODE``/``ORG_CODE``/``SECURITY_TYPE_CODE``/
``EUTIME`` 等技术冗余字段、其余 150+ 未核实字段 → 不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_REPORT = "RPTA_APP_IPOAPPLY"

# 排序口径：key → (sortColumns, sortTypes, 显示名)
_ORDERS: dict[str, tuple[str, str, str]] = {
    "date": ("LISTING_DATE,SECURITY_CODE", "-1,1", "按上市日"),
    "yield": ("IPO_YIELD", "-1", "收益率排行"),
}
_DEFAULT_ORDER = "date"

_HEADER = (
    "代码 | 简称 | 发行价(元) | 最新价(元) | 网上中签率(%) | 网下中签率(%) | "
    "总发行数量(万股) | 开盘溢价(%) | 首日涨幅(%) | 打新收益率(%) | 上市日期"
)


def _d10(v) -> str:
    s = str(v or "").strip()
    return s[:10] if s else "-"


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _f(v, scale: float = 1.0, dp: int = 2) -> str:
    n = _num(v)
    if n is None:
        return "-"
    return f"{n * scale:.{dp}f}"


def _txt(v) -> str:
    t = str(v).strip() if v not in (None, "") else ""
    return t or "-"


def _fetch(
    report: str,
    *,
    filter_str: str,
    columns: str,
    sort_col: str,
    sort_type: str,
    cap: int,
) -> list[dict]:
    """自动翻页拉取（服务端 500/页上限），最多 ``cap`` 行。"""
    rows: list[dict] = []
    per_page = min(500, max(1, cap))
    page = 1
    while len(rows) < cap:
        params = {
            "reportName": report,
            "columns": columns,
            "filter": filter_str,
            "pageNumber": page,
            "pageSize": per_page,
            "sortColumns": sort_col,
            "sortTypes": sort_type,
            "source": "WEB",
            "client": "WEB",
        }
        r = default_client.get(_URL, params=params, timeout=25)
        batch = ((r.json().get("result") or {}).get("data")) or []
        if not batch:
            break
        rows.extend(batch)
        if len(batch) < per_page:
            break
        page += 1
    return rows[:cap]


def _head(title: str, source: str) -> list[str]:
    return [
        title,
        f"# Source: 东财 datacenter ({source})",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]


def get_ipo_yield(
    order: str = "date", start_date: str = "", end_date: str = "", page_size: int = 100
) -> str:
    """打新收益率排行（东财 RPTA_APP_IPOAPPLY，已上市新股）。

    Args:
        order: date（按上市日降序，缺省）/ yield（打新收益率降序）。
        start_date: 上市起始 ``YYYY-MM-DD``；空 → 近 365 天。
        end_date: 上市截止 ``YYYY-MM-DD``；空 → 不限。
        page_size: 最多返回只数（默认 100）。
    """
    key = str(order or "").strip() or _DEFAULT_ORDER
    sort_col, sort_type, name = _ORDERS.get(key, _ORDERS[_DEFAULT_ORDER])
    title = f"# 打新收益率 | {name}"
    sd = str(start_date or "").strip()
    if not sd:
        sd = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
    ed = str(end_date or "").strip()
    cap = max(1, int(page_size))

    filter_str = f"(LISTING_DATE>='{sd}')"
    if ed:
        filter_str += f"(LISTING_DATE<='{ed}')"
    try:
        rows = _fetch(
            _REPORT,
            filter_str=filter_str,
            columns=(
                "SECURITY_CODE,SECURITY_NAME_ABBR,ISSUE_PRICE,LATELY_PRICE,"
                "ONLINE_ISSUE_LWR,OFFLINE_VAP_RATIO,TOTAL_ISSUE_NUM,"
                "LD_OPEN_PREMIUM,LD_CLOSE_CHANGE,IPO_YIELD,LISTING_DATE"
            ),
            sort_col=sort_col,
            sort_type=sort_type,
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("ipo yield failed for %s: %s", key, exc)
        return "\n".join(_head(title, "打新收益率") + ["⚠️ 打新收益率接口不可用。"])

    span = f"{sd}~{ed}" if ed else f"{sd} 起"
    title = f"{title} | {span}"
    lines = _head(title, "打新收益率")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _txt(r.get("SECURITY_CODE")),
            _txt(r.get("SECURITY_NAME_ABBR")),
            _f(r.get("ISSUE_PRICE")),              # 元
            _f(r.get("LATELY_PRICE")),             # 元
            _f(r.get("ONLINE_ISSUE_LWR"), 1, 4),   # 已是百分数
            _f(r.get("OFFLINE_VAP_RATIO"), 1, 4),  # 已是百分数
            _f(r.get("TOTAL_ISSUE_NUM")),          # 万股
            _f(r.get("LD_OPEN_PREMIUM")),          # 已是百分数
            _f(r.get("LD_CLOSE_CHANGE")),          # 已是百分数
            _f(r.get("IPO_YIELD")),                # 已是百分数
            _d10(r.get("LISTING_DATE")),
        ]))
    return "\n".join(lines)
