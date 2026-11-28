"""宏观·银行货币（Phase 17.19 + 17.21）— 东财数据中心 cjsj 域。

数据源（东财数据中心·经济数据/银行货币，2026-10-03 实测核实 code=0）：

* 页面 ``https://data.eastmoney.com/cjsj/ckzbj.html``（页 JS ``cjsj/cn/ckzbj.js``）：
  ``RPT_ECONOMY_DEPOSIT_RESERVE``（存款准备金率**历次调整**，58 行），
  列 ``REPORT_DATE,PUBLISH_DATE,TRADE_DATE,INTEREST_RATE_BB,INTEREST_RATE_BA,CHANGE_RATE_B,
  INTEREST_RATE_SB,INTEREST_RATE_SA,CHANGE_RATE_S,NEXT_SH_RATE,NEXT_SZ_RATE,REMARK``。
* 页面 ``https://data.eastmoney.com/cjsj/xzxd.html``（页 JS ``cjsj/cn/xzxd.js``）：
  ``RPT_ECONOMY_RMB_LOAN``（新增人民币贷款**月度**，224 行），
  列 ``REPORT_DATE,TIME,RMB_LOAN,RMB_LOAN_SAME,RMB_LOAN_SEQUENTIAL,
  RMB_LOAN_ACCUMULATE,LOAN_ACCUMULATE_SAME``。
* 页面 ``https://data.eastmoney.com/cjsj/hbgyl.html``（页 JS ``cjsj/cn/hbgyl.js``）：
  ``RPT_ECONOMY_CURRENCY_SUPPLY``（货币供应量**月度**，224 行），
  列 ``REPORT_DATE,TIME,BASIC_CURRENCY,BASIC_CURRENCY_SAME,BASIC_CURRENCY_SEQUENTIAL,
  CURRENCY,CURRENCY_SAME,CURRENCY_SEQUENTIAL,FREE_CASH,FREE_CASH_SAME,FREE_CASH_SEQUENTIAL``。
* 页面 ``https://data.eastmoney.com/cjsj/wbck.html``（页 JS ``cjsj/cn/wbck.js``，
  Phase 17.26）：``RPT_ECONOMY_FOREX_DEPOSIT``（**本外币存款**月度，224 行），
  列 ``REPORT_DATE,TIME,BASE,BASE_SAME,BASE_SEQUENTIAL,BASE_ACCUMULATE``。
* 页面 ``https://data.eastmoney.com/cjsj/whxd.html``（页 JS ``cjsj/cn/whxd.js``，
  Phase 17.26）：``RPT_ECONOMY_FOREX_LOAN``（**外汇贷款**月度，224 行），
  列 ``REPORT_DATE,TIME,BASE,BASE_SAME,BASE_SEQUENTIAL,BASE_ACCUMULATE``。

**与既有宏观 feature 的分工：** ``macro_gdp``/``macro_cpi``/``macro_pmi``
（``macro_analysis.py``）源为 **akshare 国家统计局**；本模块源为**东财 datacenter
经济数据**（央行口径的存款准备金率调整史 + 新增人民币贷款 + 货币供应量），补齐「银行货币」
分类——既有宏观 feature 无任何货币/信贷指标。口径互补不重叠。

**量纲核验（本工单核心，2026-10-03 数值互证）：**

* 存款准备金率 ``INTEREST_RATE_BB``/``_BA``（大型金融机构调整前/后）、``CHANGE_RATE_B``
  （调整幅度）、``INTEREST_RATE_SB``/``_SA``（中小调整前/后）、``CHANGE_RATE_S``
  **已是百分数**（页 JS ``fieldfmt({fix:'%'})`` 无 zoom；2025-05-07 大型 9.5→9.0、
  中小 6.5→6.0、幅度 -0.5 与央行公告一致 ✓）。
* ``REPORT_DATE`` 为**公布日**（ISO）；``TRADE_DATE``/``PUBLISH_DATE`` 为**中文文本日期**
  （``2025年05月15日``），后端正则归一为 ``YYYY-MM-DD``（``REPORT_DATE`` 与 ``PUBLISH_DATE``
  同日，取 ``REPORT_DATE``）；``TRADE_DATE`` 为生效日。
* 新增信贷 ``RMB_LOAN``（当月新增人民币贷款）单位**亿元**（2026-08 月 552 亿元、
  2026-06 月 17650 亿元，季末冲量量级 ✓）；``RMB_LOAN_ACCUMULATE``（累计）单位**亿元**
  （2026-01~08 累计 102261 亿元 ≈ 10.2 万亿 ✓）。
* ``RMB_LOAN_SAME``（同比）/``RMB_LOAN_SEQUENTIAL``（环比）/``LOAN_ACCUMULATE_SAME``
  （累计同比）**已是百分数**（2026-08 同比 -91.17% → 上年同月 552÷(1−0.9117)=6283 亿元 ✓）。
* 货币供应量 ``BASIC_CURRENCY``（M2）/``CURRENCY``（M1）/``FREE_CASH``（M0）单位**亿元**
  （2026-08 M2 3568083.6 亿元 ≈ 356.8 万亿、M1 1157741.43 亿元 ≈ 115.8 万亿、
  M0 148311.98 亿元 ≈ 14.8 万亿，量级 ✓）；同比/环比**已是百分数**（页 JS ``fieldfmt({showcolor:true,
  fix:'%'})`` 无 zoom；M2 环比 ``0.36585309`` = 3568083.6÷3555077.24−1 = 0.3659% ✓，
  M1 ``0.2700821`` ✓，M0 ``0.07362881`` ✓）。

* （Phase 17.26）本外币存款 ``BASE``（当月新增）单位**亿元**、``BASE_ACCUMULATE``（累计 =
  存款余额）单位**亿元**（差值互证：2026-08 余额 3557702.7 − 2026-07 余额 3544902.56 =
  12800.14 = 2026-08 ``BASE`` ✓；2026-08 余额 3557702.7 亿元 ≈ 355.8 万亿 ✓）；
  ``BASE_SAME``（同比）/``BASE_SEQUENTIAL``（环比）**已是百分数**（页 JS ``fix:'%'`` 无 zoom；
  2026-08 环比 687.82697539 = 12800.14÷1624.74−1 ✓）。
* （Phase 17.26）外汇贷款 ``BASE``（当月新增）单位**亿美元**、``BASE_ACCUMULATE``（累计 =
  贷款余额）单位**亿美元**（差值互证：2026-08 余额 5602 − 2026-07 余额 5569 = 33 =
  2026-08 ``BASE`` ✓）；``BASE_SAME``/``BASE_SEQUENTIAL`` **已是百分数**（页 JS ``fix:'%'``
  无 zoom；2026-08 环比 512.5 = (33−(−8))÷8 ✓）。

**不暴露字段（严守「不确定不擅自改」）：** ``NEXT_SH_RATE``/``NEXT_SZ_RATE``（数值 0.279/0.926，
语义未核实——疑似上海/深圳银行间利率，页面未展示）、``REMARK``（央行公告全文，数千字长文本，
与 ``related_trade`` 的 ``TRADE_PROFILE`` 同理排除）、``MONTH_DATE``/``TIME``/``PUBLISH_DATE``
（展示辅助文本，与 ISO 字段重复）→ 不暴露。
"""

