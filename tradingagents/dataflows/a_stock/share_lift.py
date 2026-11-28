"""限售解禁（Phase 17.16）— 东财数据中心 xsjj 域（限售解禁 / 解禁日历）。

数据源（东财数据中心·限售解禁，2026-10-02 实测核实 code=0）：

* 页面 ``https://data.eastmoney.com/dxf/``（页 JS ``xsjj/default.js``）与
  ``https://data.eastmoney.com/dxf/detail.html``（``xsjj/detail.js``），三组报表：

  - ``RPT_LIFT_STAGE``（个股解禁明细，31617 行；列 ``SECURITY_CODE,SECURITY_NAME_ABBR,FREE_DATE,
    CURRENT_FREE_SHARES,ABLE_FREE_SHARES,LIFT_MARKET_CAP,FREE_RATIO,NEW,B20_ADJCHRATE,
    A20_ADJCHRATE,FREE_SHARES_TYPE,TOTAL_RATIO,NON_FREE_SHARES,BATCH_HOLDER_NUM``）→ 明细视图。
  - ``RPT_LIFTDAY_STA`` / ``RPT_CUSTOM_LIFT_STA_WEEK`` / ``RPT_CUSTOM_LIFT_STA_MONTH``
    （按日/周/月 × 指数的解禁日历统计，18040 / 215 / 1262 行；列 ``FREE_DATE|START_DATE|LIFT_MON,
    LIFT_ORG_NUM,LIFT_NUM,MARKET_CAP,INDEX_PRICE,CHANGE_RATE,PLAN_LIFT_NUM,PLAN_MARKET_CAP,
    INDEX_CODE,MARKET_TYPE``）→ 日历视图。
  - ``RPT_LIFT_STA``（本周期解禁汇总，3 行；``STA,LIFT_ORG_NUM,LIFT_NUM,MARKET_CAP``）→ 汇总视图。

**量纲核验（本工单核心，2026-10-02 数值互证；页 JS ``fieldfmt({zoom:4,num:2})`` = ÷1e4、表头列名）：**

* 明细 ``CURRENT_FREE_SHARES``（解禁数量）/ ``ABLE_FREE_SHARES``（实际解禁数量）单位**万股**，
  ``LIFT_MARKET_CAP``（实际解禁市值）单位**万元**——``ABLE_FREE_SHARES × NEW = LIFT_MARKET_CAP``
  （中国能建 ``254901.9607 × 2.39 = 609215.686073`` ✓；中国神华 ``45766.5903 × 47.8 =
  2187643.01634`` ✓）。即东财明细页把「股/元」先 ÷1e4 存为「万股/万元」。
* 明细 ``FREE_RATIO``（占解禁前流通市值比例）为**比值**（×100 为 %）：陕西能源 ``FREE_RATIO
  = 1.777778`` → 表头 64.00% = ``TOTAL_RATIO``？非也——实测 ``CURRENT_FREE_SHARES ÷
  FREE_SHARES × 100`` 与之吻合（陕西能源 ``240000÷375000 = 64%`` = ``TOTAL_RATIO×100``）。
  ``FREE_RATIO`` 本身即东财「占解禁前流通市值比例(%)」的**原始比值**（陕西能源展示 1.78%），
  ``TOTAL_RATIO`` 为「占总股本比」原始比值（展示 0.64%）。两者 **×100 得百分数**。
* 明细 ``B20_ADJCHRATE``（解禁前 20 日涨跌幅）/ ``A20_ADJCHRATE``（解禁后 20 日涨跌幅）
  **已是百分数**；``NEW`` 为「截至解禁日最新收盘价」单位**元**；``FREE_SHARES_TYPE`` 为限售股类型文字。
* 日历/汇总 ``LIFT_NUM`` 单位**万股**、``MARKET_CAP`` 单位**万元**（与明细同尺，汇总 ``MARKET_CAP``
  ≈ 同期明细 ``LIFT_MARKET_CAP`` 之和），``LIFT_ORG_NUM`` 为解禁股票**家数**；
  ``INDEX_PRICE`` 为对照指数点位、``CHANGE_RATE`` 为指数涨跌幅（**已是百分数**）。

**市场映射（页 JS ``pageopt.mktDic``）：** ``all``→000300 全部股票 / ``sha``→000001 沪A /
``sza``→399001 深A / ``kcb``→000688 科创板 / ``cyb``→399006 创业板 / ``bja``→999999 北交所。

**汇总周期（页 JS ``loadtable_tj``，``STA``）：** ``month``→01 月 / ``quarter``→02 季 /
``year``→03 年。

**不暴露字段（严守「不确定不擅自改」）：** ``PLAN_LIFT_NUM``/``PLAN_MARKET_CAP``（计划解禁口径，
与「实际解禁」并存，语义待核）、``CLOSE_PRICE_BEFORE``/``IS_NEW``/``LIFT_MON_SP``（页内辅助，
语义未核实）、``EUTIME``/``SECUCODE``/``TRADE_MARKET_CODE``/``SECURITY_TYPE_CODE``/
``LISTING_STATE``（技术/冗余字段）→ 不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_STAGE = "RPT_LIFT_STAGE"
_DAY = "RPT_LIFTDAY_STA"
_WEEK = "RPT_CUSTOM_LIFT_STA_WEEK"
_MONTH = "RPT_CUSTOM_LIFT_STA_MONTH"
_SUM = "RPT_LIFT_STA"

# 日历周期：key → (reportName, 日期列, 默认起止窗口(前/后))
_PERIODS: dict[str, tuple[str, str, int, int]] = {
    "day": (_DAY, "FREE_DATE", -50, 40),
    "week": (_WEEK, "START_DATE", -160, 150),
    "month": (_MONTH, "LIFT_MON", -30, 20),
}
_DEFAULT_PERIOD = "day"

# 市场映射：key → (INDEX_CODE, 显示名)
_MARKETS: dict[str, tuple[str, str]] = {
    "all": ("000300", "全部股票"),
    "sha": ("000001", "沪A"),
    "sza": ("399001", "深A"),
    "kcb": ("000688", "科创板"),
    "cyb": ("399006", "创业板"),
    "bja": ("999999", "北交所"),
}
_DEFAULT_MARKET = "all"

# 汇总周期：key → (STA, 显示名)
_CYCLES: dict[str, tuple[str, str]] = {
    "month": ("01", "月"),
    "quarter": ("02", "季"),
    "year": ("03", "年"),
}
_DEFAULT_CYCLE = "month"

_DETAIL_HEADER = (
    "代码 | 简称 | 解禁时间 | 限售股类型 | 解禁数量(万股) | 实际解禁数量(万股) | "
    "实际解禁市值(万元) | 占解禁前流通市值比例(%) | 最新收盘价(元) | 解禁前20日涨跌幅(%) | "
    "解禁后20日涨跌幅(%) | 占总股本比(%) | 批次股东数(家)"
)
_CALENDAR_HEADER = (
    "时间 | 解禁股票家数(家) | 解禁数量(万股) | 实际解禁市值(万元) | 对照指数 | 指数涨跌幅(%)"
)
_SUMMARY_HEADER = "周期 | 解禁股票家数(家) | 解禁数量(万股) | 解禁市值(万元)"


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


def get_share_lift_detail(
    start_date: str = "",
    end_date: str = "",
    code: str = "",
    market: str = "",
    page_size: int = 100,
) -> str:
    """限售解禁明细（东财 RPT_LIFT_STAGE，个股逐批次）。

    Args:
        start_date: 解禁起始 ``YYYY-MM-DD``；空 → 今日。
        end_date: 解禁截止 ``YYYY-MM-DD``；空 → 不限。
        code: 可选，单只股票代码过滤（如 ``600000``）。
        market: 可选市场过滤（sh/sz/cyb/kcb/bja，按 ``MARKET_TYPE``）。
        page_size: 最多返回批次数（默认 100，按解禁时间升序、解禁数量降序）。
    """
    title = "# 限售解禁明细"
    sd = str(start_date or "").strip()
    if not sd:
        sd = datetime.now().strftime("%Y-%m-%d")
    ed = str(end_date or "").strip()
    c = str(code or "").strip()
    mk = str(market or "").strip().lower()
    cap = max(1, int(page_size))

    filter_str = f"(FREE_DATE>='{sd}')"
    if ed:
        filter_str += f"(FREE_DATE<='{ed}')"
    if c:
        filter_str += f'(SECURITY_CODE="{c}")'
    if mk:
        filter_str += f'(MARKET_TYPE="{mk}")'
    try:
        rows = _fetch(
            _STAGE,
            filter_str=filter_str,
            columns="ALL",
            sort_col="FREE_DATE,CURRENT_FREE_SHARES",
            sort_type="1,-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("share lift detail failed: %s", exc)
        return "\n".join(_head(title, "限售解禁") + ["⚠️ 限售解禁明细接口不可用。"])

    span = f"{sd}~{ed}" if ed else f"{sd} 起"
    title = f"{title} | {span}"
    lines = _head(title, "限售解禁")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_DETAIL_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _txt(r.get("SECURITY_CODE")),
            _txt(r.get("SECURITY_NAME_ABBR")),
            _d10(r.get("FREE_DATE")),
            _txt(r.get("FREE_SHARES_TYPE")),
            _f(r.get("CURRENT_FREE_SHARES")),          # 万股
            _f(r.get("ABLE_FREE_SHARES")),             # 万股
            _f(r.get("LIFT_MARKET_CAP")),              # 万元
            _f(r.get("FREE_RATIO"), 100.0),            # 比值 → %
            _f(r.get("NEW")),                          # 元
            _f(r.get("B20_ADJCHRATE")),                # 已是百分数
            _f(r.get("A20_ADJCHRATE")),                # 已是百分数
            _f(r.get("TOTAL_RATIO"), 100.0),           # 比值 → %
            _txt(r.get("BATCH_HOLDER_NUM")),
        ]))
    return "\n".join(lines)


def get_share_lift_calendar(
    period: str = "day",
    market: str = "all",
    start_date: str = "",
    end_date: str = "",
    page_size: int = 60,
) -> str:
    """解禁日历统计（东财 RPT_LIFTDAY_STA / _WEEK / _MONTH，按日/周/月 × 指数）。

    Args:
        period: day/week/month（默认 day）。
        market: all/sha/sza/kcb/cyb/bja（默认 all → 000300）。
        start_date: 起始（日/周 ``YYYY-MM-DD``，月 ``YYYY-MM``）；空 → 页默认窗口。
        end_date: 截止；空 → 页默认窗口。
        page_size: 最多返回期数（默认 60）。
    """
    pk = str(period or "").strip().lower() or _DEFAULT_PERIOD
    report, date_col, back, fwd = _PERIODS.get(pk, _PERIODS[_DEFAULT_PERIOD])
    mk = str(market or "").strip().lower() or _DEFAULT_MARKET
    idx, mk_name = _MARKETS.get(mk, _MARKETS[_DEFAULT_MARKET])
    title = f"# 解禁日历 | {mk_name}"

    now = datetime.now()
    sd = str(start_date or "").strip()
    ed = str(end_date or "").strip()
    if not sd and not ed:
        if pk == "month":
            sd = (now + timedelta(days=back * 30)).strftime("%Y-%m")
            ed = (now + timedelta(days=fwd * 30)).strftime("%Y-%m")
        else:
            sd = (now + timedelta(days=back)).strftime("%Y-%m-%d")
            ed = (now + timedelta(days=fwd)).strftime("%Y-%m-%d")
    q = '"' if pk == "month" else "'"
    filter_str = f'(INDEX_CODE="{idx}")'
    if sd:
        filter_str += f"({date_col}>={q}{sd}{q})"
    if ed:
        filter_str += f"({date_col}<={q}{ed}{q})"
    cap = max(1, int(page_size))
    try:
        rows = _fetch(
            report,
            filter_str=filter_str,
            columns="ALL",
            sort_col=date_col,
            sort_type="1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("share lift calendar failed: %s", exc)
        return "\n".join(_head(title, "解禁日历") + ["⚠️ 解禁日历接口不可用。"])

    title = f"{title} | {pk}"
    lines = _head(title, "解禁日历")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_CALENDAR_HEADER)
    for r in rows:
        if pk == "month":
            when = _txt(r.get("LIFT_MON"))
        elif pk == "week":
            when = f"{_d10(r.get('START_DATE'))}~{_d10(r.get('END_DATE'))}"
        else:
            when = _d10(r.get("FREE_DATE"))
        lines.append(" | ".join([
            when,
            _txt(r.get("LIFT_ORG_NUM")),
            _f(r.get("LIFT_NUM")),          # 万股
            _f(r.get("MARKET_CAP")),        # 万元
            _f(r.get("INDEX_PRICE")),
            _f(r.get("CHANGE_RATE")),       # 已是百分数
        ]))
    return "\n".join(lines)


def get_share_lift_summary(cycle: str = "month") -> str:
    """本周期解禁汇总（东财 RPT_LIFT_STA，月/季/年）。

    Args:
        cycle: month/quarter/year（默认 month）。
    """
    ck = str(cycle or "").strip().lower() or _DEFAULT_CYCLE
    sta, name = _CYCLES.get(ck, _CYCLES[_DEFAULT_CYCLE])
    title = f"# 解禁统计 | {name}"
    try:
        rows = _fetch(
            _SUM,
            filter_str=f'(STA="{sta}")',
            columns="STA,LIFT_ORG_NUM,LIFT_NUM,MARKET_CAP",
            sort_col="LIFT_NUM",
            sort_type="-1",
            cap=1,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("share lift summary failed: %s", exc)
        return "\n".join(_head(title, "解禁统计") + ["⚠️ 解禁统计接口不可用。"])

    lines = _head(title, "解禁统计")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_SUMMARY_HEADER)
    for r in rows:
        lines.append(" | ".join([
            name,
            _txt(r.get("LIFT_ORG_NUM")),
            _f(r.get("LIFT_NUM")),      # 万股
            _f(r.get("MARKET_CAP")),    # 万元
        ]))
    return "\n".join(lines)