from __future__ import annotations

import logging
import re
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_RRR = "RPT_ECONOMY_DEPOSIT_RESERVE"
_LOAN = "RPT_ECONOMY_RMB_LOAN"
_SUPPLY = "RPT_ECONOMY_CURRENCY_SUPPLY"
_FOREX_DEPOSIT = "RPT_ECONOMY_FOREX_DEPOSIT"
_FOREX_LOAN = "RPT_ECONOMY_FOREX_LOAN"

_RRR_HEADER = (
    "公布日期 | 生效日期 | 大型-调整前(%) | 大型-调整后(%) | 大型-调整幅度(%) | "
    "中小-调整前(%) | 中小-调整后(%) | 中小-调整幅度(%)"
)
_LOAN_HEADER = (
    "月份 | 新增人民币贷款(亿元) | 同比(%) | 环比(%) | 累计(亿元) | 累计同比(%)"
)
_SUPPLY_HEADER = (
    "月份 | M2(亿元) | M2同比(%) | M2环比(%) | M1(亿元) | M1同比(%) | M1环比(%) | "
    "M0(亿元) | M0同比(%) | M0环比(%)"
)
_FOREX_DEPOSIT_HEADER = "月份 | 当月新增(亿元) | 同比(%) | 环比(%) | 存款余额(亿元)"
_FOREX_LOAN_HEADER = "月份 | 当月新增(亿美元) | 同比(%) | 环比(%) | 贷款余额(亿美元)"

_CN_DATE = re.compile(r"(\d{4})年(\d{1,2})月(\d{1,2})日")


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


def _txt(v) -> str:
    t = str(v).strip() if v not in (None, "") else ""
    return t or "-"


def _d10(v) -> str:
    s = str(v or "").strip()
    return s[:10] if s else "-"


def _cn_to_iso(v) -> str:
    """``2025年05月15日`` → ``2025-05-15``；无法解析则原样返回。"""
    s = str(v or "").strip()
    m = _CN_DATE.search(s)
    if not m:
        return s[:10] if s else "-"
    return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"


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


def get_macro_rrr(limit: int = 40) -> str:
    """存款准备金率历次调整（东财 RPT_ECONOMY_DEPOSIT_RESERVE）。

    Args:
        limit: 最多返回次数（默认 40，按公布日期降序）。
    """
    title = "# 存款准备金率"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _RRR,
            filter_str="",
            columns=(
                "REPORT_DATE,TRADE_DATE,INTEREST_RATE_BB,INTEREST_RATE_BA,CHANGE_RATE_B,"
                "INTEREST_RATE_SB,INTEREST_RATE_SA,CHANGE_RATE_S"
            ),
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro rrr failed: %s", exc)
        return "\n".join(_head(title, "存款准备金率") + ["⚠️ 存款准备金率接口不可用。"])

    lines = _head(title, "存款准备金率")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_RRR_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE")),
            _cn_to_iso(r.get("TRADE_DATE")),
            _f(r.get("INTEREST_RATE_BB")),  # 已是百分数
            _f(r.get("INTEREST_RATE_BA")),
            _f(r.get("CHANGE_RATE_B")),
            _f(r.get("INTEREST_RATE_SB")),
            _f(r.get("INTEREST_RATE_SA")),
            _f(r.get("CHANGE_RATE_S")),
        ]))
    return "\n".join(lines)


def get_macro_credit(limit: int = 36) -> str:
    """新增人民币贷款月度（东财 RPT_ECONOMY_RMB_LOAN）。

    Args:
        limit: 最多返回月数（默认 36，按月份降序）。
    """
    title = "# 新增人民币贷款"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _LOAN,
            filter_str="",
            columns=(
                "REPORT_DATE,RMB_LOAN,RMB_LOAN_SAME,RMB_LOAN_SEQUENTIAL,"
                "RMB_LOAN_ACCUMULATE,LOAN_ACCUMULATE_SAME"
            ),
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro credit failed: %s", exc)
        return "\n".join(_head(title, "新增人民币贷款") + ["⚠️ 新增信贷接口不可用。"])

    lines = _head(title, "新增人民币贷款")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_LOAN_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE"))[:7],  # YYYY-MM
            _f(r.get("RMB_LOAN"), 0),        # 亿元
            _f(r.get("RMB_LOAN_SAME")),      # 已是百分数
            _f(r.get("RMB_LOAN_SEQUENTIAL")),
            _f(r.get("RMB_LOAN_ACCUMULATE"), 0),  # 亿元
            _f(r.get("LOAN_ACCUMULATE_SAME")),
        ]))
    return "\n".join(lines)


def get_macro_supply(limit: int = 36) -> str:
    """货币供应量月度（东财 RPT_ECONOMY_CURRENCY_SUPPLY，M2/M1/M0）。

    Args:
        limit: 最多返回月数（默认 36，按月份降序）。
    """
    title = "# 货币供应量"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _SUPPLY,
            filter_str="",
            columns=(
                "REPORT_DATE,BASIC_CURRENCY,BASIC_CURRENCY_SAME,BASIC_CURRENCY_SEQUENTIAL,"
                "CURRENCY,CURRENCY_SAME,CURRENCY_SEQUENTIAL,"
                "FREE_CASH,FREE_CASH_SAME,FREE_CASH_SEQUENTIAL"
            ),
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro supply failed: %s", exc)
        return "\n".join(_head(title, "货币供应量") + ["⚠️ 货币供应量接口不可用。"])

    lines = _head(title, "货币供应量")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_SUPPLY_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE"))[:7],  # YYYY-MM
            _f(r.get("BASIC_CURRENCY"), 2),          # 亿元（M2）
            _f(r.get("BASIC_CURRENCY_SAME")),        # 已是百分数
            _f(r.get("BASIC_CURRENCY_SEQUENTIAL")),
            _f(r.get("CURRENCY"), 2),                # 亿元（M1）
            _f(r.get("CURRENCY_SAME")),
            _f(r.get("CURRENCY_SEQUENTIAL")),
            _f(r.get("FREE_CASH"), 2),               # 亿元（M0）
            _f(r.get("FREE_CASH_SAME")),
            _f(r.get("FREE_CASH_SEQUENTIAL")),
        ]))
    return "\n".join(lines)


def get_macro_forex_deposit(limit: int = 36) -> str:
    """本外币存款月度（东财 RPT_ECONOMY_FOREX_DEPOSIT，亿元）。

    ``BASE`` 为当月新增、``BASE_ACCUMULATE`` 为存款余额（差值互证）。

    Args:
        limit: 最多返回月数（默认 36，按月份降序）。
    """
    title = "# 本外币存款"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _FOREX_DEPOSIT,
            filter_str="",
            columns="REPORT_DATE,BASE,BASE_SAME,BASE_SEQUENTIAL,BASE_ACCUMULATE",
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro forex deposit failed: %s", exc)
        return "\n".join(_head(title, "本外币存款") + ["⚠️ 本外币存款接口不可用。"])

    lines = _head(title, "本外币存款")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_FOREX_DEPOSIT_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE"))[:7],   # YYYY-MM
            _f(r.get("BASE")),                # 亿元（当月新增）
            _f(r.get("BASE_SAME")),           # 已是百分数
            _f(r.get("BASE_SEQUENTIAL")),
            _f(r.get("BASE_ACCUMULATE")),     # 亿元（余额）
        ]))
    return "\n".join(lines)


def get_macro_forex_loan(limit: int = 36) -> str:
    """外汇贷款月度（东财 RPT_ECONOMY_FOREX_LOAN，亿美元）。

    ``BASE`` 为当月新增、``BASE_ACCUMULATE`` 为贷款余额（差值互证）。

    Args:
        limit: 最多返回月数（默认 36，按月份降序）。
    """
    title = "# 外汇贷款"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _FOREX_LOAN,
            filter_str="",
            columns="REPORT_DATE,BASE,BASE_SAME,BASE_SEQUENTIAL,BASE_ACCUMULATE",
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro forex loan failed: %s", exc)
        return "\n".join(_head(title, "外汇贷款") + ["⚠️ 外汇贷款接口不可用。"])

    lines = _head(title, "外汇贷款")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_FOREX_LOAN_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE"))[:7],   # YYYY-MM
            _f(r.get("BASE")),                # 亿美元（当月新增）
            _f(r.get("BASE_SAME")),           # 已是百分数
            _f(r.get("BASE_SEQUENTIAL")),
            _f(r.get("BASE_ACCUMULATE")),     # 亿美元（余额）
        ]))
    return "\n".join(lines)
