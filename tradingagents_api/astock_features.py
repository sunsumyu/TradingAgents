"""A-stock feature center (Phase 5, ticket 5.01).

Thin adapter over the "sleeping" deep modules in
``tradingagents.dataflows.a_stock``: those functions are battle-tested
against Eastmoney/THS/Sina rate limits but return **markdown text** built
for LLM agents. This module exposes them to the GUI through a single
dispatch table so the API surface stays one URL wide.

Envelope contract (see spec docs/specs/2026-08-26-phase5-astock-data-center.md):

    AstockFeatureResponse {
        feature, ticker, date,
        data: dict   # feature-specific structured payload (parser output)
        raw_md: str  # verbatim markdown from the backend function
    }

Ticket 5.01 ships the skeleton + dispatch table with every feature wired
through the generic passthrough parser; per-feature structured parsers and
Pydantic payloads land in tickets 5.02+.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Callable

from pydantic import BaseModel, Field

from tradingagents.cache import get_cache, register_feature_ttl

logger = logging.getLogger(__name__)


def _box_table_to_markdown(text: str) -> str:
    """Convert box-drawing tables to standard markdown tables.

    Handles: │ U+2502 (box-drawing vertical), ｜ U+FF5C (fullwidth vertical),
    ┌┬┐├┼┤└┴┘─ (box-drawing borders).
    """
    import re

    lines = text.split("\n")
    result: list[str] = []
    in_table = False

    for line in lines:
        # Check for any box-drawing or fullwidth vertical line chars
        has_vline = bool(re.search(r"[│｜|]", line))
        has_border = bool(re.search(r"[┌┬┐├┼┤└┴┘─]", line))

        # Pure border line (only box-drawing chars) → skip
        if has_border and not has_vline:
            stripped = re.sub(r"[─┌┬┐├┼┤└┴┘│｜\s]", "", line)
            if not stripped.strip():
                continue

        # Data line with vertical separators → convert
        if has_vline:
            cells = re.split(r"[│｜]", line)
            cleaned = [c.strip() for c in cells if c.strip()]
            if cleaned:
                row_str = " | ".join(cleaned)
                if not in_table or (result and result[-1] != row_str):
                    result.append(row_str)
                    in_table = True
                continue

        in_table = False
        result.append(line)

    return "\n".join(result)


class AstockFeatureRequest(BaseModel):
    """Request for one named feature of the A-stock data center."""

    feature: str = Field(description="Feature name, see FEATURE_TABLE")
    ticker: str = Field(
        description=(
            "6-digit A-share code. Market-wide features (northbound_flow, "
            "hot_stocks) still require it for the envelope but ignore it."
        )
    )
    date: str = Field(description="Anchor date YYYY-MM-DD")
    params: dict[str, Any] = Field(
        default_factory=dict,
        description="Feature-specific passthrough params (days, top_n, freq, ...)",
    )


class AstockFeatureResponse(BaseModel):
    """Unified envelope for all features."""

    feature: str
    ticker: str
    date: str
    data: dict[str, Any] = Field(default_factory=dict)
    raw_md: str = Field(default="")


# ── Structured payload models (tickets 5.02+) ──────────────────────────────


class PriceLevelChip(BaseModel):
    """One price bin of the chip distribution."""

    price: float = Field(description="Bin midpoint price")
    ratio: float = Field(description="Share of chips at this level, percent")
    is_peak: bool = Field(default=False, description="True for the densest bin")


class ChipDistributionData(BaseModel):
    """Structured output of ``chip_distribution`` (ticket 5.02)."""

    price_levels: list[PriceLevelChip] = Field(default_factory=list)
    current_price: float | None = None
    profit_ratio: float | None = Field(
        default=None, description="Percent of chips below current price (获利盘)"
    )
    avg_cost: float | None = None
    peak_price: float | None = None


class DragonTigerSeat(BaseModel):
    """One seat (broker branch or institution) on the dragon tiger board."""

    name: str = Field(description="Seat name (营业部 or 机构专用)")
    side: str = Field(description="'buy' or 'sell'")
    buy_wan: float = Field(default=0, description="买入金额(万)")
    sell_wan: float = Field(default=0, description="卖出金额(万)")
    net_wan: float = Field(default=0, description="净额(万)")
    is_institution: bool = Field(default=False, description="True if '机构专用'")


class DragonTigerAppearance(BaseModel):
    """One LHB appearance record."""

    date: str = Field(description="Trade date YYYY-MM-DD")
    reason: str = Field(description="上榜原因")
    net_buy_wan: float = Field(default=0, description="当日净买入(万)")
    turnover_rate: float | None = Field(default=None, description="换手率 %")


class DragonTigerData(BaseModel):
    """Structured output of ``dragon_tiger`` (ticket 5.03)."""

    appearances: list[DragonTigerAppearance] = Field(default_factory=list)
    buy_seats: list[DragonTigerSeat] = Field(default_factory=list)
    sell_seats: list[DragonTigerSeat] = Field(default_factory=list)
    inst_buy_wan: float | None = None
    inst_sell_wan: float | None = None


class NorthboundDay(BaseModel):
    """One day of northbound flow (close snapshot)."""

    date: str
    hgt: float = Field(description="沪股通净流入(亿)")
    sgt: float = Field(description="深股通净流入(亿)")


class NorthboundData(BaseModel):
    """Structured output of ``northbound_flow`` (ticket 5.04)."""

    hgt_net_inflow: float | None = Field(default=None, description="沪股通当日净流入(亿)")
    sgt_net_inflow: float | None = Field(default=None, description="深股通当日净流入(亿)")
    history: list[NorthboundDay] = Field(default_factory=list)
    notice: str | None = Field(default=None, description="数据质量提示（如数据源冻结值）")


class ConceptBlockItem(BaseModel):
    """One concept/industry/region block a stock belongs to."""

    name: str
    category: str = Field(description="'行业' | '概念' | '地域' ...")
    change_pct: float | None = Field(default=None, description="板块当日涨跌幅 %")
    note: str | None = Field(default=None, description="e.g. 申万一级 / 申万二级")


class ConceptBlocksData(BaseModel):
    """Structured output of ``concept_blocks`` (ticket 5.05)."""

    blocks: list[ConceptBlockItem] = Field(default_factory=list)
    concepts: list[str] = Field(default_factory=list, description="'概念' 分类下的标签名")


class ProfitForecastYear(BaseModel):
    """One fiscal year of consensus EPS forecast."""

    year: str
    mean_eps: float | None = None
    min_eps: float | None = None
    max_eps: float | None = None
    analysts: int | None = None


class ProfitForecastData(BaseModel):
    """Structured output of ``profit_forecast`` (ticket 5.05)."""

    years: list[ProfitForecastYear] = Field(default_factory=list)
    current_price: float | None = None
    pe_ttm: float | None = None
    forward_pe: float | None = None
    peg: float | None = None


class LockupBatch(BaseModel):
    """One lockup expiry record."""

    date: str = Field(description="解禁日期 YYYY-MM-DD")
    shares_type: str = Field(default="", description="解禁类型")
    quantity: float | None = Field(default=None, description="解禁数量(股)")
    ratio: float | None = Field(default=None, description="占总股本比例")


class LockupExpiryData(BaseModel):
    """Structured output of ``lockup_expiry`` (ticket 5.06)."""

    batches: list[LockupBatch] = Field(default_factory=list)
    future_batches: list[LockupBatch] = Field(default_factory=list)
    has_future: bool = Field(default=False, description="未来90天是否有待解禁")


class HotStockItem(BaseModel):
    """One hot stock entry."""

    ticker: str
    name: str
    change_pct: float | None = None
    turnover_rate: float | None = None
    volume_wan: float | None = Field(default=None, description="成交额(万)")
    net_flow_wan: float | None = Field(default=None, description="大单净量(万)")
    topics: str = Field(default="", description="题材标签(+/)")


class HotStocksData(BaseModel):
    """Structured output of ``hot_stocks`` (ticket 5.06)."""

    items: list[HotStockItem] = Field(default_factory=list)
    total: int = 0


def _passthrough_parser(md: str, ticker: str, date: str, params: dict[str, Any]) -> dict[str, Any]:
    """Default parser: no structured fields yet, markdown only.

    Tickets 5.03+ replace entries in FEATURE_TABLE with real parsers;
    until then the GUI renders ``raw_md`` directly.
    """
    return {}


def _parse_financial_csv(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """Parse CSV-formatted financial report from raw_md.

    The raw_md from ``sina_finance`` looks like::

        # Balance Sheet for 600519 (A-stock, quarterly)
        # Data source: sina direct HTTP
        # Data retrieved on: 2026-08-26 14:30:00
        报告日,资产合计,负债合计,股东权益合计,...
        2026-06-30,312456789.00,123456789.00,...
        2026-03-31,305000000.00,120000000.00,...

    Returns::

        {
            "periods": ["2026-06-30", "2026-03-31", ...],
            "columns": ["资产合计", "负债合计", ...],
            "items": {"资产合计": [312456789.0, ...], ...}
        }
    """
    if not md or not md.strip():
        return {"periods": [], "columns": [], "items": {}}

    lines = md.strip().splitlines()
    header_idx = -1
    for i, line in enumerate(lines):
        if "报告日" in line and not line.startswith("#"):
            header_idx = i
            break

    if header_idx < 0:
        return {"periods": [], "columns": [], "items": {}}

    cols = [c.strip().strip('"') for c in lines[header_idx].split(",")]
    if not cols or cols[0] != "报告日":
        return {"periods": [], "columns": [], "items": {}}

    data_cols = cols[1:]
    periods: list[str] = []
    items: dict[str, list[float | None]] = {c: [] for c in data_cols}

    for line in lines[header_idx + 1 :]:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip().strip('"') for p in line.split(",")]
        if len(parts) < 2:
            continue
        periods.append(parts[0])
        for j, col in enumerate(data_cols):
            val_str = parts[j + 1] if j + 1 < len(parts) else ""
            try:
                items[col].append(float(val_str) if val_str else None)
            except (ValueError, TypeError):
                items[col].append(None)

    return {"periods": periods, "columns": data_cols, "items": items}


def _parse_industry_comparison(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """Parse industry comparison markdown into structured rankings.

    Expected format (from eastmoney.py)::

        # 行业横向对比 | 600519 | 2026-08-26
        ## 全行业表现 (东财 30 个行业)
        排名 | 行业 | 涨跌幅 | 上涨 | 下跌 | 领涨股
          1. 白酒 | +1.23% | 12 | 3 | 贵州茅台
          2. 食品饮料 | +0.85% | 18 | 5 | 伊利股份

    Returns::

        {"rankings": [{rank, name, change_pct, up_count, down_count, leader}, ...]}
    """
    import re

    if not md or not md.strip():
        return {"rankings": []}

    rankings: list[dict[str, Any]] = []
    for line in md.splitlines():
        line = line.strip()
        # Match lines like "  1. 白酒 | +1.23% | 12 | 3 | 贵州茅台"
        m = re.match(
            r"^\s*(\d+)\.\s*(.+?)\s*\|\s*([+-]?[\d.]+)%\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(.+)$",
            line,
        )
        if not m:
            continue
        try:
            change_pct = float(m.group(3))
        except (ValueError, TypeError):
            change_pct = None
        try:
            up_count = int(m.group(4))
        except (ValueError, TypeError):
            up_count = None
        try:
            down_count = int(m.group(5))
        except (ValueError, TypeError):
            down_count = None
        rankings.append({
            "rank": int(m.group(1)),
            "name": m.group(2).strip(),
            "change_pct": change_pct,
            "up_count": up_count,
            "down_count": down_count,
            "leader": m.group(6).strip(),
        })

    return {"rankings": rankings}


def _parse_insider_transactions(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """Parse insider transactions (mootdx F10 shareholder research) markdown.

    Mootdx returns free-form text. We extract sections delimited by
    ``【N.标题】`` patterns and preserve the raw text as fallback.

    Returns::

        {"sections": [{title, content}, ...], "raw_text": str}
    """
    import re

    if not md or not md.strip():
        return {"sections": [], "raw_text": ""}

    raw_text = _box_table_to_markdown(md)
    sections: list[dict[str, str]] = []

    # Split on 【N.标题】 or 【标题】 patterns
    parts = re.split(r"(?=【[^】]+】)", md)
    for part in parts:
        part = part.strip()
        if not part:
            continue
        title_match = re.match(r"【([^】]+)】\s*", part)
        if title_match:
            title = title_match.group(1).strip()
            content = part[title_match.end():].strip()
            if content:
                sections.append({"title": title, "content": _box_table_to_markdown(content)})

    return {"sections": sections, "raw_text": raw_text}


def _parse_chip_distribution(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """Parse ``get_chip_distribution`` markdown into ChipDistributionData.

    Line formats handled (see a_stock.get_chip_distribution):
      当前价: 71.90 / 筹码峰值价: 74.66 / 平均成本: 75.17 / 获利盘比例: 9.2%
      "     70.90 |   2.7% | █████[ ◄ 峰值]"   (bin rows)

    Failure text ("筹码分布查询失败: ...") parses to an empty payload and
    lets raw_md carry the error to the panel.
    """
    import re

    out: dict[str, Any] = {"price_levels": []}
    levels: list[PriceLevelChip] = []

    def _f(text: str) -> float:
        return float(text.replace(",", ""))

    try:
        for line in md.splitlines():
            line = line.strip()
            m = re.match(r"^当前价:\s*([\d,.]+)", line)
            if m:
                out["current_price"] = _f(m.group(1))
                continue
            m = re.match(r"^筹码峰值价:\s*([\d,.]+)", line)
            if m:
                out["peak_price"] = _f(m.group(1))
                continue
            m = re.match(r"^平均成本:\s*([\d,.]+)", line)
            if m:
                out["avg_cost"] = _f(m.group(1))
                continue
            m = re.match(r"^获利盘比例:\s*([\d,.]+)%", line)
            if m:
                out["profit_ratio"] = _f(m.group(1))
                continue
            # Bin row: "<price> | <pct>% | <bars>[ ◄ 峰值]"
            m = re.match(r"^([\d,.]+)\s*\|\s*([\d,.]+)%\s*\|", line)
            if m:
                levels.append(
                    PriceLevelChip(
                        price=_f(m.group(1)),
                        ratio=_f(m.group(2)),
                        is_peak="◄ 峰值" in line,
                    )
                )
    except Exception as exc:  # never break the endpoint on parser drift
        logger.warning("chip parser failed for %s: %s", ticker, exc)
        return {"price_levels": []}

    out["price_levels"] = [lvl.model_dump() for lvl in levels]
    return out


def _parse_dragon_tiger(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """Parse ``get_dragon_tiger_board`` markdown into DragonTigerData.

    Handles three sections:
      1. 上榜记录 table: date | reason | net_buy(万) | turnover%
      2. 买入/卖出席位 TOP5: name | buy(万) | sell(万) | net(万)
      3. 机构动向 line: 机构买入 X 万 | 卖出 Y 万 | 净额 Z 万

    Empty-response text ("近{days}日未上龙虎榜") returns empty lists.
    """
    import re

    appearances: list[DragonTigerAppearance] = []
    buy_seats: list[DragonTigerSeat] = []
    sell_seats: list[DragonTigerSeat] = []
    inst_buy: float | None = None
    inst_sell: float | None = None

    def _f(text: str) -> float:
        try:
            return float(text.replace(",", "").replace("%", ""))
        except (ValueError, TypeError):
            return 0.0

    try:
        section = None  # 'appearances' | 'buy_seats' | 'sell_seats'
        for line in md.splitlines():
            stripped = line.strip()

            # Section headers
            if stripped.startswith("## 上榜记录"):
                section = "appearances"
                continue
            if stripped.startswith("## 最近上榜席位明细"):
                section = None  # will be set by ### headers below
                continue
            if stripped.startswith("### 买入席位"):
                section = "buy_seats"
                continue
            if stripped.startswith("### 卖出席位"):
                section = "sell_seats"
                continue
            if stripped.startswith("## 机构动向"):
                section = "inst"
                continue
            if stripped.startswith("## ") or stripped.startswith("# "):
                section = None
                continue

            # Skip header/separator rows
            if stripped.startswith("日期 |") or stripped.startswith("营业部"):
                continue
            if stripped.startswith("---") or not stripped:
                continue

            # 机构动向 line: "机构买入 3385 万 | 卖出 8805 万 | 净额 -5420 万"
            if section == "inst":
                m = re.match(r"机构买入\s*([\d,.]+)\s*万\s*\|\s*卖出\s*([\d,.]+)\s*万", stripped)
                if m:
                    inst_buy = _f(m.group(1))
                    inst_sell = _f(m.group(2))
                continue

            # Appearance rows: "  2026-08-26 | 日换手率达到20%的前5只证券 | -2566 | 35.33%"
            if section == "appearances":
                parts = [p.strip() for p in stripped.split("|")]
                if len(parts) >= 4:
                    appearances.append(
                        DragonTigerAppearance(
                            date=parts[0],
                            reason=parts[1],
                            net_buy_wan=_f(parts[2]),
                            turnover_rate=_f(parts[3]) if parts[3] else None,
                        )
                    )
                continue

            # Seat rows: "  国新证券... | 4015 | 0 | 4015"
            if section in ("buy_seats", "sell_seats"):
                parts = [p.strip() for p in stripped.split("|")]
                if len(parts) >= 4:
                    name = parts[0]
                    is_inst = "机构专用" in name
                    seats = buy_seats if section == "buy_seats" else sell_seats
                    seats.append(
                        DragonTigerSeat(
                            name=name,
                            side="buy" if section == "buy_seats" else "sell",
                            buy_wan=_f(parts[1]),
                            sell_wan=_f(parts[2]),
                            net_wan=_f(parts[3]),
                            is_institution=is_inst,
                        )
                    )
                continue

    except Exception as exc:
        logger.warning("dragon tiger parser failed for %s: %s", ticker, exc)

    return {
        "appearances": [a.model_dump() for a in appearances],
        "buy_seats": [s.model_dump() for s in buy_seats],
        "sell_seats": [s.model_dump() for s in sell_seats],
        "inst_buy_wan": inst_buy,
        "inst_sell_wan": inst_sell,
    }


def _parse_northbound(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """Parse ``get_northbound_flow`` markdown into NorthboundData.

    Handles:
      "Close: HGT(沪股通)=-9.28亿 SGT(深股通)=379.75亿 Total=370.47亿"
      History rows: "  2026-08-19: HGT=-9.28 SGT=379.75 Total=370.47"

    SGT may be "N/A" during trading hours; treated as None upstream but the
    close line always carries both values when present.
    """
    import re

    hgt_close: float | None = None
    sgt_close: float | None = None
    history: list[NorthboundDay] = []

    def _f(text: str) -> float | None:
        try:
            return float(text.replace(",", ""))
        except (ValueError, TypeError):
            return None

    try:
        for line in md.splitlines():
            stripped = line.strip()

            m = re.match(
                r"^Close:\s*HGT(?:\(沪股通\))?\s*=\s*(-?[\d,.]+)亿\s*"
                r"SGT(?:\(深股通\))?\s*=\s*(-?[\d,.NA]+)亿",
                stripped,
            )
            if m:
                hgt_close = _f(m.group(1))
                sgt_close = _f(m.group(2).replace("N/A", ""))
                continue

            # History row format 1: "2026-08-19: HGT=-9.28 SGT=379.75 Total=370.47"
            m = re.match(
                r"^(\d{4}-\d{2}-\d{2}):\s*HGT\s*=\s*(-?[\d,.]+)\s+SGT\s*=\s*(-?[\d,.]+)",
                stripped,
            )
            if m:
                h, s = _f(m.group(2)), _f(m.group(3))
                if h is not None and s is not None:
                    history.append(NorthboundDay(date=m.group(1), hgt=h, sgt=s))
                continue

            # History row format 2 (pipe-delimited): "2026-08-19 | -9.28 | 379.75 | 370.47"
            if "|" in stripped:
                parts = [p.strip() for p in stripped.split("|")]
                if len(parts) >= 3:
                    m_date = re.match(r"^(\d{4}-\d{2}-\d{2})$", parts[0])
                    if m_date:
                        h, s = _f(parts[1]), _f(parts[2])
                        if h is not None and s is not None:
                            history.append(NorthboundDay(date=m_date.group(1), hgt=h, sgt=s))
                            continue

    except Exception as exc:
        logger.warning("northbound parser failed: %s", exc)

    # Frozen-source detection: 同花顺 hsgtApi stopped publishing real northbound
    # net-buy figures after the 2024-08 disclosure rule change and now returns
    # the same snapshot for every day. Flag it so the panel can warn instead of
    # rendering N identical bars as if they were real daily flows.
    notice: str | None = None
    if len(history) >= 3 and len({(d.hgt, d.sgt) for d in history}) == 1:
        notice = (
            "数据源已停止更新北向净买额（2024-08 披露规则调整），当前返回冻结残留值"
            "（历史各日数值完全相同），以下数据仅供参考；口径为全市场沪深股通，非个股数据"
        )

    return {
        "hgt_net_inflow": hgt_close,
        "sgt_net_inflow": sgt_close,
        "history": [d.model_dump() for d in history],
        "notice": notice,
    }


def _parse_concept_blocks(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """Parse ``get_concept_blocks`` markdown into ConceptBlocksData.

    Formats:
      "## 行业" / "## 概念" / "## 地域"  → category headers
      "  食品饮料 (申万一级): -0.03%"   → item with note + change
      "Concept tags: a / b / c"        → concept tag summary
    """
    import re

    blocks: list[ConceptBlockItem] = []
    concepts: list[str] = []
    category = ""

    try:
        for line in md.splitlines():
            stripped = line.strip()

            m = re.match(r"^##\s+(.+)$", stripped)
            if m and not stripped.startswith("###"):
                category = m.group(1).strip()
                continue

            m = re.match(r"^Concept tags:\s*(.+)$", stripped)
            if m:
                concepts = [t.strip() for t in m.group(1).split("/") if t.strip()]
                continue

            if not category or stripped.startswith("#") or ":" not in stripped and "|" not in stripped:
                if not category or not re.match(r"^.+\s*[(:].*[:：]", stripped):
                    # fallthrough attempt below handles "name (note): x%"
                    pass

            # Item line: "<name>[ (<note>)]: <change>%"
            m = re.match(r"^(.+?)(?:\s*\(([^)]+)\))?\s*[:：]\s*([+-]?[\d,.]+)%$", stripped)
            if m and category:
                blocks.append(
                    ConceptBlockItem(
                        name=m.group(1).strip(),
                        category=category,
                        change_pct=float(m.group(3).replace(",", "")),
                        note=m.group(2),
                    )
                )

    except Exception as exc:
        logger.warning("concept blocks parser failed for %s: %s", ticker, exc)

    if not concepts:
        concepts = [b.name for b in blocks if b.category == "概念"]

    return {
        "blocks": [b.model_dump() for b in blocks],
        "concepts": concepts,
    }


def _parse_profit_forecast(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """Parse ``get_profit_forecast`` markdown into ProfitForecastData.

    Formats:
      "FY2026.0: EPS=67.88 (range 64.78~77.85), analysts=49"
      "Current: price=1302.8, PE(TTM)=20.0"
      "Forward PE (FY2026.0): 19.2x"
      "PEG: 3.30 (CAGR=6%)"
    """
    import re

    years: list[ProfitForecastYear] = []
    price = pe_ttm = fwd_pe = peg = None

    def _f(text: str) -> float | None:
        try:
            return float(text.replace(",", ""))
        except (ValueError, TypeError):
            return None

    try:
        for line in md.splitlines():
            stripped = line.strip()

            m = re.match(
                r"^FY(\d{4}(?:\.0)?):\s*EPS\s*=\s*(-?[\d,.]+)"
                r"(?:\s*\(range\s*(-?[\d,.]+)~(-?[\d,.]+)\))?"
                r"(?:,\s*analysts\s*=\s*(\d+))?",
                stripped,
            )
            if m:
                years.append(
                    ProfitForecastYear(
                        year=m.group(1).removesuffix(".0"),
                        mean_eps=_f(m.group(2)),
                        min_eps=_f(m.group(3)) if m.group(3) else None,
                        max_eps=_f(m.group(4)) if m.group(4) else None,
                        analysts=int(m.group(5)) if m.group(5) else None,
                    )
                )
                continue

            m = re.match(r"^Current:\s*price\s*=\s*(-?[\d,.]+),?\s*PE\(TTM\)\s*=\s*(-?[\d,.]+)", stripped)
            if m:
                price = _f(m.group(1))
                pe_ttm = _f(m.group(2))
                continue

            m = re.match(r"^Forward PE\s*\(FY[\w.]+\):\s*([\d,.]+)x", stripped)
            if m:
                fwd_pe = _f(m.group(1))
                continue

            m = re.match(r"^PEG:\s*([\d,.]+)", stripped)
            if m:
                peg = _f(m.group(1))
                continue

    except Exception as exc:
        logger.warning("profit forecast parser failed for %s: %s", ticker, exc)

    return {
        "years": [y.model_dump() for y in years],
        "current_price": price,
        "pe_ttm": pe_ttm,
        "forward_pe": fwd_pe,
        "peg": peg,
    }


def _parse_lockup_expiry(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """Parse lockup expiry markdown into LockupExpiryData.

    Line formats:
      2019-06-19 |  |  | 0.090636670532
    """
    import re

    def _f(text: str) -> float | None:
        try:
            return float(text.replace(",", "").strip())
        except (ValueError, TypeError):
            return None

    batches: list[dict[str, Any]] = []
    future_batches: list[dict[str, Any]] = []
    has_future = False
    section = "history"

    for line in md.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if "未来" in stripped and "待解禁" in stripped:
            has_future = "无" not in stripped
            section = "future"
            continue
        # table row: date | type | quantity | ratio
        m = re.match(r"^\s*(\d{4}-\d{2}-\d{2})\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*([\d.]+)", stripped)
        if m:
            entry = {
                "date": m.group(1),
                "shares_type": m.group(2).strip(),
                "quantity": _f(m.group(3)) if m.group(3).strip() else None,
                "ratio": _f(m.group(4)),
            }
            if section == "future":
                future_batches.append(entry)
            else:
                batches.append(entry)

    return {
        "batches": batches,
        "future_batches": future_batches,
        "has_future": has_future,
    }


def _parse_hot_stocks(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """Parse hot_stocks markdown into HotStocksData.

    Supports two formats:
    1. Single-line (legacy):
       002084 海鸥住工: +10.115% 换手0.52% 成交额1593 大单净量0.35 | 控制权拟变更+装配式厨卫+越南制造
    2. Multi-line (同花顺 format):
       ## 深圳华强 (000062)
         Reason: 半年报增长+华为昇腾+存储芯片
         涨幅: 10.004%
         换手: 5.83%
         成交额: 147246
         DDE净量: 1.56
    """
    import re

    def _f(text: str) -> float | None:
        try:
            return float(text.replace(",", "").strip())
        except (ValueError, TypeError):
            return None

    items: list[dict[str, Any]] = []
    total = 0

    # Try multi-line format first (同花顺 style)
    # Split by ## headers to identify stock blocks
    blocks = re.split(r"(?=^## )", md, flags=re.MULTILINE)

    for block in blocks:
        block = block.strip()
        if not block:
            continue

        # Check if this is a stock block (starts with ## and contains stock code)
        header_match = re.match(r"^##\s+(.+?)\s*\((\d{6})\)", block)
        if not header_match:
            # Try extracting total from header
            m = re.match(r"#\s*Total:\s*(\d+)", block)
            if m:
                total = int(m.group(1))
            continue

        name = header_match.group(1)
        code = header_match.group(2)

        # Extract fields from the block
        change_pct = None
        turnover_rate = None
        volume_wan = None
        net_flow_wan = None
        topics = ""

        # Extract Reason (topics)
        reason_match = re.search(r"Reason:\s*(.+)", block)
        if reason_match:
            topics = reason_match.group(1).strip()

        # Extract 涨幅
        zhangfu_match = re.search(r"涨幅:\s*([\d.]+)%?", block)
        if zhangfu_match:
            change_pct = _f(zhangfu_match.group(1))

        # Extract 换手
        huanshou_match = re.search(r"换手:\s*([\d.]+)%?", block)
        if huanshou_match:
            turnover_rate = _f(huanshou_match.group(1))

        # Extract 成交额
        chengjiao_match = re.search(r"成交额:\s*([\d,.]+)", block)
        if chengjiao_match:
            volume_wan = _f(chengjiao_match.group(1))

        # Extract DDE净量
        dde_match = re.search(r"DDE净量:\s*([\d.]+)", block)
        if dde_match:
            net_flow_wan = _f(dde_match.group(1))

        items.append({
            "ticker": code,
            "name": name,
            "change_pct": change_pct,
            "turnover_rate": turnover_rate,
            "volume_wan": volume_wan,
            "net_flow_wan": net_flow_wan,
            "topics": topics,
        })

    # If multi-line format didn't match, try single-line format (legacy)
    if not items:
        for line in md.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                # extract total from header
                m = re.match(r"#\s*Total:\s*(\d+)", stripped)
                if m:
                    total = int(m.group(1))
                continue

            m = re.match(
                r"(\d{6})\s+(.+?):\s+"
                r"([+-]?[\d.]+)%\s+"
                r"换手([\d.]+)%\s+"
                r"成交额([\d.]+)\s+"
                r"大单净量([\d.]+)"
                r"(?:\s*\|\s*(.+))?",
                stripped,
            )
            if m:
                topics = (m.group(7) or "").strip()
                items.append({
                    "ticker": m.group(1),
                    "name": m.group(2),
                    "change_pct": _f(m.group(3)),
                    "turnover_rate": _f(m.group(4)),
                    "volume_wan": _f(m.group(5)),
                    "net_flow_wan": _f(m.group(6)),
                    "topics": topics,
                })

    return {"items": items, "total": total or len(items)}


def _md_table_rows(md: str) -> tuple[list[str], list[list[str]]]:
    """Extract the first pipe-delimited table from markdown text.

    The Phase 9 backend functions emit a header line then one data row per
    record, each "a | b | c" (optionally indented; the unindented rows likewise
    start with an integer index). Returns ``(headers, rows)``; either may be
    empty when the markdown carries no table (e.g. the "无数据" branch).

    A line is treated as a table row when it contains ``|`` and has the same
    field count as the first such line.
    """
    if not md or not md.strip():
        return [], []

    headers: list[str] = []
    rows: list[list[str]] = []
    width = 0

    for raw in md.splitlines():
        if raw.lstrip().startswith("#"):
            continue
        line = raw.strip()
        if "|" not in line:
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if not headers:
            headers, width = parts, len(parts)
            continue
        if len(parts) != width:
            continue
        # Skip a markdown separator row (--- | ---).
        if all(set(p) <= {"-", ":", " "} and p for p in parts):
            continue
        rows.append(parts)

    return headers, rows


def _cell(values: list[str], idx: int) -> str:
    return values[idx] if 0 <= idx < len(values) else ""


def _title_segment(md: str) -> str:
    """``# 标题 | 段2 | 段3`` → 最后一段管道文本（如 ``近一月``）；无管道 → 空。"""
    first = md.strip().splitlines()[0] if md.strip() else ""
    if "|" not in first:
        return ""
    return first.split("|")[-1].strip()


def _num(text: str) -> float | None:
    """Parse a numeric cell, tolerating %, commas and 万/亿 suffixes."""
    if text is None:
        return None
    t = str(text).strip().replace(",", "").replace("%", "")
    if not t or t in {"-", "--", "—", "N/A", "nan", "None"}:
        return None
    try:
        return float(t)
    except (ValueError, TypeError):
        return None


def _parse_block_trade_detail(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """个股大宗交易明细 → structured rows.

    Backend emits: 序号 | 证券代码 | 证券简称 | 成交价 | 收盘价 | 溢折价率(%) |
    成交额(万) | 成交量(万) | 买方营业部 | 卖方营业部
    """
    _, rows = _md_table_rows(md)
    items = [
        {
            "index": _num(_cell(r, 0)),
            "code": _cell(r, 1),
            "name": _cell(r, 2),
            "price": _num(_cell(r, 3)),
            "close": _num(_cell(r, 4)),
            "premium_pct": _num(_cell(r, 5)),
            "amount_wan": _num(_cell(r, 6)),
            "volume_wan": _num(_cell(r, 7)),
            "buyer": _cell(r, 8),
            "seller": _cell(r, 9),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_block_trade_industry(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """大宗交易活跃股统计 → 序号 | 代码 | 简称 | 最新价 | 涨跌幅(%) |
    最近上榜日 | 上榜次数 | 溢价次数 | 折价次数 | 总成交额(万) | 折溢率(%)."""
    _, rows = _md_table_rows(md)
    items = [
        {
            "index": _num(_cell(r, 0)),
            "code": _cell(r, 1),
            "name": _cell(r, 2),
            "price": _num(_cell(r, 3)),
            "change_pct": _num(_cell(r, 4)),
            "last_date": _cell(r, 5),
            "times": _num(_cell(r, 6)),
            "premium_times": _num(_cell(r, 7)),
            "discount_times": _num(_cell(r, 8)),
            "amount_wan": _num(_cell(r, 9)),
            "premium_pct": _num(_cell(r, 10)),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_block_trade_market_stat(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """大盘大宗交易统计 → 日期 | 溢折价率(%) | 成交金额(万) | 成交次数."""
    _, rows = _md_table_rows(md)
    items = [
        {
            "date": _cell(r, 0),
            "premium_pct": _num(_cell(r, 1)),
            "amount_wan": _num(_cell(r, 2)),
            "count": _num(_cell(r, 3)),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_dividend_bonus(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """分红送转方案明细.

    序号 | 证券代码 | 证券简称 | 送股 | 转股 | 送转总数 | 派息(元) | 收益 |
    净资产 | 公积金 | 未分配利润 | 预案公告日 | 股权登记日 | 除权除息日 | 方案进度
    """
    _, rows = _md_table_rows(md)
    items = [
        {
            "index": _num(_cell(r, 0)),
            "code": _cell(r, 1),
            "name": _cell(r, 2),
            "bonus_share": _num(_cell(r, 3)),
            "transfer_share": _num(_cell(r, 4)),
            "total_share": _num(_cell(r, 5)),
            "dividend_yuan": _num(_cell(r, 6)),
            "eps": _num(_cell(r, 7)),
            "net_asset": _num(_cell(r, 8)),
            "reserve": _num(_cell(r, 9)),
            "retained": _num(_cell(r, 10)),
            "plan_date": _cell(r, 11),
            "record_date": _cell(r, 12),
            "ex_date": _cell(r, 13),
            "status": _cell(r, 14),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_earnings_forecast(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """业绩预告 → 序号 | 证券代码 | 证券简称 | 报告期 | 预告类型 | 预告内容 | 预告日期."""
    _, rows = _md_table_rows(md)
    items = [
        {
            "index": _num(_cell(r, 0)),
            "code": _cell(r, 1),
            "name": _cell(r, 2),
            "report_period": _cell(r, 3),
            "forecast_type": _cell(r, 4),
            "content": _cell(r, 5),
            "forecast_date": _cell(r, 6),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_earnings_express(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """业绩快报 — same shape as 业绩预告 (see earnings_forecast.py)."""
    return _parse_earnings_forecast(md, ticker, date, params)


def _parse_analyst_rating(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """分析师评级（东财盈利预测报表）.

    序号 | 证券代码 | 证券简称 | 研报数 | 综合评级 | 买入 | 增持 | 中性 | 减持 |
    卖出 | {年度}预测EPS ...
    """
    _, rows = _md_table_rows(md)
    items = [
        {
            "index": _num(_cell(r, 0)),
            "code": _cell(r, 1),
            "name": _cell(r, 2),
            "report_count": _num(_cell(r, 3)),
            "overall_rating": _cell(r, 4),
            "buy": _num(_cell(r, 5)),
            "overweight": _num(_cell(r, 6)),
            "neutral": _num(_cell(r, 7)),
            "underweight": _num(_cell(r, 8)),
            "sell": _num(_cell(r, 9)),
            "eps_t": _num(_cell(r, 10)),
            "eps_t1": _num(_cell(r, 11)),
            "eps_t2": _num(_cell(r, 12)),
            "eps_t3": _num(_cell(r, 13)),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_board_fund_flow(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """行业/概念板块资金流（Phase 12.01，东财 datacenter 报表）.

    表头: 板块 | 涨跌幅% | 主力净流入(亿) | 主力净占比% | 超大单(亿) |
    大单(亿) | 中单(亿) | 小单(亿) | 领涨股
    """
    _, rows = _md_table_rows(md)
    items = [
        {
            "board_name": _cell(r, 0),
            "change_pct": _num(_cell(r, 1)),
            "net_inflow_yi": _num(_cell(r, 2)),
            "net_inflow_pct": _num(_cell(r, 3)),
            "super_deal_yi": _num(_cell(r, 4)),
            "big_deal_yi": _num(_cell(r, 5)),
            "mid_deal_yi": _num(_cell(r, 6)),
            "small_deal_yi": _num(_cell(r, 7)),
            "lead_stock": _cell(r, 8),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_holder_num(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """股东户数历史披露（Phase 12.02 / 2026-09-28 换源 RPT_HOLDERNUM_DET，历史各期）.

    表头: 报告期 | 股东户数 | 较上期增减 | 环比增幅% | 公告日期
    """
    _, rows = _md_table_rows(md)
    items = [
        {
            "end_date": _cell(r, 0),
            "holder_num": _num(_cell(r, 1)),
            "holder_num_change": _num(_cell(r, 2)),
            "holder_num_ratio": _num(_cell(r, 3)),
            "hold_notice_date": _cell(r, 4),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_free_holders(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """十大流通股东（Phase 12.02，RPT_F10_EH_FREEHOLDERS）.

    表头: 报告期 | 排名 | 股东名称 | 持股数量(万股) | 占流通股比%
    """
    _, rows = _md_table_rows(md)
    items = [
        {
            "end_date": _cell(r, 0),
            "holder_rank": _num(_cell(r, 1)),
            "holder_name": _cell(r, 2),
            "hold_num_wan": _num(_cell(r, 3)),
            "free_ratio": _num(_cell(r, 4)),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_holder_increase(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """股东增减持（Phase 12.02，RPT_SHARE_HOLDER_INCREASE）.

    表头: 公告日 | 股东名称 | 方向 | 变动股数(万股) | 变动后持股比例%
    """
    _, rows = _md_table_rows(md)
    items = [
        {
            "notice_date": _cell(r, 0),
            "holder_name": _cell(r, 1),
            "direction": _cell(r, 2),
            "change_num_wan": _num(_cell(r, 3)),
            "hold_ratio": _num(_cell(r, 4)),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_pledge_market(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """市场质押统计（Phase 12.03，RPT_CSDC_STATISTICS）.

    表头: 日期 | 质押公司数 | 质押股数(亿股) | 质押市值(亿元) | 沪深300指数 | 沪深300涨跌幅%
    """
    _, rows = _md_table_rows(md)
    items = [
        {
            "trade_date": _cell(r, 0),
            "pledge_co_num": _num(_cell(r, 1)),
            "pledged_shares_yi": _num(_cell(r, 2)),
            "pledge_mv_yi": _num(_cell(r, 3)),
            "csi300_index": _num(_cell(r, 4)),
            "csi300_chg": _num(_cell(r, 5)),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_pledge_industry(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """行业质押统计（Phase 12.03，RPT_CSDC_INDUSTRY_STATISTICS）.

    表头: 行业 | 平均质押比例% | 质押市值(亿元) | 质押股数(亿股)
    """
    _, rows = _md_table_rows(md)
    items = [
        {
            "industry": _cell(r, 0),
            "avg_pledge_ratio": _num(_cell(r, 1)),
            "pledge_mv_yi": _num(_cell(r, 2)),
            "pledged_shares_yi": _num(_cell(r, 3)),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_pledge_stock(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """个股质押（Phase 12.03，RPT_CSDC_LIST_NEWEST，个股/榜单双模式）.

    表头: 日期 | 代码 | 简称 | 行业 | 质押比例% | 质押笔数 | 质押市值(亿元)
    """
    _, rows = _md_table_rows(md)
    items = [
        {
            "trade_date": _cell(r, 0),
            "code": _cell(r, 1),
            "name": _cell(r, 2),
            "industry": _cell(r, 3),
            "pledge_ratio": _num(_cell(r, 4)),
            "pledge_deal_num": _num(_cell(r, 5)),
            "pledge_mv_yi": _num(_cell(r, 6)),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_buyback(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """股票回购（Phase 12.03，RPTA_WEB_GPHG）.

    表头: 公告日 | 代码 | 简称 | 回购金额(万元) | 回购数量(万股) |
    回购最低价 | 回购最高价 | 市价 | 涨跌幅%
    """
    _, rows = _md_table_rows(md)
    items = [
        {
            "notice_date": _cell(r, 0),
            "code": _cell(r, 1),
            "name": _cell(r, 2),
            "amount_wan": _num(_cell(r, 3)),
            "shares_wan": _num(_cell(r, 4)),
            "price_low": _num(_cell(r, 5)),
            "price_high": _num(_cell(r, 6)),
            "price": _num(_cell(r, 7)),
            "change_pct": _num(_cell(r, 8)),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_convert_bond_list(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """可转债列表（Phase 12.06，RPT_BOND_CB_LIST）.

    表头: 转债代码 | 转债简称 | 市场 | 正股代码 | 正股简称 | 评级 |
    规模(亿元) | 转股价 | 最新价 | 申购日 | 上市日 | 到期日
    """
    _, rows = _md_table_rows(md)
    items = [
        {
            "bond_code": _cell(r, 0),
            "bond_name": _cell(r, 1),
            "market": _cell(r, 2),
            "stock_code": _cell(r, 3),
            "stock_name": _cell(r, 4),
            "rating": _cell(r, 5),
            "issue_scale_yi": _num(_cell(r, 6)),
            "convert_price": _num(_cell(r, 7)),
            "bond_price": _num(_cell(r, 8)),
            "public_start_date": _cell(r, 9),
            "listing_date": _cell(r, 10),
            "expire_date": _cell(r, 11),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _extract_report_date(md: str, fallback: str = "") -> str:
    """从 ``# 标题 | YYYY-MM-DD`` 头部提取报告期/锚定日期。"""
    import re

    # 允许标题中日期前出现多段管道字段（如 "# 期权龙虎榜 | 159919 | 2026-09-30"）
    m = re.search(r"#\s*(?:[^|\n]*\|)+\s*(\d{4}-\d{2}-\d{2})", md)
    return m.group(1) if m else fallback


def _extract_year(md: str) -> str:
    """从 ``# 标题 | YYYY`` 头部提取统计年度。"""
    import re

    first = md.strip().splitlines()[0] if md.strip() else ""
    m = re.search(r"\|\s*(\d{4})\s*$", first)
    return m.group(1) if m else ""



def _parse_goodwill_market(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """A股商誉市场概况（Phase 15.01，东财 RPT_GOODWILL_MARKETSTATISTICS）.

    表头: 报告期 | 商誉(亿) | 商誉减值(亿) | 净资产(亿) | 商誉占净资产比例% |
    商誉减值占净资产比例% | 净利润规模(亿) | 商誉减值占净利润比例%
    金额字段为亿元，比例字段为百分数。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        rd = _clean_cell(_cell(r, 0))
        if not rd or rd == "-" or rd == "报告期":
            continue
        items.append({
            "report_date": rd,
            "goodwill_yi": _num(_cell(r, 1)),
            "goodwill_change_yi": _num(_cell(r, 2)),
            "net_assets_yi": _num(_cell(r, 3)),
            "goodwill_ratio_pct": _num(_cell(r, 4)),
            "impairment_ratio_pct": _num(_cell(r, 5)),
            "net_profit_yi": _num(_cell(r, 6)),
            "impairment_profit_ratio_pct": _num(_cell(r, 7)),
        })
    return {"items": items, "total": len(items)}


def _parse_goodwill_industry(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """行业商誉（Phase 15.01，东财 RPT_GOODWILL_INDUSTATISTICS）.

    表头: 行业 | 公司家数 | 商誉(亿) | 净资产(亿) | 商誉占净资产比例% | 净利润(亿)
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        name = _clean_cell(_cell(r, 0))
        if not name or name == "-" or name == "行业":
            continue
        items.append({
            "industry": name,
            "company_count": _num(_cell(r, 1)),
            "goodwill_yi": _num(_cell(r, 2)),
            "net_assets_yi": _num(_cell(r, 3)),
            "goodwill_ratio_pct": _num(_cell(r, 4)),
            "net_profit_yi": _num(_cell(r, 5)),
        })
    return {
        "items": items,
        "report_date": _extract_report_date(md, date),
        "total": len(items),
    }


def _parse_goodwill_stock(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """个股商誉明细（Phase 15.01，东财 RPT_GOODWILL_STOCKDETAILS）.

    表头: 代码 | 简称 | 市场 | 商誉(亿) | 上年商誉(亿) | 商誉占净资产比例% |
    净利润(亿) | 净利润同比% | 公告日期
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "market": _clean_cell(_cell(r, 2)),
            "goodwill_yi": _num(_cell(r, 3)),
            "goodwill_prev_yi": _num(_cell(r, 4)),
            "goodwill_ratio_pct": _num(_cell(r, 5)),
            "net_profit_yi": _num(_cell(r, 6)),
            "net_profit_yoy_pct": _num(_cell(r, 7)),
            "notice_date": _cell(r, 8),
        })
    return {
        "items": items,
        "report_date": _extract_report_date(md, date),
        "total": len(items),
    }


def _parse_goodwill_predict(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """商誉减值预期明细（Phase 15.01，东财 RPT_GOODWILL_STOCKPREDICT）.

    表头: 代码 | 简称 | 行业 | 预告类型 | 预计净利润下限(亿) | 预计净利润上限(亿) |
    业绩变动下限% | 业绩变动上限% | 最新商誉(亿) | 公告日期
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "industry": _clean_cell(_cell(r, 2)),
            "predict_type": _clean_cell(_cell(r, 3)),
            "netprofit_lower_yi": _num(_cell(r, 4)),
            "netprofit_upper_yi": _num(_cell(r, 5)),
            "change_lower_pct": _num(_cell(r, 6)),
            "change_upper_pct": _num(_cell(r, 7)),
            "newest_goodwill_yi": _num(_cell(r, 8)),
            "notice_date": _cell(r, 9),
        })
    return {
        "items": items,
        "report_date": _extract_report_date(md, date),
        "total": len(items),
    }


def _parse_shareholder_meeting(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """股东大会（Phase 15.01，东财 RPT_GENERALMEETING_DETAIL）.

    表头: 代码 | 简称 | 会议名称 | 类型 | 股权登记日 | 现场会日 | 网络投票起 |
    网络投票止 | 公告日期 | 状态
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "meeting_title": _clean_cell(_cell(r, 2)),
            "meeting_type": _clean_cell(_cell(r, 3)),
            "equity_record_date": _cell(r, 4),
            "onsite_date": _cell(r, 5),
            "web_start_date": _cell(r, 6),
            "web_end_date": _cell(r, 7),
            "notice_date": _cell(r, 8),
            "state": _clean_cell(_cell(r, 9)),
        })
    return {"items": items, "total": len(items)}


def _parse_seo_detail(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """增发明细（Phase 15.02，东财 RPT_SEO_DETAIL）.

    表头: 代码 | 简称 | 类型 | 发行数量(万股) | 发行价(元) | 募资总额(亿) |
    募资净额(亿) | 发行方式 | 发行日期 | 上市日期
    金额为亿元，股数为万股。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "seo_type": _clean_cell(_cell(r, 2)),
            "issue_num_wan": _num(_cell(r, 3)),
            "issue_price": _num(_cell(r, 4)),
            "total_raise_yi": _num(_cell(r, 5)),
            "net_raise_yi": _num(_cell(r, 6)),
            "issue_way": _clean_cell(_cell(r, 7)),
            "issue_date": _cell(r, 8),
            "listing_date": _cell(r, 9),
        })
    return {"items": items, "total": len(items)}


def _parse_rights_issue(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """配股明细（Phase 15.02，东财 RPT_IPO_ALLOTMENT）.

    表头: 代码 | 简称 | 配股代码 | 配股比例(每10股) | 配股价(元) | 配股数量(万股) |
    募资总额(亿) | 募资净额(亿) | 股权登记日 | 缴款起 | 缴款止 | 上市日 | 除权日
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "correcode": _clean_cell(_cell(r, 2)),
            "placing_ratio": _num(_cell(r, 3)),
            "issue_price": _num(_cell(r, 4)),
            "issue_num_wan": _num(_cell(r, 5)),
            "total_raise_yi": _num(_cell(r, 6)),
            "net_raise_yi": _num(_cell(r, 7)),
            "equity_record_date": _cell(r, 8),
            "pay_start_date": _cell(r, 9),
            "pay_end_date": _cell(r, 10),
            "listing_date": _cell(r, 11),
            "ex_dividend_date": _cell(r, 12),
        })
    return {"items": items, "total": len(items)}


def _parse_valuation_analysis(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """个股估值分析时序（Phase 15.02，东财 RPT_VALUEANALYSIS_DET）.

    表头: 日期 | 收盘价 | 涨跌幅% | 总市值(亿) | 流通市值(亿) | 总股本(亿股) |
    流通股本(亿股) | PE(TTM) | PE(静) | PB(MRQ) | PCF(TTM) | PS(TTM) | PEG
    市值为亿元，股本为亿股，涨跌幅为百分数，估值为原值。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        td = _clean_cell(_cell(r, 0))
        if not td or td == "-" or td == "日期":
            continue
        items.append({
            "trade_date": td,
            "close_price": _num(_cell(r, 1)),
            "change_pct": _num(_cell(r, 2)),
            "total_mktcap_yi": _num(_cell(r, 3)),
            "float_mktcap_yi": _num(_cell(r, 4)),
            "total_shares_yi": _num(_cell(r, 5)),
            "float_shares_yi": _num(_cell(r, 6)),
            "pe_ttm": _num(_cell(r, 7)),
            "pe_lar": _num(_cell(r, 8)),
            "pb_mrq": _num(_cell(r, 9)),
            "pcf_ttm": _num(_cell(r, 10)),
            "ps_ttm": _num(_cell(r, 11)),
            "peg": _num(_cell(r, 12)),
        })
    return {"items": items, "total": len(items)}


def _parse_executive_hold(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """高管持股变动（Phase 15.02，东财 RPT_EXECUTIVE_HOLD_DETAILS）.

    表头: 代码 | 简称 | 变动日期 | 姓名 | 职务 | 关系 | 变动股数(万股) |
    均价(元) | 变动金额(万元) | 变动比例% | 变动后持股(万股) | 变动原因
    股数为万股，金额为万元，变动比例为百分数。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "change_date": _cell(r, 2),
            "person_name": _clean_cell(_cell(r, 3)),
            "position_name": _clean_cell(_cell(r, 4)),
            "relation": _clean_cell(_cell(r, 5)),
            "change_shares_wan": _num(_cell(r, 6)),
            "avg_price": _num(_cell(r, 7)),
            "change_amount_wan": _num(_cell(r, 8)),
            "change_ratio_pct": _num(_cell(r, 9)),
            "hold_after_wan": _num(_cell(r, 10)),
            "change_reason": _clean_cell(_cell(r, 11)),
        })
    return {"items": items, "total": len(items)}


def _parse_insider_chart(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """重要股东增减持（Phase 15.03 收口，交易所 SSE/SZSE/BSE 汇总）.

    表头: 公告日期 | 证券代码 | 证券简称 | 变动人 | 职务 | 变动方向 |
    变动股数 | 成交均价 | 变动后持股 | 变动原因（列名归一后 10 列）
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        notice = _clean_cell(_cell(r, 0))
        if not notice or notice == "-" or notice == "公告日期":
            continue
        items.append({
            "notice_date": notice,
            "code": _clean_cell(_cell(r, 1)),
            "name": _clean_cell(_cell(r, 2)),
            "person": _clean_cell(_cell(r, 3)),
            "position": _clean_cell(_cell(r, 4)),
            "direction": _clean_cell(_cell(r, 5)),
            "change_shares": _num(_cell(r, 6)),
            "avg_price": _num(_cell(r, 7)),
            "hold_after": _num(_cell(r, 8)),
            "reason": _clean_cell(_cell(r, 9)),
        })
    return {"items": items, "total": len(items)}


def _parse_macro_overview(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """宏观总览（Phase 15.03 收口）— 四项最新读数速览.

    表头: 指标 | 最新值 | 期间（GDP累计/GDP同比/CPI最新读数/企业景气指数）
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        metric = _clean_cell(_cell(r, 0))
        if not metric or metric == "-" or metric == "指标":
            continue
        items.append({
            "metric": metric,
            "value": _num(_cell(r, 1)),
            "period": _cell(r, 2),
        })
    return {"items": items, "total": len(items)}


def _parse_stock_info_panel(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """个股信息聚合面板（Phase 15.03 收口）— 四节解析.

    财务摘要（指标|数值(亿)|同比%） / 股东变动（股东|变动数量|交易均价|
    剩余股份|变动期间|变动途径） / 基金持仓（基金|持股%|市值(亿)） /
    分红（日期|派息(元)|状态）→ ``{financial, shareholder, fund, dividend}``。
    """
    sections: dict[str, list[dict[str, Any]]] = {
        "financial": [], "shareholder": [], "fund": [], "dividend": [],
    }
    key_map = {
        "财务摘要": "financial",
        "股东变动": "shareholder",
        "基金持仓": "fund",
        "分红": "dividend",
    }
    current: str | None = None
    for raw in md.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            head = line[3:].strip()
            current = key_map.get(head)
            continue
        if current is None or "|" not in line:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        first = _clean_cell(_cell(cells, 0))
        if first == "-" or first in ("指标", "股东", "基金", "日期"):
            continue  # header rows
        if current == "financial":
            sections["financial"].append({
                "metric": first,
                "value_yi": _num(_cell(cells, 1)),
                "yoy_pct": _num(_cell(cells, 2)),
            })
        elif current == "shareholder":
            sections["shareholder"].append({
                "name": first,
                "change": _clean_cell(_cell(cells, 1)),
                "avg_price": _clean_cell(_cell(cells, 2)),
                "remaining": _clean_cell(_cell(cells, 3)),
                "period": _clean_cell(_cell(cells, 4)),
                "method": _clean_cell(_cell(cells, 5)),
            })
        elif current == "fund":
            sections["fund"].append({
                "name": first,
                "pct": _num(_cell(cells, 1)),
                "value_yi": _num(_cell(cells, 2)),
            })
        else:
            sections["dividend"].append({
                "date": _clean_cell(_cell(cells, 0)),
                "dividend": _num(_cell(cells, 1)),
                "status": _clean_cell(_cell(cells, 2)),
            })
    return {
        "financial": {"items": sections["financial"], "total": len(sections["financial"])},
        "shareholder": {"items": sections["shareholder"], "total": len(sections["shareholder"])},
        "fund": {"items": sections["fund"], "total": len(sections["fund"])},
        "dividend": {"items": sections["dividend"], "total": len(sections["dividend"])},
    }


def _parse_major_contract(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """重大合同明细（Phase 16.01，东财 RPTA_WEB_ZDHT_LIST）.

    表头: 代码 | 简称 | 合同类型 | 合同名称 | 对手方 | 对手方关系 |
    签约方 | 签约方关系 | 合同金额(亿) | 披露日期
    金额为亿元。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "contract_type": _clean_cell(_cell(r, 2)),
            "contract_name": _clean_cell(_cell(r, 3)),
            "counterparty": _clean_cell(_cell(r, 4)),
            "counterparty_rel": _clean_cell(_cell(r, 5)),
            "signatory": _clean_cell(_cell(r, 6)),
            "signatory_rel": _clean_cell(_cell(r, 7)),
            "amount_yi": _num(_cell(r, 8)),
            "notice_date": _cell(r, 9),
        })
    return {"items": items, "total": len(items)}


def _parse_mna_activity(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """并购重组明细（Phase 16.01，东财 RPTA_WEB_BGCZMX）.

    表头: 代码 | 简称 | 标的资产 | 标的方 | 受让方 | 标的类型 |
    交易金额(万元) | 进度 | 转让方式 | 首次公告日 | 最新公告日
    金额为万元（东财页同口径）。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "target_asset": _clean_cell(_cell(r, 2)),
            "target_party": _clean_cell(_cell(r, 3)),
            "acquirer": _clean_cell(_cell(r, 4)),
            "object_type": _clean_cell(_cell(r, 5)),
            "amount_wan": _num(_cell(r, 6)),
            "progress": _clean_cell(_cell(r, 7)),
            "transfer_method": _clean_cell(_cell(r, 8)),
            "first_notice_date": _cell(r, 9),
            "notice_date": _cell(r, 10),
        })
    return {"items": items, "total": len(items)}


def _parse_wealth_mgmt(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """委托理财明细（Phase 16.02，东财 RPTA_WEB_WTLCMX）.

    表头: 代码 | 简称 | 委托方 | 产品类型 | 投入金额(万元) | 进度 |
    资金来源 | 关联关系 | 披露日期
    金额为万元（东财页同口径）。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "client": _clean_cell(_cell(r, 2)),
            "product": _clean_cell(_cell(r, 3)),
            "amount_wan": _num(_cell(r, 4)),
            "progress": _clean_cell(_cell(r, 5)),
            "source_funds": _clean_cell(_cell(r, 6)),
            "relation": _clean_cell(_cell(r, 7)),
            "notice_date": _cell(r, 8),
        })
    return {"items": items, "total": len(items)}


def _parse_wealth_mgmt_stat(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """委托理财年度统计（Phase 16.02，东财 RPTA_WEB_WTLCTJ）.

    表头: 代码 | 简称 | 年度 | 理财金额(万) | 理财收益(万) | 理财次数 |
    净利润(万) | 净资产(万) | 理财金额占净资产比% | 理财收益占净利润比% | 行业
    金额为万元；占比已是百分数。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "year": _clean_cell(_cell(r, 2)),
            "amount_wan": _num(_cell(r, 3)),
            "income_wan": _num(_cell(r, 4)),
            "count": _num(_cell(r, 5)),
            "net_profit_wan": _num(_cell(r, 6)),
            "net_assets_wan": _num(_cell(r, 7)),
            "amount_ratio_pct": _num(_cell(r, 8)),
            "income_ratio_pct": _num(_cell(r, 9)),
            "industry": _clean_cell(_cell(r, 10)),
        })
    return {
        "items": items,
        "year": _extract_year(md) or str(params.get("year", "")),
        "total": len(items),
    }


def _parse_disclosure_appoint(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """预约披露时间表（Phase 16.02，东财 RPT_PUBLIC_BS_APPOIN）.

    表头: 代码 | 简称 | 报告类型 | 报告期 | 首次预约 | 最新预约 |
    实际披露日 | 剩余天数 | 状态
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "report_type": _clean_cell(_cell(r, 2)),
            "report_date": _cell(r, 3),
            "first_appoint_date": _cell(r, 4),
            "appoint_date": _cell(r, 5),
            "actual_date": _cell(r, 6),
            "residual_days": _num(_cell(r, 7)),
            "state": _clean_cell(_cell(r, 8)),
        })
    return {"items": items, "total": len(items)}


def _parse_related_trade(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """关联交易明细（Phase 16.03，东财 RPT_RELATED_TRADE）.

    表头: 代码 | 简称 | 关联方 | 关联关系 | 是否控制方 | 交易方式 |
    交易金额(万元) | 币种 | 起始日 | 截止日 | 公告日期
    金额为万元（东财页同口径，与公告原文互证）。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "related_party": _clean_cell(_cell(r, 2)),
            "relation": _clean_cell(_cell(r, 3)),
            "is_controller": _clean_cell(_cell(r, 4)),
            "trade_way": _clean_cell(_cell(r, 5)),
            "amount_wan": _num(_cell(r, 6)),
            "currency": _clean_cell(_cell(r, 7)),
            "start_date": _cell(r, 8),
            "end_date": _cell(r, 9),
            "notice_date": _cell(r, 10),
        })
    return {"items": items, "total": len(items)}


def _parse_option_billboard(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """期权会员榜单（Phase 16.03，东财 RPT_IF_BILLBOARD_TD）— 长表.

    表头: 榜单 | 排名 | 会员 | 数值(张) | 变动 | 净值 | 占比%
    榜单 = TRADE_TYPE（认购/认沽 × 交易量/持仓量）；数值含义随榜单：
    交易量榜为卖出量、持仓量榜为持买仓量；占比为百分数。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        board = _clean_cell(_cell(r, 0))
        if not board or board == "-" or board == "榜单":
            continue
        items.append({
            "board": board,
            "rank": _num(_cell(r, 1)),
            "member": _clean_cell(_cell(r, 2)),
            "value": _num(_cell(r, 3)),
            "change": _num(_cell(r, 4)),
            "net": _num(_cell(r, 5)),
            "ratio_pct": _num(_cell(r, 6)),
        })
    return {
        "items": items,
        "trade_date": _extract_report_date(md, date),
        "total": len(items),
    }


def _parse_lending_detail(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """个股转融券出借明细（Phase 16.04，东财 RPT_REFINANCE_TRAN_DEL）.

    表头: 代码 | 简称 | 交易日期 | 期初出借(万股) | 期末出借(万股) |
    出借余额(万元) | 收盘价 | 涨跌幅%
    数量为万股、余额为万元（6.2 万股×1399 元 = 8673.8 万元互证）；
    转融券业务 2024-09-30 终止，为冻结历史数据。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "trade_date": _cell(r, 2),
            "beg_balance_wan": _num(_cell(r, 3)),
            "end_balance_wan": _num(_cell(r, 4)),
            "balance_wan": _num(_cell(r, 5)),
            "close_price": _num(_cell(r, 6)),
            "change_pct": _num(_cell(r, 7)),
        })
    return {"items": items, "total": len(items)}


def _parse_lending_monthly(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """转融通月度市场统计（Phase 16.04，东财 RPT_MONTHLY_STATISTICS）.

    表头: 月份 | 转融资成交(亿) | 转融资偿还(亿) | 转融资余额(亿) |
    转融券余额(亿) | 总保证金(亿) | 平均保证金比例% | 最低保证金比例% | 上证指数
    金额为亿元原值；保证金比例已是百分数。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-" or month == "月份":
            continue
        items.append({
            "month": month,
            "fin_trade_yi": _num(_cell(r, 1)),
            "fin_return_yi": _num(_cell(r, 2)),
            "fin_balance_yi": _num(_cell(r, 3)),
            "sl_balance_yi": _num(_cell(r, 4)),
            "deposit_yi": _num(_cell(r, 5)),
            "avg_deposit_ratio_pct": _num(_cell(r, 6)),
            "low_deposit_ratio_pct": _num(_cell(r, 7)),
            "sh_index": _num(_cell(r, 8)),
        })
    return {"items": items, "total": len(items)}


def _parse_lending_rate(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """转融资费率曲线（Phase 16.04，东财 RPT_REFINANCE_ANNUALIZED_RATE）.

    表头: 日期 | 3天% | 7天% | 14天% | 28天% | 182天%
    费率后端已从小数换算为百分数。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        td = _clean_cell(_cell(r, 0))
        if not td or td == "-" or td == "日期":
            continue
        items.append({
            "trade_date": td,
            "rate3_pct": _num(_cell(r, 1)),
            "rate7_pct": _num(_cell(r, 2)),
            "rate14_pct": _num(_cell(r, 3)),
            "rate28_pct": _num(_cell(r, 4)),
            "rate182_pct": _num(_cell(r, 5)),
        })
    return {"items": items, "total": len(items)}


def _parse_suspend_resume(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """停复牌明细（Phase 17.01，东财 RPT_CUSTOM_SUSPEND_DATA_INTERFACE）.

    表头: 代码 | 简称 | 市场 | 停牌日 | 停牌开始 | 复牌时间 | 停牌期限 |
    停牌原因 | 预计复牌日
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "market": _clean_cell(_cell(r, 2)),
            "suspend_date": _cell(r, 3),
            "suspend_start": _cell(r, 4),
            "resume_time": _cell(r, 5),
            "expire": _clean_cell(_cell(r, 6)),
            "reason": _clean_cell(_cell(r, 7)),
            "predict_resume_date": _cell(r, 8),
        })
    return {
        "items": items,
        "report_date": _extract_report_date(md, date),
        "total": len(items),
    }


def _parse_stock_investment(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """公司证券投资统计（Phase 17.01，东财 RPTA_WEB_ZQTZTJ）.

    表头: 代码 | 简称 | 报告期 | 证券个数 | 收益合计(亿) | 期末市值合计(亿) |
    净利润(亿) | 净利润同比% | 证券投资占净资产比%
    金额为亿元；同比/占比已是百分数。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "report_date": _cell(r, 2),
            "security_count": _num(_cell(r, 3)),
            "income_yi": _num(_cell(r, 4)),
            "market_value_yi": _num(_cell(r, 5)),
            "net_profit_yi": _num(_cell(r, 6)),
            "profit_yoy_pct": _num(_cell(r, 7)),
            "ratio_pct": _num(_cell(r, 8)),
        })
    return {"items": items, "total": len(items)}


def _parse_earnings_report(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """业绩报表（Phase 17.04，东财 RPT_LICO_FN_CPD，实际披露业绩）.

    表头: 代码 | 简称 | 报告期 | 营收(亿) | 营收同比% | 净利(亿) | 净利同比% |
    EPS | BPS | ROE% | 毛利率% | 分配预案 | 公告日
    金额为亿元；同比/ROE/毛利率已是百分数；EPS/BPS 为元。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-" or code == "代码":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "report_date": _cell(r, 2),
            "revenue_yi": _num(_cell(r, 3)),
            "revenue_yoy_pct": _num(_cell(r, 4)),
            "net_profit_yi": _num(_cell(r, 5)),
            "profit_yoy_pct": _num(_cell(r, 6)),
            "eps": _num(_cell(r, 7)),
            "bps": _num(_cell(r, 8)),
            "roe_pct": _num(_cell(r, 9)),
            "gross_margin_pct": _num(_cell(r, 10)),
            "dividend_plan": _clean_cell(_cell(r, 11)),
            "notice_date": _cell(r, 12),
        })
    # 标题无日期（个股历史模式）→ 回退首行报告期（最新一期）
    return {
        "items": items,
        "report_date": _extract_report_date(md, "")
        or (items[0]["report_date"] if items else date),
        "total": len(items),
    }


def _parse_limit_pool(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """涨停板行情（Phase 17.06，东财 push2ex 五池）.

    五池共用一套列定义（见 ``limit_pools._POOLS``）；后端 markdown 已把价格换算为元、
    金额换算为亿元、时间格式化为 ``HH:MM:SS``。此处按标题反查池标识并套用其列定义，
    数值列 ``_num`` 解析，文本列原样；返回 ``{pool, trade_date, items, total}``。
    """
    from tradingagents.dataflows.a_stock.limit_pools import (
        _NUMERIC_KINDS,
        pool_columns,
        pool_key_from_title,
    )

    lines = [ln for ln in (md or "").splitlines() if ln.strip()]
    title = lines[0] if lines else ""
    pool = pool_key_from_title(title) or ""
    trade_date = _extract_report_date(md, "") or (date or "")
    cols = pool_columns(pool)

    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        code = _clean_cell(_cell(r, 1))
        if not code or code == "-":
            continue
        item: dict[str, Any] = {}
        for idx, (_, out_key, _, kind) in enumerate(cols, start=1):
            raw = _cell(r, idx)
            item[out_key] = _num(raw) if kind in _NUMERIC_KINDS else _clean_cell(raw)
        items.append(item)
    return {"pool": pool, "trade_date": trade_date, "items": items, "total": len(items)}


def _parse_index_constituents(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """指数成分股（Phase 17.08，东财 RPT_INDEX_TS_COMPONENT）.

    表头 13 列（序号 | 代码 | 简称 | 最新价 | 涨跌幅 | 权重 | 所属行业 | 地区 |
    每股收益 | 每股净资产 | 净资产收益率 | 总股本(亿股) | 流通股本(亿股) | 流通市值(亿元)）
    """
    from tradingagents.dataflows.a_stock.index_constituents import (
        _INDICES,
        index_key_from_title,
    )

    _, rows = _md_table_rows(md)
    index_type = index_key_from_title(md)
    if index_type is None:
        try:
            cand = int(params.get("index") or 0)
        except (ValueError, TypeError):
            cand = 0
        index_type = cand if cand in _INDICES else None
    index_name = _INDICES[index_type][0] if index_type else ""
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 1))
        if not code or code == "-":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 2)),
            "close": _num(_cell(r, 3)),
            "change_pct": _num(_cell(r, 4)),
            "weight": _num(_cell(r, 5)),
            "industry": _clean_cell(_cell(r, 6)),
            "region": _clean_cell(_cell(r, 7)),
            "eps": _num(_cell(r, 8)),
            "bps": _num(_cell(r, 9)),
            "roe": _num(_cell(r, 10)),
            "total_shares": _num(_cell(r, 11)),
            "free_shares": _num(_cell(r, 12)),
            "free_cap": _num(_cell(r, 13)),
        })
    return {
        "index": index_type or 0,
        "index_name": index_name,
        "trade_date": _extract_report_date(md, "") or (date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_concerted_action(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """一致行动人（Phase 17.09，东财 RPTA_WEB_YZXDRINDEX）.

    表头 10 列: 代码 | 简称 | 一致行动人 | 股东排名 | 持股数量(股) | 持股比例 |
    持股数量变动(股) | 行业 | 公告日期 | 数据日期
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "shareholders": _clean_cell(_cell(r, 2)),
            "rank": _clean_cell(_cell(r, 3)),
            "hold_shares": _num(_cell(r, 4)),
            "hold_pct": _num(_cell(r, 5)),
            "share_change": _num(_cell(r, 6)),
            "industry": _clean_cell(_cell(r, 7)),
            "notice_date": _clean_cell(_cell(r, 8)),
            "end_date": _clean_cell(_cell(r, 9)),
        })
    return {"items": items, "total": len(items)}


def _parse_holder_change_rank(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """股东/高管增减持排名（Phase 17.10，东财 RPTA_WEB_GDGGLB / GGGGLB）.

    表头 7 列: 代码 | 简称 | 增减持金额(元) | 占流通市值比 | 增减持股数(股) |
    增减持均价(元) | 交易次数。标题携带口径/方向/区间：
    ``# 股东增减持排名 | 净增持 | 近一月 | 2026-09-30``（排名模式）或
    ``# 股东增减持排名 | 600519 | 2026-09-30``（个股近一年汇总）。
    """
    kind_name = ""
    direction = ""
    period = ""
    trade_date = _extract_report_date(md, "")
    for raw in md.splitlines():
        line = raw.strip()
        if line.startswith("# ") and "|" in line:
            kind_name = line[2:].split("|")[0].strip()
            segs = [s.strip() for s in line[2:].split("|")[1:]]
            for seg in segs:
                if seg in ("净增持", "净减持"):
                    direction = seg
                elif seg.startswith("近"):
                    period = seg
            break
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "amount": _num(_cell(r, 2)),
            "free_cap_pct": _num(_cell(r, 3)),
            "shares": _num(_cell(r, 4)),
            "avg_price": _num(_cell(r, 5)),
            "trades": _num(_cell(r, 6)),
        })
    return {
        "kind": "shareholder" if kind_name.startswith("股东") else "executive",
        "kind_name": kind_name,
        "direction": direction,
        "period": period,
        "trade_date": trade_date or (date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_hsgt_flow(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """沪深港通（Phase 17.11，东财 RPT_MUTUAL_DEAL_HISTORY / TOP10DEAL / NORTH_NETBUY）.

    三视图由标题反解：
    ``# 沪深港通成交历史 | 北向资金 | 2026-09-30``（11 列）/
    ``# 沪深港通十大成交股 | 沪股通 | 2026-09-30``（11 列）/
    ``# 北向资金净买额 | 日 | 2024-08-16``（5 列）。
    """
    view = "history"
    scope = ""
    for raw in md.splitlines():
        line = raw.strip()
        if not line.startswith("# "):
            continue
        if "十大成交股" in line:
            view = "top10"
        elif "净买额" in line:
            view = "netbuy"
        elif "成交历史" in line:
            view = "history"
        segs = [s.strip() for s in line[2:].split("|")]
        if len(segs) >= 2:
            scope = segs[1]
        break

    trade_date = _extract_report_date(md, date or "")
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []

    if view == "history":
        for r in rows:
            d = _clean_cell(_cell(r, 0))
            if not d or d == "-":
                continue
            items.append({
                "trade_date": d,
                "net_buy": _num(_cell(r, 1)),
                "buy_amt": _num(_cell(r, 2)),
                "sell_amt": _num(_cell(r, 3)),
                "accum_net_buy": _num(_cell(r, 4)),
                "deal_amt": _num(_cell(r, 5)),
                "lead_stock": _clean_cell(_cell(r, 6)),
                "lead_change_pct": _num(_cell(r, 7)),
                "index_close": _num(_cell(r, 8)),
                "index_change_pct": _num(_cell(r, 9)),
                "hold_cap": _num(_cell(r, 10)),
            })
    elif view == "top10":
        for r in rows:
            code = _clean_cell(_cell(r, 1))
            if not code or code == "-":
                continue
            items.append({
                "rank": _num(_cell(r, 0)),
                "code": code,
                "name": _clean_cell(_cell(r, 2)),
                "close": _num(_cell(r, 3)),
                "change_pct": _num(_cell(r, 4)),
                "net_buy": _num(_cell(r, 5)),
                "buy_amt": _num(_cell(r, 6)),
                "sell_amt": _num(_cell(r, 7)),
                "deal_amt": _num(_cell(r, 8)),
                "mutual_ratio": _num(_cell(r, 9)),
                "turnover": _num(_cell(r, 10)),
            })
    else:  # netbuy
        for r in rows:
            d = _clean_cell(_cell(r, 0))
            if not d or d == "-":
                continue
            items.append({
                "trade_date": d,
                "net_buy": _num(_cell(r, 1)),
                "hgt_net_buy": _num(_cell(r, 2)),
                "sgt_net_buy": _num(_cell(r, 3)),
                "index_price": _num(_cell(r, 4)),
            })

    return {
        "view": view,
        "scope": scope,
        "trade_date": trade_date,
        "items": items,
        "total": len(items),
    }


def _parse_hsgt_hold(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """沪深港通持股（Phase 17.13/17.14，东财 hsgtcg 域）.

    四视图由标题反解：
    ``# 北向持股板块排行 | 行业 | 2026-06-30``（11 列）/
    ``# 北向持股个股排行 | 沪股通 | 2026-06-30``（10 列，Phase 17.14）/
    ``# 北向机构持股排行 | 北向合计 | 2026-06-30``（7 列，Phase 17.14）/
    ``# 南向持股个股统计 | 港股通(沪) | 2026-09-30``（11 列）。
    """
    view = "board"
    scope = ""
    for raw in md.splitlines():
        line = raw.strip()
        if not line.startswith("# "):
            continue
        if "南向持股" in line:
            view = "south"
        elif "机构" in line:
            view = "org"
        elif "个股" in line:
            view = "north"
        else:
            view = "board"
        segs = [s.strip() for s in line[2:].split("|")]
        if len(segs) >= 2:
            scope = segs[1]
        break

    trade_date = _extract_report_date(md, date or "")
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []

    if view == "board":
        for r in rows:
            name = _clean_cell(_cell(r, 0))
            if not name or name == "-":
                continue
            items.append({
                "board": name,
                "stock_count": _num(_cell(r, 1)),
                "shares": _num(_cell(r, 2)),
                "hold_cap": _num(_cell(r, 3)),
                "add_cap": _num(_cell(r, 4)),
                "add_amp_pct": _num(_cell(r, 5)),
                "shares_chg_pct": _num(_cell(r, 6)),
                "board_ratio_pct": _num(_cell(r, 7)),
                "max_hold_stock": _clean_cell(_cell(r, 8)),
                "max_hold_cap": _num(_cell(r, 9)),
                "board_cap": _num(_cell(r, 10)),
            })
    elif view == "north":
        for r in rows:
            code = _clean_cell(_cell(r, 0))
            if not code or code == "-":
                continue
            items.append({
                "code": code,
                "name": _clean_cell(_cell(r, 1)),
                "close": _num(_cell(r, 2)),
                "change_pct": _num(_cell(r, 3)),
                "shares": _num(_cell(r, 4)),
                "org_count": _num(_cell(r, 5)),
                "hold_cap": _num(_cell(r, 6)),
                "free_ratio_pct": _num(_cell(r, 7)),
                "total_ratio_pct": _num(_cell(r, 8)),
                "board": _clean_cell(_cell(r, 9)),
            })
    elif view == "org":
        for r in rows:
            name = _clean_cell(_cell(r, 0))
            if not name or name == "-":
                continue
            items.append({
                "org": name,
                "stock_count": _num(_cell(r, 1)),
                "shares": _num(_cell(r, 2)),
                "hold_cap": _num(_cell(r, 3)),
                "shares_chg_pct": _num(_cell(r, 4)),
                "count_chg_pct": _num(_cell(r, 5)),
                "add_amp_pct": _num(_cell(r, 6)),
            })
    else:  # south
        for r in rows:
            code = _clean_cell(_cell(r, 0))
            if not code or code == "-":
                continue
            items.append({
                "code": code,
                "name": _clean_cell(_cell(r, 1)),
                "close": _num(_cell(r, 2)),
                "change_pct": _num(_cell(r, 3)),
                "shares": _num(_cell(r, 4)),
                "hold_cap": _num(_cell(r, 5)),
                "total_ratio_pct": _num(_cell(r, 6)),
                "shares_change": _num(_cell(r, 7)),
                "add_cap": _num(_cell(r, 8)),
                "add_amp_pct": _num(_cell(r, 9)),
                "industry": _clean_cell(_cell(r, 10)),
            })

    return {
        "view": view,
        "scope": scope,
        "trade_date": trade_date,
        "items": items,
        "total": len(items),
    }


def _parse_inst_hold_rank(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """机构持仓股（Phase 17.15，东财 zlsj 域 / RPT_MAIN_ORGHOLD）.

    单视图（标题 ``# 机构持仓股 | 基金 | 2026-06-30``，10 列）：
    代码 / 简称 / 持仓机构数 / 持股总数(万股) / 持股市值(亿元) / 占流通股比(%) /
    占总股本比(%) / 持股变化 / 变动数量(万股) / 变动比例(%)。
    """
    scope = ""
    for raw in md.splitlines():
        line = raw.strip()
        if not line.startswith("# "):
            continue
        segs = [s.strip() for s in line[2:].split("|")]
        if len(segs) >= 2:
            scope = segs[1]
        break

    trade_date = _extract_report_date(md, date or "")
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "org_count": _num(_cell(r, 2)),
            "shares": _num(_cell(r, 3)),
            "hold_value": _num(_cell(r, 4)),
            "free_ratio_pct": _num(_cell(r, 5)),
            "total_ratio_pct": _num(_cell(r, 6)),
            "hold_change": _clean_cell(_cell(r, 7)),
            "change_shares": _num(_cell(r, 8)),
            "change_ratio_pct": _num(_cell(r, 9)),
        })

    return {
        "view": "inst",
        "scope": scope,
        "trade_date": trade_date,
        "items": items,
        "total": len(items),
    }


def _parse_share_lift(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """限售解禁（Phase 17.16，东财 xsjj 域）.

    三视图由标题反解：
    ``# 限售解禁明细 | 2026-10-01~2026-10-31``（13 列）/
    ``# 解禁日历 | 全部股票 | day``（6 列）/
    ``# 解禁统计 | 月``（4 列）。
    """
    view = "detail"
    scope = ""
    for raw in md.splitlines():
        line = raw.strip()
        if not line.startswith("# "):
            continue
        if "解禁日历" in line:
            view = "calendar"
        elif "解禁统计" in line:
            view = "summary"
        else:
            view = "detail"
        segs = [s.strip() for s in line[2:].split("|")]
        if len(segs) >= 2:
            scope = segs[1]
        break

    trade_date = _extract_report_date(md, date or "")
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []

    if view == "detail":
        for r in rows:
            code = _clean_cell(_cell(r, 0))
            if not code or code == "-":
                continue
            items.append({
                "code": code,
                "name": _clean_cell(_cell(r, 1)),
                "free_date": _clean_cell(_cell(r, 2)),
                "shares_type": _clean_cell(_cell(r, 3)),
                "current_shares": _num(_cell(r, 4)),
                "able_shares": _num(_cell(r, 5)),
                "lift_cap": _num(_cell(r, 6)),
                "free_ratio_pct": _num(_cell(r, 7)),
                "close": _num(_cell(r, 8)),
                "b20_pct": _num(_cell(r, 9)),
                "a20_pct": _num(_cell(r, 10)),
                "total_ratio_pct": _num(_cell(r, 11)),
                "holder_num": _num(_cell(r, 12)),
            })
    elif view == "calendar":
        for r in rows:
            when = _clean_cell(_cell(r, 0))
            if not when or when == "-":
                continue
            items.append({
                "when": when,
                "org_count": _num(_cell(r, 1)),
                "lift_shares": _num(_cell(r, 2)),
                "lift_cap": _num(_cell(r, 3)),
                "index_price": _num(_cell(r, 4)),
                "index_chg_pct": _num(_cell(r, 5)),
            })
    else:  # summary
        for r in rows:
            cyc = _clean_cell(_cell(r, 0))
            if not cyc or cyc == "-":
                continue
            items.append({
                "cycle": cyc,
                "org_count": _num(_cell(r, 1)),
                "lift_shares": _num(_cell(r, 2)),
                "lift_cap": _num(_cell(r, 3)),
            })

    return {
        "view": view,
        "scope": scope,
        "trade_date": trade_date,
        "items": items,
        "total": len(items),
    }


def _parse_holder_num_rank(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """股东户数排行（Phase 17.17，东财 gdhs 域）.

    单视图（标题 ``# 股东户数排行 | 筹码集中``，13 列）：代码 / 简称 / 股东户数(户) /
    上期户数(户) / 户数增减(户) / 增减比例(%) / 区间涨跌幅(%) / 户均持股市值(万元) /
    户均持股数量(万股) / 总市值(亿元) / 总股本(亿股) / 统计截止日 / 公告日期。
    """
    scope = ""
    for raw in md.splitlines():
        line = raw.strip()
        if not line.startswith("# "):
            continue
        segs = [s.strip() for s in line[2:].split("|")]
        if len(segs) >= 2:
            scope = segs[1]
        break

    trade_date = _extract_report_date(md, date or "")
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "holder_num": _num(_cell(r, 2)),
            "pre_holder_num": _num(_cell(r, 3)),
            "holder_change": _num(_cell(r, 4)),
            "chg_ratio_pct": _num(_cell(r, 5)),
            "interval_pct": _num(_cell(r, 6)),
            "avg_market_cap": _num(_cell(r, 7)),
            "avg_hold_num": _num(_cell(r, 8)),
            "total_market_cap": _num(_cell(r, 9)),
            "total_shares": _num(_cell(r, 10)),
            "end_date": _clean_cell(_cell(r, 11)),
            "notice_date": _clean_cell(_cell(r, 12)),
        })

    return {
        "view": "rank",
        "scope": scope,
        "trade_date": trade_date,
        "items": items,
        "total": len(items),
    }


def _parse_ipo_yield(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """打新收益率（Phase 17.18，东财 RPTA_APP_IPOAPPLY）.

    单视图（标题 ``# 打新收益率 | 按上市日 | 2025-10-03~2026-10-03``，11 列）：代码 / 简称 /
    发行价(元) / 最新价(元) / 网上中签率(%) / 网下中签率(%) / 总发行数量(万股) / 开盘溢价(%) /
    首日涨幅(%) / 打新收益率(%) / 上市日期。
    """
    scope = ""
    for raw in md.splitlines():
        line = raw.strip()
        if not line.startswith("# "):
            continue
        segs = [s.strip() for s in line[2:].split("|")]
        if len(segs) >= 2:
            scope = segs[1]
        break

    trade_date = _extract_report_date(md, date or "")
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "issue_price": _num(_cell(r, 2)),
            "latest_price": _num(_cell(r, 3)),
            "online_lwr_pct": _num(_cell(r, 4)),
            "offline_ratio_pct": _num(_cell(r, 5)),
            "issue_shares": _num(_cell(r, 6)),
            "open_premium_pct": _num(_cell(r, 7)),
            "first_day_pct": _num(_cell(r, 8)),
            "ipo_yield_pct": _num(_cell(r, 9)),
            "listing_date": _clean_cell(_cell(r, 10)),
        })

    return {
        "view": "yield",
        "scope": scope,
        "trade_date": trade_date,
        "items": items,
        "total": len(items),
    }


def _parse_macro_rrr(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """存款准备金率（Phase 17.19，东财 RPT_ECONOMY_DEPOSIT_RESERVE）.

    单视图（标题 ``# 存款准备金率``，8 列）：公布日期 / 生效日期 / 大型-调整前(%) /
    大型-调整后(%) / 大型-调整幅度(%) / 中小-调整前(%) / 中小-调整后(%) / 中小-调整幅度(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        pub = _clean_cell(_cell(r, 0))
        if not pub or pub == "-":
            continue
        items.append({
            "publish_date": pub,
            "effective_date": _clean_cell(_cell(r, 1)),
            "large_before": _num(_cell(r, 2)),
            "large_after": _num(_cell(r, 3)),
            "large_change": _num(_cell(r, 4)),
            "small_before": _num(_cell(r, 5)),
            "small_after": _num(_cell(r, 6)),
            "small_change": _num(_cell(r, 7)),
        })

    return {
        "view": "rrr",
        "scope": "存款准备金率",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_credit(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """新增人民币贷款（Phase 17.19，东财 RPT_ECONOMY_RMB_LOAN）.

    单视图（标题 ``# 新增人民币贷款``，6 列）：月份 / 新增人民币贷款(亿元) / 同比(%) /
    环比(%) / 累计(亿元) / 累计同比(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-":
            continue
        items.append({
            "month": month,
            "loan": _num(_cell(r, 1)),
            "yoy_pct": _num(_cell(r, 2)),
            "mom_pct": _num(_cell(r, 3)),
            "accumulate": _num(_cell(r, 4)),
            "accumulate_yoy_pct": _num(_cell(r, 5)),
        })

    return {
        "view": "credit",
        "scope": "新增人民币贷款",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_supply(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """货币供应量 M2/M1/M0（Phase 17.21，东财 RPT_ECONOMY_CURRENCY_SUPPLY）.

    单视图（标题 ``# 货币供应量``，10 列）：月份 / M2(亿元) / M2同比(%) / M2环比(%) /
    M1(亿元) / M1同比(%) / M1环比(%) / M0(亿元) / M0同比(%) / M0环比(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-":
            continue
        items.append({
            "month": month,
            "m2": _num(_cell(r, 1)),
            "m2_yoy_pct": _num(_cell(r, 2)),
            "m2_mom_pct": _num(_cell(r, 3)),
            "m1": _num(_cell(r, 4)),
            "m1_yoy_pct": _num(_cell(r, 5)),
            "m1_mom_pct": _num(_cell(r, 6)),
            "m0": _num(_cell(r, 7)),
            "m0_yoy_pct": _num(_cell(r, 8)),
            "m0_mom_pct": _num(_cell(r, 9)),
        })

    return {
        "view": "supply",
        "scope": "货币供应量",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_retail(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """社会消费品零售总额（Phase 17.22，东财 RPT_ECONOMY_TOTAL_RETAIL）.

    单视图（标题 ``# 社会消费品零售总额``，6 列）：月份 / 当月(亿元) / 同比(%) /
    环比(%) / 累计(亿元) / 累计同比(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-":
            continue
        items.append({
            "month": month,
            "retail": _num(_cell(r, 1)),
            "retail_yoy_pct": _num(_cell(r, 2)),
            "retail_mom_pct": _num(_cell(r, 3)),
            "retail_accumulate": _num(_cell(r, 4)),
            "retail_accumulate_yoy_pct": _num(_cell(r, 5)),
        })

    return {
        "view": "retail",
        "scope": "社会消费品零售总额",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_industrial(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """工业增加值增长（Phase 17.22，东财 RPT_ECONOMY_INDUS_GROW）.

    单视图（标题 ``# 工业增加值增长``，3 列）：月份 / 同比增长(%) / 累计增长(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-":
            continue
        items.append({
            "month": month,
            "yoy_pct": _num(_cell(r, 1)),
            "accumulate_pct": _num(_cell(r, 2)),
        })

    return {
        "view": "industrial",
        "scope": "工业增加值增长",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_investment(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """城镇固定资产投资（Phase 17.22，东财 RPT_ECONOMY_ASSET_INVEST）.

    单视图（标题 ``# 城镇固定资产投资``，5 列）：月份 / 当月(亿元) / 同比(%) /
    环比(%) / 自年初累计(亿元)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-":
            continue
        items.append({
            "month": month,
            "invest": _num(_cell(r, 1)),
            "invest_yoy_pct": _num(_cell(r, 2)),
            "invest_mom_pct": _num(_cell(r, 3)),
            "invest_accumulate": _num(_cell(r, 4)),
        })

    return {
        "view": "investment",
        "scope": "城镇固定资产投资",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_customs(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """海关进出口（Phase 17.23，东财 RPT_ECONOMY_CUSTOMS）.

    单视图（标题 ``# 海关进出口``，11 列）：月份 / 出口当月(亿美元) / 出口同比(%) /
    出口环比(%) / 进口当月(亿美元) / 进口同比(%) / 进口环比(%) / 出口累计(亿美元) /
    出口累计同比(%) / 进口累计(亿美元) / 进口累计同比(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-":
            continue
        items.append({
            "month": month,
            "export": _num(_cell(r, 1)),
            "export_yoy_pct": _num(_cell(r, 2)),
            "export_mom_pct": _num(_cell(r, 3)),
            "import": _num(_cell(r, 4)),
            "import_yoy_pct": _num(_cell(r, 5)),
            "import_mom_pct": _num(_cell(r, 6)),
            "export_accumulate": _num(_cell(r, 7)),
            "export_accumulate_yoy_pct": _num(_cell(r, 8)),
            "import_accumulate": _num(_cell(r, 9)),
            "import_accumulate_yoy_pct": _num(_cell(r, 10)),
        })

    return {
        "view": "customs",
        "scope": "海关进出口",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_reserves(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """外汇和黄金储备（Phase 17.23，东财 RPT_ECONOMY_GOLD_CURRENCY）.

    单视图（标题 ``# 外汇和黄金储备``，7 列）：月份 / 外汇储备(亿美元) / 外汇储备同比(%) /
    外汇储备环比(%) / 黄金储备(亿美元) / 黄金储备同比(%) / 黄金储备环比(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-":
            continue
        items.append({
            "month": month,
            "forex": _num(_cell(r, 1)),
            "forex_yoy_pct": _num(_cell(r, 2)),
            "forex_mom_pct": _num(_cell(r, 3)),
            "gold": _num(_cell(r, 4)),
            "gold_yoy_pct": _num(_cell(r, 5)),
            "gold_mom_pct": _num(_cell(r, 6)),
        })

    return {
        "view": "reserves",
        "scope": "外汇和黄金储备",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_fiscal_income(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """财政收入月度（Phase 17.24，东财 RPT_ECONOMY_INCOME）.

    单视图（标题 ``# 财政收入``，6 列）：月份 / 当月(亿元) / 同比(%) / 环比(%) /
    累计(亿元) / 累计同比(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-":
            continue
        items.append({
            "month": month,
            "income": _num(_cell(r, 1)),
            "income_yoy_pct": _num(_cell(r, 2)),
            "income_mom_pct": _num(_cell(r, 3)),
            "income_accumulate": _num(_cell(r, 4)),
            "income_accumulate_yoy_pct": _num(_cell(r, 5)),
        })

    return {
        "view": "fiscal_income",
        "scope": "财政收入",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_tax(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """全国税收收入季度（Phase 17.24，东财 RPT_ECONOMY_TAX）.

    单视图（标题 ``# 全国税收收入``，4 列）：季度 / 税收收入合计(亿元) /
    较上年同期(%) / 季度环比(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        quarter = _clean_cell(_cell(r, 0))
        if not quarter or quarter == "-":
            continue
        items.append({
            "quarter": quarter,
            "tax_income": _num(_cell(r, 1)),
            "tax_income_yoy_pct": _num(_cell(r, 2)),
            "tax_income_mom_pct": _num(_cell(r, 3)),
        })

    return {
        "view": "tax",
        "scope": "全国税收收入",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_boom_index(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """企业景气指数季度（Phase 17.25，东财 RPT_ECONOMY_BOOM_INDEX）.

    单视图（标题 ``# 企业景气指数``，4 列）：季度 / 企业景气指数 / 同比(%) / 环比(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        quarter = _clean_cell(_cell(r, 0))
        if not quarter or quarter == "-":
            continue
        items.append({
            "quarter": quarter,
            "boom_index": _num(_cell(r, 1)),
            "boom_yoy_pct": _num(_cell(r, 2)),
            "boom_mom_pct": _num(_cell(r, 3)),
        })

    return {
        "view": "boom_index",
        "scope": "企业景气指数",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_consumer_confidence(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """消费者信心指数月度（Phase 17.25，东财 RPT_ECONOMY_FAITH_INDEX）.

    单视图（标题 ``# 消费者信心指数``，10 列）：月份 / 消费者信心指数 / 同比(%) / 环比(%) /
    消费者满意指数 / 同比(%) / 环比(%) / 消费者预期指数 / 同比(%) / 环比(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-":
            continue
        items.append({
            "month": month,
            "faith_index": _num(_cell(r, 1)),
            "faith_yoy_pct": _num(_cell(r, 2)),
            "faith_mom_pct": _num(_cell(r, 3)),
            "astis_index": _num(_cell(r, 4)),
            "astis_yoy_pct": _num(_cell(r, 5)),
            "astis_mom_pct": _num(_cell(r, 6)),
            "expect_index": _num(_cell(r, 7)),
            "expect_yoy_pct": _num(_cell(r, 8)),
            "expect_mom_pct": _num(_cell(r, 9)),
        })

    return {
        "view": "consumer_confidence",
        "scope": "消费者信心指数",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_goods_index(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """企业商品价格指数月度（Phase 17.25，东财 RPT_ECONOMY_GOODS_INDEX）.

    单视图（标题 ``# 企业商品价格指数``，13 列）：月份 / 总指数 / 同比(%) / 环比(%) /
    农产品 / 同比(%) / 环比(%) / 矿产品 / 同比(%) / 环比(%) / 能源 / 同比(%) / 环比(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-":
            continue
        items.append({
            "month": month,
            "goods_index": _num(_cell(r, 1)),
            "goods_yoy_pct": _num(_cell(r, 2)),
            "goods_mom_pct": _num(_cell(r, 3)),
            "farm_index": _num(_cell(r, 4)),
            "farm_yoy_pct": _num(_cell(r, 5)),
            "farm_mom_pct": _num(_cell(r, 6)),
            "mineral_index": _num(_cell(r, 7)),
            "mineral_yoy_pct": _num(_cell(r, 8)),
            "mineral_mom_pct": _num(_cell(r, 9)),
            "energy_index": _num(_cell(r, 10)),
            "energy_yoy_pct": _num(_cell(r, 11)),
            "energy_mom_pct": _num(_cell(r, 12)),
        })

    return {
        "view": "goods_index",
        "scope": "企业商品价格指数",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_ppi(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """工业生产者出厂价格指数（PPI）月度（Phase 17.34，东财 RPT_ECONOMY_PPI）.

    单视图（标题 ``# 工业生产者出厂价格指数(PPI)``，4 列）：月份 / 当月指数
    （上年同月=100）/ 当月同比增长(%) / 累计指数（上年同期=100）。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-":
            continue
        items.append({
            "month": month,
            "ppi_index": _num(_cell(r, 1)),
            "ppi_yoy_pct": _num(_cell(r, 2)),
            "ppi_accumulate_index": _num(_cell(r, 3)),
        })

    return {
        "view": "macro_ppi",
        "scope": "工业生产者出厂价格指数",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_forex_deposit(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """本外币存款月度（Phase 17.26，东财 RPT_ECONOMY_FOREX_DEPOSIT）.

    单视图（标题 ``# 本外币存款``，5 列）：月份 / 当月新增(亿元) / 同比(%) / 环比(%) /
    存款余额(亿元)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-":
            continue
        items.append({
            "month": month,
            "deposit": _num(_cell(r, 1)),
            "deposit_yoy_pct": _num(_cell(r, 2)),
            "deposit_mom_pct": _num(_cell(r, 3)),
            "deposit_balance": _num(_cell(r, 4)),
        })

    return {
        "view": "forex_deposit",
        "scope": "本外币存款",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_forex_loan(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """外汇贷款月度（Phase 17.26，东财 RPT_ECONOMY_FOREX_LOAN）.

    单视图（标题 ``# 外汇贷款``，5 列）：月份 / 当月新增(亿美元) / 同比(%) / 环比(%) /
    贷款余额(亿美元)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-":
            continue
        items.append({
            "month": month,
            "loan": _num(_cell(r, 1)),
            "loan_yoy_pct": _num(_cell(r, 2)),
            "loan_mom_pct": _num(_cell(r, 3)),
            "loan_balance": _num(_cell(r, 4)),
        })

    return {
        "view": "forex_loan",
        "scope": "外汇贷款",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_fdi(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """外商直接投资年度（Phase 17.26，东财 RPT_ECONOMY_FDI_NEW）.

    单视图（标题 ``# 外商直接投资``，3 列）：年份 / 当年实际使用(亿美元) / 同比(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        year = _clean_cell(_cell(r, 0))
        if not year or year == "-":
            continue
        items.append({
            "year": year,
            "actual_foreign": _num(_cell(r, 1)),
            "actual_foreign_yoy_pct": _num(_cell(r, 2)),
        })

    return {
        "view": "fdi",
        "scope": "外商直接投资",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_house_price(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """70 城住宅销售价格指数月度（Phase 17.27，东财 RPT_ECONOMY_HOUSE_PRICE）.

    单视图（标题 ``# 70城住宅销售价格指数``，6 列）：月份 / 城市 / 新房同比指数 /
    新房环比指数 / 二手房同比指数 / 二手房环比指数（指数口径：同比=上年同月=100、
    环比=上月=100）。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        city = _clean_cell(_cell(r, 1))
        if not month or month == "-" or not city or city == "-":
            continue
        items.append({
            "month": month,
            "city": city,
            "new_house_yoy_index": _num(_cell(r, 2)),
            "new_house_mom_index": _num(_cell(r, 3)),
            "second_house_yoy_index": _num(_cell(r, 4)),
            "second_house_mom_index": _num(_cell(r, 5)),
        })

    return {
        "view": "house_price",
        "scope": "70城住宅销售价格指数",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_lpr(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """LPR 报价与贷款基准利率（Phase 17.28，东财 RPTA_WEB_RATE）.

    单视图（标题 ``# LPR报价与贷款基准利率``，5 列）：日期 / LPR_1Y(%) / LPR_5Y(%) /
    贷款基准:1年内(%) / 贷款基准:5年以上(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        day = _clean_cell(_cell(r, 0))
        if not day or day == "-":
            continue
        items.append({
            "date": day,
            "lpr_1y": _num(_cell(r, 1)),
            "lpr_5y": _num(_cell(r, 2)),
            "base_rate_1y": _num(_cell(r, 3)),
            "base_rate_5y": _num(_cell(r, 4)),
        })

    return {
        "view": "lpr",
        "scope": "LPR报价与贷款基准利率",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_treasury_yield(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """中美国债收益率日度（Phase 17.28，东财 RPTA_WEB_TREASURYYIELD）.

    单视图（标题 ``# 中美国债收益率``，11 列）：日期 / 中债2/5/10/30年 / 中债10Y-2Y /
    美债2/5/10/30年 / 美债10Y-2Y。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        day = _clean_cell(_cell(r, 0))
        if not day or day == "-":
            continue
        items.append({
            "date": day,
            "cn_2y": _num(_cell(r, 1)),
            "cn_5y": _num(_cell(r, 2)),
            "cn_10y": _num(_cell(r, 3)),
            "cn_30y": _num(_cell(r, 4)),
            "cn_10y_2y": _num(_cell(r, 5)),
            "us_2y": _num(_cell(r, 6)),
            "us_5y": _num(_cell(r, 7)),
            "us_10y": _num(_cell(r, 8)),
            "us_30y": _num(_cell(r, 9)),
            "us_10y_2y": _num(_cell(r, 10)),
        })

    return {
        "view": "treasury_yield",
        "scope": "中美国债收益率",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_stock_fund_flow_hist(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """个股资金流历史（Phase 17.29，东财 push2his fflow daykline）.

    单视图（标题 ``# 个股资金流历史 | <code>``，13 列）：日期 / 收盘价 / 涨跌幅 /
    主力·超大单·大单·中单·小单 各 净流入(亿元) + 净占比(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        day = _clean_cell(_cell(r, 0))
        if not day or day == "-":
            continue
        items.append({
            "date": day,
            "close": _num(_cell(r, 1)),
            "change_pct": _num(_cell(r, 2)),
            "main_net_yi": _num(_cell(r, 3)),
            "main_pct": _num(_cell(r, 4)),
            "super_net_yi": _num(_cell(r, 5)),
            "super_pct": _num(_cell(r, 6)),
            "big_net_yi": _num(_cell(r, 7)),
            "big_pct": _num(_cell(r, 8)),
            "mid_net_yi": _num(_cell(r, 9)),
            "mid_pct": _num(_cell(r, 10)),
            "small_net_yi": _num(_cell(r, 11)),
            "small_pct": _num(_cell(r, 12)),
        })

    return {
        "view": "stock_fund_flow_hist",
        "scope": "个股资金流历史",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_market_fund_flow_hist(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """大盘资金流历史（Phase 17.29，东财 push2his fflow daykline，沪/深）.

    单视图（标题 ``# 大盘资金流历史``，9 列）：日期 / 上证 主力净流入(亿元)·净占比(%)·
    收盘·涨跌幅(%) / 深证同四列。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        day = _clean_cell(_cell(r, 0))
        if not day or day == "-":
            continue
        items.append({
            "date": day,
            "sh_main_net_yi": _num(_cell(r, 1)),
            "sh_main_pct": _num(_cell(r, 2)),
            "sh_close": _num(_cell(r, 3)),
            "sh_change_pct": _num(_cell(r, 4)),
            "sz_main_net_yi": _num(_cell(r, 5)),
            "sz_main_pct": _num(_cell(r, 6)),
            "sz_close": _num(_cell(r, 7)),
            "sz_change_pct": _num(_cell(r, 8)),
        })

    return {
        "view": "market_fund_flow_hist",
        "scope": "大盘资金流历史",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_board_fund_flow_hist(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """板块资金流历史（Phase 17.40，东财 push2his fflow daykline secid=90.BKxxxx）.

    单视图（标题 ``# 板块资金流历史 | 板块名 | BKxxxx``，13 列）：日期 / 板块指数收盘·
    涨跌幅(%) / 主力·超大单·大单·中单·小单 净流入(亿)·净占比(%)。与个股/大盘历史同构。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        day = _clean_cell(_cell(r, 0))
        if not day or day == "-":
            continue
        items.append({
            "date": day,
            "index_close": _num(_cell(r, 1)),
            "chg_pct": _num(_cell(r, 2)),
            "main_yi": _num(_cell(r, 3)),
            "main_pct": _num(_cell(r, 4)),
            "super_yi": _num(_cell(r, 5)),
            "super_pct": _num(_cell(r, 6)),
            "big_yi": _num(_cell(r, 7)),
            "big_pct": _num(_cell(r, 8)),
            "mid_yi": _num(_cell(r, 9)),
            "mid_pct": _num(_cell(r, 10)),
            "small_yi": _num(_cell(r, 11)),
            "small_pct": _num(_cell(r, 12)),
        })

    segs = [s.strip() for s in (md.strip().splitlines()[0] if md.strip() else "").split("|")]
    return {
        "view": "board_fund_flow_hist",
        "scope": "板块资金流历史",
        "board": segs[1] if len(segs) > 1 else str(params.get("board") or ""),
        "code": segs[2] if len(segs) > 2 else "",
        "items": items,
        "total": len(items),
    }


def _parse_macro_oil_price(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """全国各省成品油零售价（Phase 17.30，东财 RPTA_WEB_YJ_JH）.

    单视图（标题 ``# 全国各省成品油零售价``，10 列）：调价日 / 省份 /
    89#·92#·95# 汽油(元/升) 与 0#柴油(元/升) 各 价格 + 涨跌。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        city = _clean_cell(_cell(r, 1))
        if not city or city == "-":
            continue
        items.append({
            "date": _clean_cell(_cell(r, 0)),
            "city": city,
            "gas89": _num(_cell(r, 2)),
            "gas89_chg": _num(_cell(r, 3)),
            "gas92": _num(_cell(r, 4)),
            "gas92_chg": _num(_cell(r, 5)),
            "gas95": _num(_cell(r, 6)),
            "gas95_chg": _num(_cell(r, 7)),
            "diesel0": _num(_cell(r, 8)),
            "diesel0_chg": _num(_cell(r, 9)),
        })

    return {
        "view": "oil_price",
        "scope": "全国各省成品油零售价",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_macro_oil_adjust(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """成品油调价历史（Phase 17.30，东财 RPTA_WEB_YJ_BD）.

    单视图（标题 ``# 成品油调价历史``，5 列）：调价日期 / 汽油(元/吨) /
    汽油涨跌(元/吨) / 柴油(元/吨) / 柴油涨跌(元/吨)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        day = _clean_cell(_cell(r, 0))
        if not day or day == "-":
            continue
        items.append({
            "date": day,
            "gasoline": _num(_cell(r, 1)),
            "gasoline_chg": _num(_cell(r, 2)),
            "diesel": _num(_cell(r, 3)),
            "diesel_chg": _num(_cell(r, 4)),
        })

    return {
        "view": "oil_adjust",
        "scope": "成品油调价历史",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_lhb_org_daily(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """机构买卖每日统计（Phase 17.31，东财 RPT_ORGANIZATION_TRADE_DETAILSNEW）.

    单视图（标题 ``# 机构买卖每日统计``，15 列）：上榜日期 / 代码 / 简称 / 收盘价 /
    涨跌幅 / 买卖机构数 / 买卖净额(万元) / 总成交额 / 占比 / 换手 / 流通市值 / 上榜原因。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        code = _clean_cell(_cell(r, 1))
        if not code or code == "-":
            continue
        items.append({
            "date": _clean_cell(_cell(r, 0)),
            "code": code,
            "name": _clean_cell(_cell(r, 2)),
            "close": _num(_cell(r, 3)),
            "change_pct": _num(_cell(r, 4)),
            "buy_orgs": _num(_cell(r, 5)),
            "sell_orgs": _num(_cell(r, 6)),
            "buy_amt_wan": _num(_cell(r, 7)),
            "sell_amt_wan": _num(_cell(r, 8)),
            "net_buy_wan": _num(_cell(r, 9)),
            "accum_amt_wan": _num(_cell(r, 10)),
            "ratio_pct": _num(_cell(r, 11)),
            "turnover_pct": _num(_cell(r, 12)),
            "freecap_yi": _num(_cell(r, 13)),
            "reason": _clean_cell(_cell(r, 14)),
        })

    return {
        "view": "lhb_org_daily",
        "scope": "机构买卖每日统计",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_lhb_org_seat(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """机构席位追踪（Phase 17.31，东财 RPT_ORGANIZATION_SEATNEW）.

    单视图（标题 ``# 机构席位追踪``，17 列）：统计周期 / 代码 / 简称 / 所属板块 /
    收盘价 / 涨跌幅 / 成交金额 / 上榜次数 / 买卖额·次数 / 净买额 / 近1·3·6·12月涨跌幅。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        code = _clean_cell(_cell(r, 1))
        if not code or code == "-":
            continue
        items.append({
            "cycle": _clean_cell(_cell(r, 0)),
            "code": code,
            "name": _clean_cell(_cell(r, 2)),
            "board": _clean_cell(_cell(r, 3)),
            "close": _num(_cell(r, 4)),
            "change_pct": _num(_cell(r, 5)),
            "amount_wan": _num(_cell(r, 6)),
            "onlist_times": _num(_cell(r, 7)),
            "buy_amt_wan": _num(_cell(r, 8)),
            "buy_times": _num(_cell(r, 9)),
            "sell_amt_wan": _num(_cell(r, 10)),
            "sell_times": _num(_cell(r, 11)),
            "net_buy_wan": _num(_cell(r, 12)),
            "m1_pct": _num(_cell(r, 13)),
            "m3_pct": _num(_cell(r, 14)),
            "m6_pct": _num(_cell(r, 15)),
            "y1_pct": _num(_cell(r, 16)),
        })

    return {
        "view": "lhb_org_seat",
        "scope": "机构席位追踪",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_lhb_stock_statistic(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """个股上榜统计（Phase 17.31，东财 RPT_BILLBOARD_TRADEALLNEW）.

    单视图（标题 ``# 个股上榜统计``，20 列）：统计周期 / 代码 / 简称 / 最近上榜日 /
    收盘价 / 涨跌幅 / 上榜次数 / 龙虎榜买卖净额(万元) / 机构次数·净额 / 近1·3·6·12月涨跌幅。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        code = _clean_cell(_cell(r, 1))
        if not code or code == "-":
            continue
        items.append({
            "cycle": _clean_cell(_cell(r, 0)),
            "code": code,
            "name": _clean_cell(_cell(r, 2)),
            "last_date": _clean_cell(_cell(r, 3)),
            "close": _num(_cell(r, 4)),
            "change_pct": _num(_cell(r, 5)),
            "onlist_times": _num(_cell(r, 6)),
            "buy_amt_wan": _num(_cell(r, 7)),
            "sell_amt_wan": _num(_cell(r, 8)),
            "net_buy_wan": _num(_cell(r, 9)),
            "deal_amt_wan": _num(_cell(r, 10)),
            "org_buy_times": _num(_cell(r, 11)),
            "org_sell_times": _num(_cell(r, 12)),
            "org_net_buy_wan": _num(_cell(r, 13)),
            "org_buy_amt_wan": _num(_cell(r, 14)),
            "org_sell_amt_wan": _num(_cell(r, 15)),
            "m1_pct": _num(_cell(r, 16)),
            "m3_pct": _num(_cell(r, 17)),
            "m6_pct": _num(_cell(r, 18)),
            "y1_pct": _num(_cell(r, 19)),
        })

    return {
        "view": "lhb_stock_statistic",
        "scope": "个股上榜统计",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_lhb_seat_daily(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """每日活跃营业部（Phase 17.34，东财 RPT_OPERATEDEPT_ACTIVE）.

    单视图（标题 ``# 每日活跃营业部 | YYYY-MM-DD``，9 列）：上榜日期 / 营业部简称 /
    全称 / 买入次数 / 卖出次数 / 买入额·卖出额·净额(万元) / 上榜股。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        name = _clean_cell(_cell(r, 1))
        if not name or name == "-":
            continue
        items.append({
            "date": _clean_cell(_cell(r, 0)),
            "abbr": name,
            "full_name": _clean_cell(_cell(r, 2)),
            "buy_times": _num(_cell(r, 3)),
            "sell_times": _num(_cell(r, 4)),
            "buy_amt_wan": _num(_cell(r, 5)),
            "sell_amt_wan": _num(_cell(r, 6)),
            "net_amt_wan": _num(_cell(r, 7)),
            "stock": _clean_cell(_cell(r, 8)),
        })

    return {
        "view": "lhb_seat_daily",
        "scope": "每日活跃营业部",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_lhb_seat_statistic(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """营业部上榜统计（Phase 17.34，东财 RPT_OPERATEDEPT_LIST_STATISTICS）.

    单视图（标题 ``# 营业部上榜统计 | 近一月``，9 列）：统计周期 / 营业部简称 /
    全称 / 上榜次数 / 动用资金总额·买入·卖出(万元) / 买入·卖出次数。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        name = _clean_cell(_cell(r, 1))
        if not name or name == "-":
            continue
        items.append({
            "cycle": _clean_cell(_cell(r, 0)),
            "abbr": name,
            "full_name": _clean_cell(_cell(r, 2)),
            "onlist_times": _num(_cell(r, 3)),
            "amount_wan": _num(_cell(r, 4)),
            "buy_amt_wan": _num(_cell(r, 5)),
            "buy_times": _num(_cell(r, 6)),
            "sell_amt_wan": _num(_cell(r, 7)),
            "sell_times": _num(_cell(r, 8)),
        })

    return {
        "view": "lhb_seat_statistic",
        "scope": "营业部上榜统计",
        "cycle": _title_segment(md) or (_clean_cell(_cell(rows[0], 0)) if rows else ""),
        "items": items,
        "total": len(items),
    }


def _parse_lhb_seat_return(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """营业部回报排行（Phase 17.34，东财 RPT_RATEDEPT_RETURNT_RANKING）.

    单视图（标题 ``# 营业部回报排行 | 近一月``，18 列）：统计周期 / 营业部简称 /
    全称 + 上榜后 1/2/3/5/10 日三组（平均涨幅 / 上涨概率 / 样本数）。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        name = _clean_cell(_cell(r, 1))
        if not name or name == "-":
            continue
        item: dict[str, Any] = {
            "cycle": _clean_cell(_cell(r, 0)),
            "abbr": name,
            "full_name": _clean_cell(_cell(r, 2)),
        }
        for i, day in enumerate(("1", "2", "3", "5", "10")):
            base = 3 + i * 3
            item[f"avg_increase_{day}d_pct"] = _num(_cell(r, base))
            item[f"rise_prob_{day}d_pct"] = _num(_cell(r, base + 1))
            item[f"sample_{day}d"] = _num(_cell(r, base + 2))
        items.append(item)

    return {
        "view": "lhb_seat_return",
        "scope": "营业部回报排行",
        "cycle": _title_segment(md) or (_clean_cell(_cell(rows[0], 0)) if rows else ""),
        "items": items,
        "total": len(items),
    }


def _parse_margin_stock_hist(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """个股融资融券历史（Phase 17.34，东财 RPTA_WEB_RZRQ_GGMX）.

    单视图（标题 ``# 个股融资融券历史 | 600519``，13 列）：日期 / 融资余额·买入·
    偿还·净买入(元) / 融券余量·余额·卖出量·净卖出(股/元) / 两融余额 / 融资占比 /
    收盘价 / 涨跌幅。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        d = _clean_cell(_cell(r, 0))
        if not d or d == "-":
            continue
        items.append({
            "date": d,
            "rz_ye": _num(_cell(r, 1)),
            "rz_buy": _num(_cell(r, 2)),
            "rz_repay": _num(_cell(r, 3)),
            "rz_net": _num(_cell(r, 4)),
            "rq_vol": _num(_cell(r, 5)),
            "rq_ye": _num(_cell(r, 6)),
            "rq_sell_vol": _num(_cell(r, 7)),
            "rq_net_sell": _num(_cell(r, 8)),
            "rzrq_ye": _num(_cell(r, 9)),
            "rz_pct": _num(_cell(r, 10)),
            "close": _num(_cell(r, 11)),
            "chg_pct": _num(_cell(r, 12)),
        })

    code = str(ticker or "").strip().split(".")[0]
    return {
        "view": "margin_stock_hist",
        "code": code if code.isdigit() and len(code) == 6 else "",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_margin_board_interval(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """融资融券·板块区间明细（Phase 17.35，东财 RPTA_WEB_BKQJYMXN）.

    单视图（标题 ``# 融资融券板块区间 | YYYY-MM-DD | 行业 | 3日``，10 列）：板块名称 /
    融资余额·占比 / 区间融资买入·偿还·净买入(元) / 两融余额 / 融券余额·余量·净卖出。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        board = _clean_cell(_cell(r, 0))
        if not board or board == "-":
            continue
        items.append({
            "board": board,
            "fin_balance": _num(_cell(r, 1)),
            "fin_ratio_pct": _num(_cell(r, 2)),
            "fin_buy": _num(_cell(r, 3)),
            "fin_repay": _num(_cell(r, 4)),
            "fin_netbuy": _num(_cell(r, 5)),
            "margin_balance": _num(_cell(r, 6)),
            "loan_balance": _num(_cell(r, 7)),
            "loan_vol": _num(_cell(r, 8)),
            "loan_netsell": _num(_cell(r, 9)),
        })

    # 标题形态：# 融资融券板块区间 | 2026-11-13 | 行业 | 3日
    segs = [s.strip() for s in (md.strip().splitlines()[0] if md.strip() else "").split("|")]
    return {
        "view": "margin_board_interval",
        "scope": "融资融券板块区间",
        "trade_date": _extract_report_date(md, date or ""),
        "board_type": segs[2] if len(segs) > 2 else "",
        "interval_type": segs[3] if len(segs) > 3 else str(params.get("interval_type") or ""),
        "items": items,
        "total": len(items),
    }


def _parse_stock_trade_statistic(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """全国股票交易统计月度（Phase 17.35，东财 RPT_ECONOMY_STOCK_STATISTICS）.

    单视图（标题 ``# 全国股票交易统计``，13 列）：月份 / 沪市总股本·总市值·成交额·
    成交量·最高·最低 / 深市同构六列。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        month = _clean_cell(_cell(r, 0))
        if not month or month == "-":
            continue
        items.append({
            "month": month,
            "sh_shares": _num(_cell(r, 1)),
            "sh_market_cap": _num(_cell(r, 2)),
            "sh_deal_amount": _num(_cell(r, 3)),
            "sh_volume": _num(_cell(r, 4)),
            "sh_high": _num(_cell(r, 5)),
            "sh_low": _num(_cell(r, 6)),
            "sz_shares": _num(_cell(r, 7)),
            "sz_market_cap": _num(_cell(r, 8)),
            "sz_deal_amount": _num(_cell(r, 9)),
            "sz_volume": _num(_cell(r, 10)),
            "sz_high": _num(_cell(r, 11)),
            "sz_low": _num(_cell(r, 12)),
        })

    return {
        "view": "stock_trade_statistic",
        "scope": "全国股票交易统计",
        "items": items,
        "total": len(items),
    }


def _parse_stock_fund_flow_rank(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """个股资金流排名（Phase 17.35，东财 push2 clist）.

    单视图（标题 ``# 个股资金流排名 | 净流入 | f62``，14 列）：代码 / 名称 / 最新价 /
    涨跌幅 / 主力·超大单·大单·中单·小单 净流入(亿)·净占比(%)。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "price": _num(_cell(r, 2)),
            "change_pct": _num(_cell(r, 3)),
            "main_yi": _num(_cell(r, 4)),
            "main_pct": _num(_cell(r, 5)),
            "super_yi": _num(_cell(r, 6)),
            "super_pct": _num(_cell(r, 7)),
            "big_yi": _num(_cell(r, 8)),
            "big_pct": _num(_cell(r, 9)),
            "mid_yi": _num(_cell(r, 10)),
            "mid_pct": _num(_cell(r, 11)),
            "small_yi": _num(_cell(r, 12)),
            "small_pct": _num(_cell(r, 13)),
        })

    segs = [s.strip() for s in (md.strip().splitlines()[0] if md.strip() else "").split("|")]
    fid_to_key = {"f62": "main", "f66": "super", "f72": "big", "f78": "mid", "f84": "small"}
    return {
        "view": "stock_fund_flow_rank",
        "scope": "个股资金流排名",
        "sort": fid_to_key.get(segs[-1] if segs else "", "main"),
        "order": "asc" if (segs[1] if len(segs) > 1 else "") == "净流出" else "desc",
        "items": items,
        "total": len(items),
    }


def _parse_margin_market_hist(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """融资融券·市场历史（Phase 17.36，东财 RPTA_WEB_RZRQ_LSSH）.

    单视图（标题 ``# 融资融券市场历史 | 沪证``，12 列）：日期 / 融资余额·买入·偿还·
    净买入(元) / 融券余量·余额·卖出量(股·元) / 两融余额 / 融资余额占比 / 指数收盘·涨跌幅。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        d = _clean_cell(_cell(r, 0))
        if not d or d == "-":
            continue
        items.append({
            "date": d,
            "rz_ye": _num(_cell(r, 1)),
            "rz_buy": _num(_cell(r, 2)),
            "rz_repay": _num(_cell(r, 3)),
            "rz_net": _num(_cell(r, 4)),
            "rq_vol": _num(_cell(r, 5)),
            "rq_ye": _num(_cell(r, 6)),
            "rq_sell_vol": _num(_cell(r, 7)),
            "rzrq_ye": _num(_cell(r, 8)),
            "rz_pct": _num(_cell(r, 9)),
            "index_close": _num(_cell(r, 10)),
            "index_chg_pct": _num(_cell(r, 11)),
        })

    segs = [s.strip() for s in (md.strip().splitlines()[0] if md.strip() else "").split("|")]
    market_label = segs[1] if len(segs) > 1 else ""
    market_map = {"沪证": "sh", "深证": "sz", "全市场合计": "total"}
    return {
        "view": "margin_market_hist",
        "scope": "融资融券市场历史",
        "market": market_map.get(market_label, str(params.get("market") or "")),
        "items": items,
        "total": len(items),
    }


def _parse_holder_change_summary(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """股东/高管增减持·市场概况（Phase 17.36，东财 GDSCTJ/GGSCTJ）.

    单视图（标题 ``# 增减持市场概况 | 股东增减持 | 日``，11 列）：日期 / 增持·减持
    金额(万元)·次数 / 净变动金额(万元) / 增持·减持·净变动股数(万股) / 沪深300 收盘·涨跌幅。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        d = _clean_cell(_cell(r, 0))
        if not d or d == "-":
            continue
        items.append({
            "date": d,
            "increase_amt_wan": _num(_cell(r, 1)),
            "increase_times": _num(_cell(r, 2)),
            "decrease_amt_wan": _num(_cell(r, 3)),
            "decrease_times": _num(_cell(r, 4)),
            "net_amt_wan": _num(_cell(r, 5)),
            "increase_shares_wan": _num(_cell(r, 6)),
            "decrease_shares_wan": _num(_cell(r, 7)),
            "net_shares_wan": _num(_cell(r, 8)),
            "hs300_close": _num(_cell(r, 9)),
            "hs300_chg_pct": _num(_cell(r, 10)),
        })

    segs = [s.strip() for s in (md.strip().splitlines()[0] if md.strip() else "").split("|")]
    kind_label = segs[1] if len(segs) > 1 else ""
    period_label = segs[2] if len(segs) > 2 else ""
    return {
        "view": "holder_change_summary",
        "scope": "增减持市场概况",
        "kind": "executive" if kind_label == "高管持股" else "shareholder",
        "period": {"日": "day", "月": "month", "季": "quarter"}.get(period_label, str(params.get("period") or "")),
        "items": items,
        "total": len(items),
    }


def _parse_top_holders(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """十大股东（Phase 17.37，东财 RPT_F10_EH_HOLDERS）.

    单视图（标题 ``# 十大股东 | 600519``，8 列）：报告期 / 排名 / 股东名称 / 股份类型 /
    持股数量(股) / 持股比例(%) / 持股市值(亿) / 持股变动。与 ``free_holders``（十大
    流通股东）互补：含限售股份。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        name = _clean_cell(_cell(r, 2))
        if not name or name == "-":
            continue
        items.append({
            "date": _clean_cell(_cell(r, 0)),
            "rank": _num(_cell(r, 1)),
            "holder_name": name,
            "shares_type": _clean_cell(_cell(r, 3)),
            "hold_num": _num(_cell(r, 4)),
            "hold_ratio_pct": _num(_cell(r, 5)),
            "mkt_cap_yi": _num(_cell(r, 6)),
            "change": _clean_cell(_cell(r, 7)),
        })

    code = str(ticker or "").strip().split(".")[0]
    return {
        "view": "top_holders",
        "scope": "十大股东",
        "code": code if code.isdigit() and len(code) == 6 else "",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }

def _parse_tick_big_trades(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """大笔成交复盘（Phase 17.68，腾讯 T-1 分笔归档）.

    单视图（标题 ``# 大笔成交复盘 | sh600519``，5 列）：时间 / 方向 / 价格 /
    成交量(手) / 成交额(万)，按时间倒序。threshold 参数回传供面板展示。
    """
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []
    for r in rows:
        t = _clean_cell(_cell(r, 0))
        if not t or t == "-":
            continue
        items.append({
            "time": t,
            "side": _clean_cell(_cell(r, 1)),
            "price": _num(_cell(r, 2)),
            "vol": _num(_cell(r, 3)),
            "amount_wan": _num(_cell(r, 4)),
        })

    segs = [s.strip() for s in (md.strip().splitlines()[0] if md.strip() else "").split("|")]
    code = segs[1] if len(segs) > 1 else ""
    return {
        "view": "tick_big_trades",
        "scope": "大笔成交复盘",
        "code": code.split("600")[0] and code.lstrip("shzbj") or "",
        "threshold": params.get("threshold"),
        "items": items,
        "total": len(items),
    }


def _parse_org_survey(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """机构调研明细（Phase 17.20，东财 RPT_ORG_SURVEY）.

    表头 8 列: 代码 | 简称 | 调研机构 | 机构类型 | 调研日期 | 公告日期 |
    接待方式 | 接待地点
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "org": _clean_cell(_cell(r, 2)),
            "org_type": _clean_cell(_cell(r, 3)),
            "survey_date": _clean_cell(_cell(r, 4)),
            "notice_date": _clean_cell(_cell(r, 5)),
            "receive_way": _clean_cell(_cell(r, 6)),
            "receive_place": _clean_cell(_cell(r, 7)),
        })
    return {
        "view": "org_survey",
        "trade_date": _extract_report_date(md, date or ""),
        "items": items,
        "total": len(items),
    }


def _parse_national_hold(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """国家队 / 重要机构持股（Phase 17.12，东财 gjdcg 域）.

    四视图由标题反解：
    ``# 国家队持股概览 | 2026-06-30``（3 列：主体/持股市值(亿元)/占总市值比例(%)）/
    ``# 国家队持有个股 | 2026-06-30``（9 列）/
    ``# 国家队持股行业分布 | 2026-06-30``（7 列）/
    ``# 国家队持股机构统计 | 2026-06-30``（8 列）。
    """
    view = "stocks"
    for raw in md.splitlines():
        line = raw.strip()
        if not line.startswith("# "):
            continue
        if "概览" in line:
            view = "summary"
        elif "行业分布" in line:
            view = "industry"
        elif "机构统计" in line:
            view = "orgs"
        elif "个股" in line:
            view = "stocks"
        break

    trade_date = _extract_report_date(md, date or "")
    _, rows = _md_table_rows(md)
    items: list[dict[str, Any]] = []

    if view == "summary":
        for r in rows:
            subject = _clean_cell(_cell(r, 0))
            if not subject or subject == "-":
                continue
            items.append({
                "subject": subject,
                "hold_cap": _num(_cell(r, 1)),
                "cap_ratio_pct": _num(_cell(r, 2)),
            })
    elif view == "stocks":
        for r in rows:
            code = _clean_cell(_cell(r, 0))
            if not code or code == "-":
                continue
            items.append({
                "code": code,
                "name": _clean_cell(_cell(r, 1)),
                "org_num": _num(_cell(r, 2)),
                "shares": _num(_cell(r, 3)),
                "hold_cap": _num(_cell(r, 4)),
                "shares_ratio_pct": _num(_cell(r, 5)),
                "shares_change": _num(_cell(r, 6)),
                "cap_change": _num(_cell(r, 7)),
                "ratio_change": _num(_cell(r, 8)),
            })
    elif view == "industry":
        for r in rows:
            name = _clean_cell(_cell(r, 0))
            if not name or name == "-":
                continue
            items.append({
                "industry": name,
                "avg_shares_ratio_pct": _num(_cell(r, 1)),
                "hold_count": _num(_cell(r, 2)),
                "industry_count": _num(_cell(r, 3)),
                "shares": _num(_cell(r, 4)),
                "hold_cap": _num(_cell(r, 5)),
                "industry_cap": _num(_cell(r, 6)),
            })
    else:  # orgs
        for r in rows:
            name = _clean_cell(_cell(r, 0))
            if not name or name == "-":
                continue
            items.append({
                "holder": name,
                "hold_count": _num(_cell(r, 1)),
                "shares": _num(_cell(r, 2)),
                "hold_cap": _num(_cell(r, 3)),
                "shares_ratio_pct": _num(_cell(r, 4)),
                "shares_change": _num(_cell(r, 5)),
                "cap_change": _num(_cell(r, 6)),
                "avg_shares_ratio_pct": _num(_cell(r, 7)),
            })

    return {
        "view": view,
        "trade_date": trade_date,
        "items": items,
        "total": len(items),
    }


def _parse_stock_comment(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """千股千评（Phase 17.07，东财 RPT_DMSK_TS_STOCKNEW）.

    表头 12 列: 代码 | 简称 | 最新价 | 涨跌幅 | 换手率 | 市盈率 | 主力成本 |
    机构参与度 | 综合得分 | 目前排名 | 上升 | 关注指数
    个股模式逐日（报告期降序）；市场模式最新交易日按 RANK 升序。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "close_price": _num(_cell(r, 2)),
            "change_pct": _num(_cell(r, 3)),
            "turnover_pct": _num(_cell(r, 4)),
            "pe_dynamic": _num(_cell(r, 5)),
            "prime_cost": _num(_cell(r, 6)),
            "org_participate_pct": _num(_cell(r, 7)),
            "total_score": _num(_cell(r, 8)),
            "rank": _num(_cell(r, 9)),
            "rank_up": _num(_cell(r, 10)),
            "focus": _num(_cell(r, 11)),
        })
    return {"items": items, "total": len(items)}


def _parse_core_themes(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """核心题材（Phase 17.05，东财 F10 CoreConception）— 双节解析.

    所属板块（板块|精准匹配|板块排名） / 核心题材（题材|分类|内容）
    → ``{boards, themes}``；内容后端已截断至 120 字符。
    """
    sections: dict[str, list[dict[str, Any]]] = {"boards": [], "themes": []}
    key_map = {"所属板块": "boards", "核心题材": "themes"}
    current: str | None = None
    for raw in md.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            current = key_map.get(line[3:].strip())
            continue
        if current is None or "|" not in line:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        first = _clean_cell(_cell(cells, 0))
        if first == "-" or first in ("板块", "题材"):
            continue  # header rows
        if current == "boards":
            sections["boards"].append({
                "board_name": first,
                "is_precise": _clean_cell(_cell(cells, 1)),
                "board_rank": _num(_cell(cells, 2)),
            })
        else:
            sections["themes"].append({
                "keyword": first,
                "classification": _clean_cell(_cell(cells, 1)),
                "content": _clean_cell(_cell(cells, 2)),
            })
    return {
        "boards": {"items": sections["boards"], "total": len(sections["boards"])},
        "themes": {"items": sections["themes"], "total": len(sections["themes"])},
    }


def _parse_stock_notices(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """公司公告（Phase 12.04，np-anotice 个股公告流）.

    表头: 公告日 | 分类 | 标题
    """
    _, rows = _md_table_rows(md)
    items = [
        {
            "notice_date": _cell(r, 0),
            "column_name": _cell(r, 1),
            "title": _cell(r, 2),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _parse_research_reports(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """研报流（Phase 12.05，reportapi 研究报告）.

    个股模式表头: 研报日期 | 券商 | 评级 | 分析师 | 标题
    全市场模式表头: 研报日期 | 券商 | 评级 | 分析师 | 正股代码 | 正股简称 | 标题
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        if len(r) >= 7:
            item = {
                "publish_date": _cell(r, 0),
                "org_name": _cell(r, 1),
                "rating": _cell(r, 2),
                "researcher": _cell(r, 3),
                "stock_code": _cell(r, 4),
                "stock_name": _cell(r, 5),
                "title": _cell(r, 6),
            }
        else:
            item = {
                "publish_date": _cell(r, 0),
                "org_name": _cell(r, 1),
                "rating": _cell(r, 2),
                "researcher": _cell(r, 3),
                "title": _cell(r, 4),
            }
        items.append(item)
    return {"items": items, "total": len(items)}


def _walk_md_tables(md: str) -> list[list[list[str]]]:
    """提取 markdown 中**全部**管道表（_md_table_rows 只取第一张）。

    返回按出现顺序的表列表，每张表为行列表（分隔行已剔除）。
    """
    import re

    tables: list[list[list[str]]] = []
    cur: list[list[str]] = []
    for line in md.split("\n"):
        t = line.strip()
        if t.startswith("|") and t.endswith("|"):
            if re.match(r"^\|[\s\-:|]+\|$", t):
                continue
            cur.append([c.strip() for c in t.strip("|").split("|")])
        elif cur:
            tables.append(cur)
            cur = []
    if cur:
        tables.append(cur)
    return tables


def _parse_macro_gdp(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """GDP 宏观数据（Phase 13 批次，三表 → MacroAnalysisPanel 转置格式）.

    趋势表 5 列: 季度 | GDP(亿元) | 第一产业 | 第二产业 | 第三产业
    增速表 2 列: 季度 | 同比增长%
    结构表 4 列: 季度 | 第一产业% | 第二产业% | 第三产业%

    返回 ``{"gdp": {"trend": [...], "growth": [...], "structure": [...]}}``
    —— 既有 MacroAnalysisPanel 的消费形状（季度为列、指标为行的通达信式视图）。
    无趋势数据时返回 ``{}``（前端回落 rawMd）。
    """
    trend: list[dict[str, Any]] = []
    growth: list[dict[str, Any]] = []
    structure: list[dict[str, Any]] = []
    for table in _walk_md_tables(md):
        if not table:
            continue
        width = len(table[0])
        for r in table[1:]:
            quarter = _cell(r, 0)
            if not quarter:
                continue
            if width == 5:
                trend.append({
                    "quarter": quarter,
                    "gdp": _num(_cell(r, 1)),
                    "primary": _num(_cell(r, 2)),
                    "secondary": _num(_cell(r, 3)),
                    "tertiary": _num(_cell(r, 4)),
                })
            elif width == 2:
                growth.append({"quarter": quarter, "gdp_growth": _num(_cell(r, 1))})
            elif width == 4:
                structure.append({
                    "quarter": quarter,
                    "primary_pct": _num(_cell(r, 1)),
                    "secondary_pct": _num(_cell(r, 2)),
                    "tertiary_pct": _num(_cell(r, 3)),
                })
    if not trend:
        return {}
    return {"gdp": {"trend": trend, "growth": growth, "structure": structure}}


def _parse_macro_dict_lines(md: str) -> list[dict[str, Any]]:
    """解析 "- {'k': v, ...}" 形式的 dict 行列表（CPI/PMI 格式）。"""
    import ast

    items: list[dict[str, Any]] = []
    for line in md.split("\n"):
        t = line.strip()
        if not (t.startswith("- {") and t.endswith("}")):
            continue
        try:
            data = ast.literal_eval(t[2:])
        except (ValueError, SyntaxError):
            continue
        if isinstance(data, dict):
            items.append(data)
    return items


def _parse_macro_cpi(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """CPI 宏观数据（Phase 13 批次，月度 dict 行）.

    行格式: - {'商品': ..., '日期': 'YYYY-MM-DD', '今值': x, '前值': y}
    """
    items = [
        {
            "date": str(d.get("日期", "-") or "-"),
            "value": _num(str(d.get("今值", "")) if d.get("今值") is not None else ""),
            "prev": _num(str(d.get("前值", "")) if d.get("前值") is not None else ""),
        }
        for d in _parse_macro_dict_lines(md)
    ]
    return {"items": items, "total": len(items)}


def _parse_fund_purchase(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """基金发行列表 → 保留上游字段的结构化行，并满足 FundDataPanel 契约。"""
    import re

    headers, rows = _md_table_rows(md)
    items = []
    for row in rows:
        if len(row) < 7:
            continue
        offset = 1 if row and row[0] == "" else 0
        code = _clean_cell(_cell(row, offset))
        if code == "-" or not code.isdigit():
            continue
        name = _clean_cell(_cell(row, offset + 1))
        fund_type = _clean_cell(_cell(row, offset + 2))
        nav = _clean_cell(_cell(row, offset + 3))
        subscribe = _clean_cell(_cell(row, offset + 5))
        redeem = _clean_cell(_cell(row, offset + 6))
        fee = _clean_cell(_cell(row, offset + 10 if len(headers) - offset > 10 else offset + 6))
        items.append({
            "code": code,
            "name": name,
            "type": fund_type,
            "nav": nav if nav == "-" else (_num(nav) if _num(nav) is not None else nav),
            "subscribe_status": subscribe,
            "redeem_status": redeem,
            "next_open": _clean_cell(_cell(row, offset + 7 if len(headers) - offset > 7 else offset + 6)),
            "fee_rate": fee if fee == "-" else (_num(fee) if _num(fee) is not None else fee),
        })
    total_match = re.search(r"共\s*([\d,]+)\s*只", md)
    total = int(total_match.group(1).replace(",", "")) if total_match else len(items)
    issuing = [item for item in items if "暂停" in item["subscribe_status"] or "暂停" in item["redeem_status"]]
    upcoming = [item for item in items if item["next_open"] != "-"]
    return {"items": items, "all": items, "issuing": issuing, "upcoming": upcoming, "total": total}


def _parse_fund_sections(md: str) -> dict[str, Any]:
    """Parse sectioned fund markdown, retaining each table's source columns."""
    import re

    sections: dict[str, list[dict[str, str]]] = {}
    current = "items"
    lines = md.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        if line.startswith("## "):
            current = line[3:].strip()
            sections.setdefault(current, [])
            index += 1
            continue
        if "|" not in line or line.startswith("#"):
            index += 1
            continue
        headers = [part.strip() for part in line.strip("|").split("|")]
        index += 1
        if index < len(lines) and "|" in lines[index] and all(
            set(part.strip()) <= {"-", ":", " "} for part in lines[index].strip().strip("|").split("|")
        ):
            index += 1
        while index < len(lines) and "|" in lines[index]:
            values = [part.strip() for part in lines[index].strip().strip("|").split("|")]
            if len(values) == len(headers):
                sections.setdefault(current, []).append(dict(zip(headers, values)))
            index += 1
    return sections


def _parse_fund_announcement(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    sections = _parse_fund_sections(md)
    return {"sections": sections, **sections, "total": sum(map(len, sections.values()))}


def _parse_fund_scale(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    sections = _parse_fund_sections(md)
    items = sections.get("items", [])
    return {"items": items, "by_type": items, "total": len(items)}


def _parse_fund_open_info(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    sections = _parse_fund_sections(md)
    items = sections.get("items", [])
    total_match = __import__("re").search(r"共\s*([\d,]+)\s*只", md)
    total = int(total_match.group(1).replace(",", "")) if total_match else len(items)
    return {"items": items, "total": total}


def _parse_investment_calendar(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """投资日历（Phase 13 批次，InvestmentCalendarPanel 契约）.

    后端按事件类型分组，组头形如 ``首发新股上市（共 N 条记录）``；数据行以两空格
    缩进，表头行不缩进——以此区分表头与行。返回五组事件。
    """
    import re

    group_map = {
        "首发新股上市": "ipo_listing",
        "首发新股发行": "ipo_declaration",
        "沪深停复牌": "suspension_resumption",
        "特别处理": "special_treatment",
        "限售解禁": "lockup_expiry",
    }
    result: dict[str, Any] = {
        "date": date,
        "ipo_listing": [],
        "ipo_declaration": [],
        "suspension_resumption": [],
        "special_treatment": [],
        "lockup_expiry": [],
    }
    date_match = re.search(r"投资日历\s*\|\s*([\d-]+)", md)
    if date_match:
        result["date"] = date_match.group(1)

    current: str | None = None
    for raw in md.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        for keyword, key in group_map.items():
            if keyword in line and "共" in line:
                current = key
                break
        if "|" not in line:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if current is None:
            continue
        code = _clean_cell(_cell(cells, 0))
        # Header / separator rows carry label text or dashes, not a real code;
        # note the cached markdown is box-converted and loses its indentation,
        # so we key off content rather than leading whitespace.
        if code == "-" or "代码" in code or set(code) <= {"-", ":"}:
            continue
        name = _clean_cell(_cell(cells, 1))
        event: dict[str, Any] = {"code": code, "name": name}
        if current in ("ipo_listing", "ipo_declaration", "special_treatment"):
            event["description"] = _clean_cell(_cell(cells, 2))
        elif current == "suspension_resumption":
            event["suspend_date"] = _clean_cell(_cell(cells, 2))
            event["resume_date"] = _clean_cell(_cell(cells, 3))
            event["description"] = _clean_cell(_cell(cells, 4))
            event["reason"] = _clean_cell(_cell(cells, 5))
        elif current == "lockup_expiry":
            event["date"] = _clean_cell(_cell(cells, 2))
            event["quantity_wan"] = _num(_cell(cells, 3))
            event["ratio_pct"] = _num(_cell(cells, 4))
            event["reason"] = _clean_cell(_cell(cells, 5))
        result[current].append(event)
    return result


def _parse_seat_activity(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """席位活跃度（Phase 13 批次）.

    表头 7 列: 序号 | 营业部名称 | 龙虎榜成交额(万) | 上榜次数 | 买入额(万) |
    卖出额(万) | 净买入额(万)
    """
    import re

    period_match = re.search(r"周期[:：]\s*(\S+)", md)
    period = period_match.group(1) if period_match else str(params.get("period", "1个月"))
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        name = _clean_cell(_cell(r, 1))
        if not name or name == "-":
            continue
        items.append({
            "name": name,
            "turnover_wan": _num(_cell(r, 2)),
            "appear_count": _num(_cell(r, 3)),
            "buy_amount_wan": _num(_cell(r, 4)),
            "sell_amount_wan": _num(_cell(r, 5)),
            "net_buy_wan": _num(_cell(r, 6)),
        })
    return {"period": period, "items": items, "total": len(items)}


def _parse_stock_activity(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """股票活跃度（Phase 13 批次）.

    表头 6 列: 序号 | 证券代码 | 证券简称 | 最近上榜日 | 龙虎榜成交额(万) | 上榜次数
    """
    import re

    period_match = re.search(r"周期[:：]\s*(\S+)", md)
    period = period_match.group(1) if period_match else str(params.get("period", "1个月"))
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 1))
        if not code or code == "-":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 2)),
            "last_appear_date": _clean_cell(_cell(r, 3)),
            "turnover_wan": _num(_cell(r, 4)),
            "appear_count": _num(_cell(r, 5)),
        })
    return {"period": period, "items": items, "total": len(items)}


def _parse_industry_chain_categories(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """产业链分类树 → ``{categories: {大类: [子类]}, count}``（IndustryChainPanel 契约）."""
    categories: dict[str, list[str]] = {}
    current: str | None = None
    for raw in md.splitlines():
        line = raw.strip()
        if line.startswith("## ") or line.startswith("### "):
            name = line.split(" ", 1)[1].strip()
            # Overview nests the tree under "## 分类"; the card sections are
            # not categories — stop collecting there.
            import re as _re
            if _re.match(r"^分类(\s|\()", name) or name in ("hot", "new", "all", "分类"):
                current = None
                continue
            current = name
            categories.setdefault(current, [])
            continue
        if line.startswith("- ") and current is not None:
            categories[current].append(line[2:].strip())
    return {
        "categories": categories,
        "count": len(categories),
        "total": sum(len(v) for v in categories.values()),
    }


def _parse_industry_chain_chains(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """产业链卡片（hot/new/all）→ IndustryChainPanel 契约 ``{hot,new,all}``."""
    import re

    result: dict[str, Any] = {"hot": [], "new": [], "all": []}
    current: str | None = None
    for raw in md.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            current = line[3:].strip()
            continue
        m = re.match(r"-\s+(.+?)\s*\(\s*([+-]?[\d.]+)%\s*\)", line)
        if m and current in result:
            result[current].append({
                "name": m.group(1).strip(),
                "change_pct": float(m.group(2)),
                "has_data": True,
            })
    result["total"] = sum(len(result[k]) for k in ("hot", "new", "all"))
    return result


def _parse_industry_chain_overview(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """产业链聚合 → ``{categories: {...}, chains: {...}}``（IndustryChainPanel 契约）."""
    return {
        "categories": _parse_industry_chain_categories(md, ticker, date, params),
        "chains": _parse_industry_chain_chains(md, ticker, date, params),
    }


def _parse_industry_list(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """行业板块列表 → IndustryDataPanel 契约（total_market_cap 存元）."""
    import re

    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        name = _clean_cell(_cell(r, 0))
        if not name or name == "-":
            continue
        up_count, down_count = 0, 0
        ratio = _clean_cell(_cell(r, 4))
        if "/" in ratio:
            a, b = ratio.split("/", 1)
            up_count = int(_num(a) or 0)
            down_count = int(_num(b) or 0)
        items.append({
            "name": name,
            "change_pct": _num(_cell(r, 1)),
            "total_market_cap": _parse_cn_quantity(_cell(r, 2)),
            "turnover_rate": _num(_cell(r, 3)),
            "up_count": up_count,
            "down_count": down_count,
        })
    total_match = re.search(r"共\s*([\d,]+)\s*个", md)
    total = int(total_match.group(1).replace(",", "")) if total_match else len(items)
    return {"industries": items, "items": items, "total": total}


def _parse_industry_commodity(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """商品价格 → IndustryDataPanel 契约 ``{commodities:[{name,unit,price,change,change_pct,history}]}``."""
    import re

    commodities: list[dict[str, Any]] = []
    lines = md.splitlines()
    current: dict[str, Any] | None = None
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        m = re.match(r"#{2,3}\s+(.+?)\s*\(([^)]*)\)\s*$", line)
        if m:
            name = m.group(1).strip()
            if name in ("行业分类", "商品价格"):
                i += 1
                continue
            current = {
                "name": name,
                "unit": m.group(2).strip(),
                "price": None,
                "change": None,
                "change_pct": None,
                "history": [],
            }
            commodities.append(current)
            i += 1
            continue
        pm = re.match(
            r"价格[:：]\s*(\S+)\s+涨跌[:：]\s*([+-]?[\d.]+)\s*\(\s*([+-]?[\d.]+)%\s*\)",
            line,
        )
        if pm and current is not None:
            current["price"] = _num(pm.group(1))
            current["change"] = float(pm.group(2))
            current["change_pct"] = float(pm.group(3))
            i += 1
            continue
        if current is not None and line.startswith("| 日期"):
            i += 2  # header + separator
            while i < len(lines) and "|" in lines[i]:
                cells = [c.strip() for c in lines[i].strip("|").split("|")]
                if len(cells) >= 4 and _clean_cell(cells[0]) != "-":
                    current["history"].append({
                        "date": _clean_cell(cells[0]),
                        "price": _num(cells[1]),
                        "change": _num(cells[2]),
                        "change_pct": _num(cells[3]),
                    })
                i += 1
            continue
        i += 1
    return {"commodities": commodities, "items": commodities, "total": len(commodities)}


def _parse_industry_data_overview(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """行业数据聚合 → ``{list:{categories}, commodity:{commodities}}``（IndustryDataPanel 契约）."""
    categories: list[str] = []
    in_cats = False
    for raw in md.splitlines():
        line = raw.strip()
        if line.startswith("## 行业分类"):
            in_cats = True
            continue
        if line.startswith("## "):
            in_cats = False
            continue
        if in_cats and line.startswith("- "):
            categories.append(line[2:].strip())
    commodities = _parse_industry_commodity(md, ticker, date, params)["commodities"]
    return {
        "list": {"categories": categories},
        "categories": categories,
        "commodity": {"commodities": commodities},
        "total": len(categories),
    }


def _parse_industry_detail(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """行业详情 → ``{name, stocks:[...], history:[...]}``（保留原始条目文本）."""
    import re

    name_match = re.search(r"#\s*(.+?)\s*行业详情", md)
    name = name_match.group(1).strip() if name_match else str(params.get("name", ""))
    stocks: list[str] = []
    history: list[str] = []
    current: list[str] | None = None
    for raw in md.splitlines():
        line = raw.strip()
        if line.startswith("## 成分股"):
            current = stocks
            continue
        if line.startswith("## 近期走势"):
            current = history
            continue
        if current is not None and line.startswith("- "):
            current.append(line[2:].strip())
    return {
        "name": name,
        "stocks": stocks,
        "history": history,
        "total": len(stocks),
    }


def _parse_company_name_changes(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """公司更名记录（Phase 13 批次，深交所真源）.

    表头 6 列: 序号 | 变更日期 | 证券代码 | 证券简称 | 变更前 | 变更后
    """
    import re

    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 2))
        if not code or code == "-":
            continue
        items.append({
            "change_date": _clean_cell(_cell(r, 1)),
            "code": code,
            "name": _clean_cell(_cell(r, 3)),
            "before": _clean_cell(_cell(r, 4)),
            "after": _clean_cell(_cell(r, 5)),
        })
    source_match = re.search(r"（([^，]+)，仅覆盖深市证券）", md)
    total_match = re.search(r"共\s*([\d,]+)\s*条更名记录", md)
    return {
        "source_symbol": source_match.group(1) if source_match else "简称变更",
        "items": items,
        "total": int(total_match.group(1).replace(",", "")) if total_match else len(items),
    }


def _parse_st_changes(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """ST 变更记录（Phase 13 批次，深交所简称变更派生）.

    表头 7 列: 序号 | 变更日期 | 证券代码 | 证券简称 | 变更前简称 | 变更后简称 | 方向
    """
    import re

    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 2))
        if not code or code == "-":
            continue
        items.append({
            "change_date": _clean_cell(_cell(r, 1)),
            "code": code,
            "name": _clean_cell(_cell(r, 3)),
            "before": _clean_cell(_cell(r, 4)),
            "after": _clean_cell(_cell(r, 5)),
            "direction": _clean_cell(_cell(r, 6)),
        })
    total_match = re.search(r"共\s*([\d,]+)\s*条ST变更记录", md)
    return {
        "items": items,
        "total": int(total_match.group(1).replace(",", "")) if total_match else len(items),
    }


def _parse_survey_interaction(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """机构调研（Phase 13 批次）.

    表头 13 列: 序号 | 证券代码 | 证券简称 | 所属行业 | 最新调研日 |
    近一月调研 | 近三月调研 | 近半年调研 | 近一月机构 | 近三月机构 |
    近半年机构 | 最新价 | 涨跌幅%
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 1))
        if not code or code == "-":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 2)),
            "industry": _clean_cell(_cell(r, 3)),
            "last_survey_date": _clean_cell(_cell(r, 4)),
            "survey_1m": _num(_cell(r, 5)),
            "survey_3m": _num(_cell(r, 6)),
            "survey_6m": _num(_cell(r, 7)),
            "inst_1m": _num(_cell(r, 8)),
            "inst_3m": _num(_cell(r, 9)),
            "inst_6m": _num(_cell(r, 10)),
            "price": _num(_cell(r, 11)),
            "change_pct": _num(_cell(r, 12)),
        })
    return {"items": items, "total": len(items)}


def _parse_market_statistics(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """市场统计三节 → ``{scale, turnover, investors}``（各含 items）."""
    sections: dict[str, list[dict[str, Any]]] = {
        "scale": [], "turnover": [], "investors": [],
    }
    key_map = {
        "市场规模统计": "scale",
        "成交概况": "turnover",
        "投资者情况": "investors",
    }
    current: str | None = None
    for raw in md.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            head = line[3:].strip()
            current = None
            for prefix, key in key_map.items():
                if head.startswith(prefix):
                    current = key
                    break
            continue
        if current is None or "|" not in line:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        first = _clean_cell(_cell(cells, 0))
        if first == "-" or "交易所" in first or first.startswith("市场") or first.startswith("月份"):
            continue  # header / separator rows
        if current == "scale":
            sections["scale"].append({
                "exchange": first,
                "listed_stocks": _num(_cell(cells, 1)),
                "listed_companies": _num(_cell(cells, 2)),
                "market_cap_yi": _num(_cell(cells, 3)),
                "float_cap_yi": _num(_cell(cells, 4)),
                "float_shares_yi": _num(_cell(cells, 5)),
                "pe_avg": _num(_cell(cells, 6)),
                "pe_star": _num(_cell(cells, 7)),
            })
        elif current == "turnover":
            sections["turnover"].append({
                "market": first,
                "variety": _clean_cell(_cell(cells, 1)),
                "count": _num(_cell(cells, 2)),
                "amount_yi": _num(_cell(cells, 3)),
            })
        else:
            sections["investors"].append({
                "month": first,
                "new_investors_wan": _num(_cell(cells, 1)),
                "total_investors_wan": _num(_cell(cells, 2)),
                "a_account_wan": _num(_cell(cells, 3)),
                "total_cap_yi": _num(_cell(cells, 4)),
                "avg_cap_wan": _num(_cell(cells, 5)),
            })
    return {
        "scale": {"items": sections["scale"], "total": len(sections["scale"])},
        "turnover": {"items": sections["turnover"], "total": len(sections["turnover"])},
        "investors": {"items": sections["investors"], "total": len(sections["investors"])},
    }


def _parse_futures_position(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """股指期货持仓龙虎榜 → ``{variety, date, contracts:[{symbol, volume/long/short}]}``."""
    import re

    variety = str(params.get("contract", "IF"))
    variety_match = re.search(r"品种[:：]\s*(\S+)", md)
    if variety_match:
        variety = variety_match.group(1)
    date_match = re.search(r"\|\s*(\d{4}-\d{2}-\d{2})\s*$", md.splitlines()[0] if md else "")
    anchor = date_match.group(1) if date_match else date

    kind_map = {
        "成交量龙虎榜": "volume",
        "多头持仓龙虎榜": "long",
        "空头持仓龙虎榜": "short",
    }
    contracts: list[dict[str, Any]] = []
    contract: dict[str, Any] | None = None
    kind: str | None = None
    for raw in md.splitlines():
        line = raw.strip()
        if line.startswith("## 合约"):
            contract = {"symbol": line.replace("## 合约", "").strip()}
            contracts.append(contract)
            kind = None
            continue
        if line.startswith("### "):
            head = line[4:].strip()
            kind = kind_map.get(head)
            if contract is not None and kind is not None and kind not in contract:
                contract[kind] = {"items": [], "total": None}
            continue
        if contract is None or kind is None or "|" not in line:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 4:
            continue
        first = _clean_cell(cells[0])
        if first.startswith("名次"):
            continue
        entry = {
            "rank": None if first == "本日合计" else (_num(first)),
            "member": _clean_cell(cells[1]),
            "value": _num(cells[2]),
            "change": _num(cells[3]),
        }
        if first == "本日合计":
            contract[kind]["total"] = {
                "rank": None,
                "member": "本日合计",
                "value": entry["value"],
                "change": entry["change"],
            }
        else:
            contract[kind]["items"].append(entry)
    return {"variety": variety, "date": anchor, "contracts": contracts, "total": len(contracts)}


def _parse_consensus_estimate(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """机构一致预期（工单 17 余项，RPT_WEB_RESPREDICT）.

    表头 14 列: 证券代码 | 证券简称 | 评级机构数 | 买入 | 增持 | 中性 | 减持 |
    卖出 | 目标价低(元) | 目标价高(元) | 年度1 | EPS1(元) | 年度2 | EPS2(元)
    年度单元格形如 ``2026E``（A=实际 / E=预测）。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 0))
        if not code or code == "-":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 1)),
            "rating_org_num": _num(_cell(r, 2)),
            "rating_buy": _num(_cell(r, 3)),
            "rating_add": _num(_cell(r, 4)),
            "rating_neutral": _num(_cell(r, 5)),
            "rating_reduce": _num(_cell(r, 6)),
            "rating_sale": _num(_cell(r, 7)),
            "aim_price_min": _num(_cell(r, 8)),
            "aim_price_max": _num(_cell(r, 9)),
            "year1": _clean_cell(_cell(r, 10)),
            "eps1": _num(_cell(r, 11)),
            "year2": _clean_cell(_cell(r, 12)),
            "eps2": _num(_cell(r, 13)),
        })
    return {"items": items, "total": len(items)}


def _parse_hk_ipo(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """港股新股（工单 08 真源 aastocks，双分区）.

    招股中 8 列: 代码 | 名称 | 行业 | 招股价 | 每手股数 | 入场费(港元) |
    招股截止日 | 上市日期（代码为 5 位港股码，如 01256）
    已上市 5 列: 上市日期 | 代码 | 名称 | 上市价 | 超额倍数
    衍生权证行已在数据端过滤。
    """
    section: str | None = None
    subscribing: list[dict[str, Any]] = []
    listed: list[dict[str, Any]] = []
    for raw in md.splitlines():
        line = raw.strip()
        if line.startswith("## 招股中"):
            section = "sub"
            continue
        if line.startswith("## 已上市"):
            section = "listed"
            continue
        if section is None or "|" not in line or line.startswith("#"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        first = _clean_cell(_cell(cells, 0))
        if first == "-" or not first[:1].isdigit():
            continue  # 表头行
        code_match = first
        if section == "sub":
            subscribing.append({
                "code": code_match,
                "name": _clean_cell(_cell(cells, 1)),
                "industry": _clean_cell(_cell(cells, 2)),
                "price_range": _clean_cell(_cell(cells, 3)),
                "lot_size": _num(_cell(cells, 4)),
                "entry_fee": _num(_cell(cells, 5)),
                "deadline": _clean_cell(_cell(cells, 6)),
                "listing_date": _clean_cell(_cell(cells, 7)),
            })
        else:
            listed.append({
                "listing_date": first,
                "code": _clean_cell(_cell(cells, 1)),
                "name": _clean_cell(_cell(cells, 2)),
                "offer_price": _num(_cell(cells, 3)),
                "oversubscription": _num(_cell(cells, 4)),
            })
    return {
        "subscribing": subscribing,
        "listed": listed,
        "items": subscribing + listed,
        "total": len(subscribing) + len(listed),
    }


def _parse_macro_pmi(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """PMI 宏观数据（Phase 13 批次，季度 dict 行）.

    行格式: - {'季度': ..., '企业景气指数-指数': x, '企业景气指数-同比': y,
    '企业景气指数-环比': z}
    """
    items = [
        {
            "quarter": str(d.get("季度", "-") or "-"),
            "index": _num(str(d.get("企业景气指数-指数")) if d.get("企业景气指数-指数") is not None else ""),
            "yoy": _num(str(d.get("企业景气指数-同比")) if d.get("企业景气指数-同比") is not None else ""),
            "mom": _num(str(d.get("企业景气指数-环比")) if d.get("企业景气指数-环比") is not None else ""),
        }
        for d in _parse_macro_dict_lines(md)
    ]
    return {"items": items, "total": len(items)}



def _clean_cell(raw: str) -> str:
    """空占位（-/--/—/N/A/NA/nan/空）统一归一为 "-"。"""
    t = (raw or "").strip()
    return "-" if t in ("", "-", "--", "—", "N/A", "NA", "nan") else t


def _parse_ipo_declaration(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """新股发行预告（Phase 13 批次，IpoCenterPanel 契约）.

    表头 11 列: 序号 | 证券代码 | 证券简称 | 申购日期 | 申购代码 | 申购价(元) |
    发行量(万) | 网上发行量(万) | 申购上限(万) | 市盈率(摊薄) | 中签号公布日
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 1))
        if not code or code == "-":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 2)),
            "subscribe_date": _clean_cell(_cell(r, 3)),
            "subscribe_code": _clean_cell(_cell(r, 4)),
            "price": _num(_clean_cell(_cell(r, 5))),
            "volume_wan": _num(_clean_cell(_cell(r, 6))),
            "online_volume_wan": _num(_clean_cell(_cell(r, 7))),
            "subscribe_limit_wan": _num(_clean_cell(_cell(r, 8))),
            "pe_ratio": _num(_clean_cell(_cell(r, 9))),
            "lottery_date": _clean_cell(_cell(r, 10)),
        })
    return {"items": items, "total": len(items)}


def _parse_ipo_listing(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """新股上市预告（Phase 13 批次，IpoCenterPanel 契约）.

    表头 10 列: 序号 | 证券代码 | 证券简称 | 上市日期 | 发行价(元) | 发行量(万) |
    网上发行量(万) | 市盈率(摊薄) | 申购日期 | 中签率%
    注意: ``win_rate`` 后端为百分数（1.3361），存小数（0.013361）供面板 ×100 显示。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 1))
        if not code or code == "-":
            continue
        win_raw = _num(_clean_cell(_cell(r, 9)))
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 2)),
            "listing_date": _clean_cell(_cell(r, 3)),
            "price": _num(_clean_cell(_cell(r, 4))),
            "volume_wan": _num(_clean_cell(_cell(r, 5))),
            "online_volume_wan": _num(_clean_cell(_cell(r, 6))),
            "pe_ratio": _num(_clean_cell(_cell(r, 7))),
            "subscribe_date": _clean_cell(_cell(r, 8)),
            "win_rate": None if win_raw is None else win_raw / 100.0,
        })
    return {"items": items, "total": len(items)}



def _parse_cn_quantity(raw: str) -> "float | None":
    """解析带中文数量级的数值: "358.36亿"→元(×1e8), "594.48万"→×1e4, 逗号数字→原值。"""
    t = _clean_cell(raw)
    if t == "-":
        return None
    t = t.replace(",", "")
    try:
        if t.endswith("亿"):
            return float(t[:-1]) * 1e8
        if t.endswith("万"):
            return float(t[:-1]) * 1e4
        return float(t)
    except ValueError:
        return None


def _parse_margin_detail(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """融资融券明细（Phase 13 批次，MarginTradingPanel 契约）.

    表头 11 列: 序号 | 证券代码 | 证券简称 | 融资余额(亿) | 融资买入(亿) |
    融资偿还(亿) | 净买入(亿) | 融券余量 | 融券卖出 | 融券偿还 | 净卖出
    亿字段 ×1e8 存元，融券字段 ×1e4 存股——面板 fmtYi/fmtWan 反向除回。
    """
    import re as _re

    market = "-"
    m = _re.search(r"市场[:：]\s*(\S+)", md)
    if m:
        market = m.group(1)
    total = None
    m2 = _re.search(r"共\s*([\d,]+)\s*只", md)
    if m2:
        total = int(m2.group(1).replace(",", ""))

    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        code = _clean_cell(_cell(r, 1))
        if not code or code == "-":
            continue
        items.append({
            "code": code,
            "name": _clean_cell(_cell(r, 2)),
            "margin_balance": _parse_cn_quantity(_cell(r, 3)),
            "margin_buy": _parse_cn_quantity(_cell(r, 4)),
            "margin_repay": _parse_cn_quantity(_cell(r, 5)),
            "net_buy": _parse_cn_quantity(_cell(r, 6)),
            "short_qty": _parse_cn_quantity(_cell(r, 7)),
            "short_sell": _parse_cn_quantity(_cell(r, 8)),
            "short_repay": _parse_cn_quantity(_cell(r, 9)),
            "net_short": _parse_cn_quantity(_cell(r, 10)),
        })
    return {"items": items, "total": total if total is not None else len(items), "market": market}


def _parse_margin_market_stat(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """融资融券市场统计（Phase 13 批次，MarginTradingPanel 时序图契约）.

    表头 6 列: 日期 | 融资余额(亿) | 融资买入(亿) | 融券余量 | 融券余量金额(亿) |
    融资融券余额(亿)。亿字段 ×1e8 存元，融券余量为股数（逗号分隔）。
    """
    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        d = _clean_cell(_cell(r, 0))
        if not d or d == "-":
            continue
        items.append({
            "date": d,
            "margin_balance": _parse_cn_quantity(_cell(r, 1)),
            "margin_buy": _parse_cn_quantity(_cell(r, 2)),
            "short_qty": _parse_cn_quantity(_cell(r, 3)),
            "short_balance": _parse_cn_quantity(_cell(r, 4)),
            "total_balance": _parse_cn_quantity(_cell(r, 5)),
        })
    return {"items": items, "total": len(items)}


def _parse_margin_industry(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """融资融券板块分布（Phase 12 余项，东财 ``RPTA_WEB_BKJYMXN``）.

    表头 6 列: 板块 | 融资余额(亿) | 融资余额占比% | 融券余额(亿) |
    两融余额(亿) | 占流通市值比%。亿字段 ×1e8 存元（与 margin_detail 同口径），
    占比字段存百分数。

    兼容旧 ``MarginIndustryItem`` 契约（``industry`` / ``margin_ratio_pct`` /
    ``short_ratio_pct``），并补充余额与市值比字段供面板展示。
    """
    import re as _re

    board_type = "-"
    m = _re.search(r"#\s*融资融券(\S+?)分布", md)
    if m:
        board_type = m.group(1)
    date_m = _re.search(r"分布\s*\|\s*(\d{4}-\d{2}-\d{2})", md)
    anchor = date_m.group(1) if date_m else date
    total_m = _re.search(r"共\s*([\d,]+)\s*个", md)
    total = int(total_m.group(1).replace(",", "")) if total_m else 0

    def _yi_to_yuan(text: str) -> float | None:
        v = _num(text)
        return None if v is None else v * 1e8

    _, rows = _md_table_rows(md)
    items = []
    for r in rows:
        name = _clean_cell(_cell(r, 0))
        if not name or name == "-" or name == "板块":
            continue
        items.append({
            "board_code": "",
            "industry": name,
            "name": name,
            "margin_balance": _yi_to_yuan(_cell(r, 1)),
            "margin_ratio_pct": _num(_cell(r, 2)),
            "short_balance": _yi_to_yuan(_cell(r, 3)),
            "total_balance": _yi_to_yuan(_cell(r, 4)),
            "market_cap_ratio_pct": _num(_cell(r, 5)),
        })
    if not total:
        total = len(items)
    return {
        "items": items,
        "board_type": board_type,
        "date": anchor,
        "total": total,
    }


def _parse_institutional_hold(
    md: str, ticker: str, date: str, params: dict[str, Any]
) -> dict[str, Any]:
    """机构持股（东财 十大流通股东持股分析）.

    序号 | 证券代码 | 证券简称 | 股东名称 | 股东类型 | 持股数量 |
    数量变化 | 数量变化比例 | 持股变动 | 流通市值
    """
    _, rows = _md_table_rows(md)
    items = [
        {
            "index": _num(_cell(r, 0)),
            "code": _cell(r, 1),
            "name": _cell(r, 2),
            "holder": _cell(r, 3),
            "holder_type": _cell(r, 4),
            "shares": _num(_cell(r, 5)),
            "shares_change": _num(_cell(r, 6)),
            "change_pct": _num(_cell(r, 7)),
            "change_dir": _cell(r, 8),
            "float_value": _num(_cell(r, 9)),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _build_feature_table() -> dict[str, dict[str, Any]]:
    """feature name -> backend caller (+ optional future parser).

    Kept as a table (not if/elif chains) so adding a feature is one row:
    a caller lambda plus, from 5.02 on, a structured parser entry.
    """
    from tradingagents.dataflows.a_stock import (
        get_balance_sheet,
        get_cashflow,
        get_chip_distribution,
        get_chip_distribution_structured,
        get_concept_blocks,
        get_dragon_tiger_board,
        get_dragon_tiger_board_structured,
        get_hot_stocks,
        get_income_statement,
        get_industry_comparison,
        get_insider_transactions,
        get_lockup_expiry,
        get_northbound_flow,
        get_northbound_flow_structured,
        get_profit_forecast,
    )
    # Phase 7 imports
    from tradingagents.dataflows.a_stock.ipo_center import (
        get_ipo_declaration,
        get_ipo_listing,
    )
    from tradingagents.dataflows.a_stock.margin_trading import (
        get_margin_detail,
        get_margin_detail_structured,
        get_margin_market_stat,
        get_margin_market_stat_structured,
        get_margin_industry,
        get_margin_industry_structured,
    )
    from tradingagents.dataflows.a_stock.investment_calendar import (
        get_investment_calendar,
    )
    from tradingagents.dataflows.a_stock.eastmoney import (
        get_seat_activity_analysis,
        get_stock_activity_analysis,
    )
    # Phase 9 imports
    from tradingagents.dataflows.a_stock.block_trade import (
        get_block_trade_detail,
        get_block_trade_industry,
        get_block_trade_market_stat,
    )
    from tradingagents.dataflows.a_stock.dividend_bonus import (
        get_dividend_bonus,
    )
    from tradingagents.dataflows.a_stock.earnings_forecast import (
        get_earnings_forecast,
        get_earnings_express,
    )
    from tradingagents.dataflows.a_stock.consensus_estimate import (
        get_consensus_estimate,
    )
    from tradingagents.dataflows.a_stock.analyst_rating import (
        get_analyst_rating,
    )
    from tradingagents.dataflows.a_stock.institutional_hold import (
        get_institutional_hold,
    )
    from tradingagents.dataflows.a_stock.mootdx_client import (
        get_insider_change_chart,
    )
    # TongDaXin reference data
    from tradingagents.dataflows.a_stock.survey_reference import (
        get_survey_interaction,
        get_company_name_changes,
        get_st_changes,
    )
    from tradingagents.dataflows.a_stock.tdx_reference import (
        get_neeq_abnormal_trade,
        get_hk_ipo,
        get_us_ipo,
    )
    from tradingagents.dataflows.a_stock.fund_flow_ranking import get_board_fund_flow
    from tradingagents.dataflows.a_stock.holder_structure import (
        get_free_holders,
        get_holder_increase,
        get_holder_num,
    )
    from tradingagents.dataflows.a_stock.corporate_actions import (
        get_buyback,
        get_pledge_industry,
        get_pledge_market,
        get_pledge_stock,
    )
    from tradingagents.dataflows.a_stock.convert_bond import get_convert_bond_list
    from tradingagents.dataflows.a_stock.goodwill import (
        get_goodwill_market,
        get_goodwill_industry,
        get_goodwill_stock,
        get_goodwill_predict,
        get_shareholder_meeting,
    )
    from tradingagents.dataflows.a_stock.stock_notices import get_stock_notices
    from tradingagents.dataflows.a_stock.research_reports import get_research_reports
    from tradingagents.dataflows.a_stock.futures_position import (
        get_futures_position,
    )
    from tradingagents.dataflows.a_stock.market_stats import (
        get_market_statistics,
    )
    # Phase 10: TongDaXin 数据菜单新模块
    from tradingagents.dataflows.a_stock.fund_data import (
        get_fund_purchase,
        get_fund_announcement,
        get_fund_scale,
        get_fund_open_info,
    )
    from tradingagents.dataflows.a_stock.industry_chain import (
        get_industry_chain_categories,
        get_industry_chain_chains,
        get_industry_chain_overview,
    )
    from tradingagents.dataflows.a_stock.industry_data import (
        get_industry_list,
        get_industry_detail,
        get_industry_commodity,
        get_industry_data_overview,
    )
    from tradingagents.dataflows.a_stock.macro_analysis import (
        get_macro_gdp,
        get_macro_cpi,
        get_macro_pmi,
        get_macro_overview,
    )
    # Phase 15.02: 再融资（增发/配股）+ 估值分析 + 高管持股（东财 datacenter，实测核实）
    from tradingagents.dataflows.a_stock.refinancing import (
        get_seo_detail,
        get_rights_issue,
    )
    from tradingagents.dataflows.a_stock.stock_valuation import (
        get_valuation_analysis,
    )
    from tradingagents.dataflows.a_stock.executive_hold import (
        get_executive_hold,
    )
    # Phase 16.01: 公司大事（重大合同/并购重组）（东财 datacenter，实测核实）
    from tradingagents.dataflows.a_stock.corporate_events import (
        get_major_contract,
        get_mna_activity,
    )
    # Phase 16.02: 委托理财 + 预约披露（东财 datacenter，实测核实）
    from tradingagents.dataflows.a_stock.wealth_mgmt import (
        get_wealth_mgmt,
        get_wealth_mgmt_stat,
    )
    from tradingagents.dataflows.a_stock.disclosure_schedule import (
        get_disclosure_schedule,
    )
    # Phase 16.03: 关联交易 + 期权龙虎榜（东财 datacenter，实测核实）
    from tradingagents.dataflows.a_stock.related_parties import (
        get_related_trade,
    )
    from tradingagents.dataflows.a_stock.option_billboard import (
        get_option_billboard,
    )
    # Phase 16.04: 转融通（个股出借明细/月度统计/费率）（东财 datacenter，实测核实）
    from tradingagents.dataflows.a_stock.securities_lending import (
        get_lending_detail,
        get_lending_monthly,
        get_lending_rate,
    )
    # Phase 17.01: 停复牌 + 公司证券投资（东财 datacenter，实测核实）
    from tradingagents.dataflows.a_stock.suspend_resume import (
        get_suspend_resume,
    )
    from tradingagents.dataflows.a_stock.stock_investment import (
        get_stock_investment,
    )
    # Phase 17.04: 业绩报表（实际披露业绩）（东财 datacenter，实测核实）
    from tradingagents.dataflows.a_stock.earnings_report import (
        get_earnings_report,
    )
    # Phase 17.05: 核心题材（东财 F10 CoreConception，实测核实）
    from tradingagents.dataflows.a_stock.core_themes import (
        get_core_themes,
    )
    # Phase 17.06: 涨停板行情（东财 push2ex 五池，实测核实）
    from tradingagents.dataflows.a_stock.limit_pools import (
        get_limit_pool,
    )
    # Phase 17.07: 千股千评（东财 datacenter，实测核实）
    from tradingagents.dataflows.a_stock.stock_comment import (
        get_stock_comment,
    )
    from tradingagents.dataflows.a_stock.index_constituents import (
        get_index_constituents,
    )
    from tradingagents.dataflows.a_stock.concerted_action import (
        get_concerted_action,
    )
    # Phase 17.10: 股东/高管增减持排名（东财 gdggcg 域，实测核实）
    from tradingagents.dataflows.a_stock.holder_change_rank import (
        get_holder_change_rank,
    )
    # Phase 17.11: 沪深港通（东财 hsgt 域，实测核实）
    from tradingagents.dataflows.a_stock.hsgt_flow import (
        get_hsgt_deal_history,
        get_hsgt_north_netbuy,
        get_hsgt_top10,
    )
    # Phase 17.12: 国家队 / 重要机构持股（东财 gjdcg 域，实测核实）
    from tradingagents.dataflows.a_stock.national_hold import (
        get_national_hold_industry,
        get_national_hold_orgs,
        get_national_hold_stocks,
        get_national_hold_summary,
    )
    # Phase 17.13/17.14: 沪深港通持股（东财 hsgtcg 域，实测核实）
    from tradingagents.dataflows.a_stock.hsgt_hold import (
        get_hsgt_board_rank,
        get_hsgt_hold_north,
        get_hsgt_hold_org,
        get_hsgt_hold_south,
    )
    # Phase 17.15: 机构持仓股（东财 zlsj 域 / RPT_MAIN_ORGHOLD，实测核实）
    from tradingagents.dataflows.a_stock.inst_hold_rank import (
        get_inst_hold_rank,
    )
    # Phase 17.16: 限售解禁（东财 xsjj 域 / RPT_LIFT_STAGE 等，实测核实）
    from tradingagents.dataflows.a_stock.share_lift import (
        get_share_lift_calendar,
        get_share_lift_detail,
        get_share_lift_summary,
    )
    # Phase 17.17: 股东户数排行（东财 gdhs 域 / RPT_HOLDERNUMLATEST，实测核实）
    from tradingagents.dataflows.a_stock.holder_num_rank import (
        get_holder_num_rank,
    )
    # Phase 17.18: 打新收益率（东财 RPTA_APP_IPOAPPLY，实测核实）
    from tradingagents.dataflows.a_stock.ipo_yield import (
        get_ipo_yield,
    )
    # Phase 17.19: 宏观·银行货币（东财 cjsj 域 RPT_ECONOMY_*，实测核实）
    from tradingagents.dataflows.a_stock.macro_money import (
        get_macro_credit,
        get_macro_rrr,
        get_macro_supply,
    )
    # Phase 17.20: 机构调研明细（东财 RPT_ORG_SURVEY，实测核实）
    from tradingagents.dataflows.a_stock.org_survey import (
        get_org_survey,
    )
    # Phase 17.22: 宏观·增长与需求（东财 cjsj 域 RPT_ECONOMY_*，实测核实）
    from tradingagents.dataflows.a_stock.macro_economy import (
        get_macro_industrial,
        get_macro_investment,
        get_macro_retail,
    )
    # Phase 17.23: 宏观·对外经济（东财 cjsj 域 RPT_ECONOMY_*，实测核实）
    from tradingagents.dataflows.a_stock.macro_external import (
        get_macro_customs,
        get_macro_reserves,
    )
    # Phase 17.24: 宏观·财政收支（东财 cjsj 域 RPT_ECONOMY_*，实测核实）
    from tradingagents.dataflows.a_stock.macro_fiscal import (
        get_macro_fiscal_income,
        get_macro_tax,
    )
    # Phase 17.25: 宏观·景气与价格指数（东财 cjsj 域 RPT_ECONOMY_*，实测核实）
    from tradingagents.dataflows.a_stock.macro_index import (
        get_macro_boom_index,
        get_macro_consumer_confidence,
        get_macro_goods_index,
    )
    # Phase 17.26: 宏观·货币补充与外商直接投资（东财 cjsj 域，实测核实）
    from tradingagents.dataflows.a_stock.macro_money import (
        get_macro_forex_deposit,
        get_macro_forex_loan,
    )
    from tradingagents.dataflows.a_stock.macro_external import (
        get_macro_fdi,
    )
    # Phase 17.27: 宏观·房价指数（东财 cjsj 域 RPT_ECONOMY_HOUSE_PRICE，实测核实）
    from tradingagents.dataflows.a_stock.macro_house import (
        get_macro_house_price,
    )
    # Phase 17.28: 宏观·利率与国债收益率（东财 cjsj 域 RPTA_WEB_*，实测核实）
    from tradingagents.dataflows.a_stock.macro_rates import (
        get_macro_lpr,
        get_macro_treasury_yield,
    )
    # Phase 17.29: 资金流向历史（东财 push2his fflow daykline，实测核实）
    from tradingagents.dataflows.a_stock.fund_flow_hist import (
        get_market_fund_flow_hist,
        get_board_fund_flow_hist,
        get_stock_fund_flow_hist,
    )
    # Phase 17.30: 成品油价格（东财 cjsj 域 RPTA_WEB_YJ_*，实测核实）
    from tradingagents.dataflows.a_stock.oil_price import (
        get_macro_oil_adjust,
        get_macro_oil_price,
    )
    # Phase 17.31: 龙虎榜·机构与个股统计（东财 lhb 域，实测核实）
    from tradingagents.dataflows.a_stock.lhb_stats import (
        get_lhb_org_daily,
        get_lhb_org_seat,
        get_lhb_stock_statistic,
    )
    # Phase 17.34: 龙虎榜·营业部统计（东财 lhb 域营业部维度，实测核实）
    from tradingagents.dataflows.a_stock.lhb_seat import (
        get_lhb_seat_daily,
        get_lhb_seat_return,
        get_lhb_seat_statistic,
    )
    # Phase 17.34: 个股融资融券历史（东财 rzrq 域个股维度，实测核实）
    from tradingagents.dataflows.a_stock.margin_stock_hist import (
        get_margin_stock_hist,
    )
    # Phase 17.34: 宏观·PPI（东财 cjsj 域 RPT_ECONOMY_PPI，实测核实）
    from tradingagents.dataflows.a_stock.macro_index import (
        get_macro_ppi,
    )
    # Phase 17.35: 融资融券·板块区间明细（东财 rzrq 域 RPTA_WEB_BKQJYMXN，实测核实）
    from tradingagents.dataflows.a_stock.margin_board_interval import (
        get_margin_board_interval,
    )
    # Phase 17.35: 全国股票交易统计月度（东财 cjsj 域 RPT_ECONOMY_STOCK_STATISTICS，实测核实）
    from tradingagents.dataflows.a_stock.stock_trade_statistic import (
        get_stock_trade_statistic,
    )
    # Phase 17.35: 个股资金流排名（东财 push2 clist，实测核实 + IP 直连降级）
    from tradingagents.dataflows.a_stock.stock_fund_flow_rank import (
        get_stock_fund_flow_rank,
    )
    # Phase 17.36: 融资融券·市场历史（东财 rzrq 域 RPTA_WEB_RZRQ_LSSH，实测核实）
    from tradingagents.dataflows.a_stock.margin_market_hist import (
        get_margin_market_hist,
    )
    # Phase 17.36: 股东/高管增减持·市场概况（东财 gdggcg 域 GDSCTJ/GGSCTJ，实测核实）
    from tradingagents.dataflows.a_stock.holder_change_summary import (
        get_holder_change_summary,
    )
    # Phase 17.37: 十大股东（东财 F10 RPT_F10_EH_HOLDERS，实测核实）
    from tradingagents.dataflows.a_stock.top_holders import (
        get_top_holders,
    )
    # Phase 17.68: 大笔成交复盘（腾讯 T-1 分笔归档，实测核实）
    from tradingagents.dataflows.a_stock.tick_trades import (
        get_tick_big_trades,
    )
    from tradingagents.dataflows.a_stock.stock_info_panel import (
        get_stock_info_panel,
    )

    def _call_chip(ticker: str, date: str, p: dict[str, Any]):
        return get_chip_distribution_structured(ticker, date, days=int(p.get("days", 90)))

    def _call_dragon(ticker: str, date: str, p: dict[str, Any]):
        return get_dragon_tiger_board_structured(
            ticker, date, look_back_days=int(p.get("look_back_days", 30))
        )

    def _call_northbound(ticker: str, date: str, p: dict[str, Any]):
        return get_northbound_flow_structured(date, include_history=bool(p.get("include_history", True)))

    def _call_concept(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_concept_blocks(ticker)

    def _call_profit(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_profit_forecast(ticker, date)

    def _call_lockup(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_lockup_expiry(ticker, date, forward_days=int(p.get("forward_days", 90)))

    def _call_industry(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_industry_comparison(ticker, date, top_n=int(p.get("top_n", 20)))

    def _call_hot(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_hot_stocks(date)

    def _call_insider(ticker: str, date: str, p: dict[str, Any]) -> str:
        md = get_insider_transactions(ticker)
        # mootdx F10（通达信 TCP 7709）在受限网络下不可用；降级到交易所
        # 董监高持股变动（SSE/SZSE/BSE，经 akshare/直连）的个股切片。
        low = (md or "")[:400]
        mootdx_broken = (
            not md
            or "Error retrieving" in low
            or "No insider/shareholder data" in low
            or "mootdx" in low
            or "通达信" in low
        )
        if mootdx_broken:
            try:
                fb = get_insider_change_chart(
                    ticker=ticker, market="all", curr_date=date
                )
                if fb:
                    return fb
            except Exception:  # noqa: BLE001 - fallback is best-effort
                pass
        return md

    # Phase 7 call functions
    def _call_ipo_decl(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_ipo_declaration(date)

    def _call_ipo_list(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_ipo_listing(date)

    def _call_margin_detail(ticker: str, date: str, p: dict[str, Any]) -> Any:
        from tradingagents.dataflows.a_stock.margin_trading import get_margin_detail_structured
        return get_margin_detail_structured(market=str(p.get("market", "sh")), curr_date=date)

    def _call_margin_stat(ticker: str, date: str, p: dict[str, Any]) -> Any:
        from tradingagents.dataflows.a_stock.margin_trading import get_margin_market_stat_structured
        return get_margin_market_stat_structured(market=str(p.get("market", "total")), curr_date=date)

    def _call_margin_industry(ticker: str, date: str, p: dict[str, Any]) -> Any:
        from tradingagents.dataflows.a_stock.margin_trading import get_margin_industry_structured
        return get_margin_industry_structured(
            curr_date=date,
            board_type=str(p.get("board_type", "industry")),
            page_size=int(p.get("page_size", 200)),
        )

    def _call_investment_calendar(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_investment_calendar(date)

    def _call_seat_activity(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_seat_activity_analysis(curr_date=date, period=str(p.get("period", "1个月")))

    def _call_stock_activity(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_stock_activity_analysis(curr_date=date, period=str(p.get("period", "1个月")))

    # Phase 9 call functions with PG cache
    def _call_block_detail(ticker: str, date: str, p: dict[str, Any]) -> str:
        from tradingagents.cache.manager import get_cache
        mgr = get_cache("BLOCK")
        with mgr.fetch("block_trade_detail", date, source_fn=lambda: get_block_trade_detail(curr_date=date, market=str(p.get("market", "all")))) as (data, hit):
            return data if isinstance(data, str) else str(data)

    def _call_block_industry(ticker: str, date: str, p: dict[str, Any]) -> str:
        from tradingagents.cache.manager import get_cache
        mgr = get_cache("BLOCK")
        month = str(p.get("month", date[:7]))
        with mgr.fetch("block_trade_industry", month, source_fn=lambda: get_block_trade_industry(month=month)) as (data, hit):
            return data if isinstance(data, str) else str(data)

    def _call_block_market_stat(ticker: str, date: str, p: dict[str, Any]) -> str:
        from tradingagents.cache.manager import get_cache
        mgr = get_cache("BLOCK")
        month = str(p.get("month", date[:7]))
        with mgr.fetch("block_trade_market_stat", month, source_fn=lambda: get_block_trade_market_stat(month=month)) as (data, hit):
            return data if isinstance(data, str) else str(data)

    def _call_dividend(ticker: str, date: str, p: dict[str, Any]) -> str:
        from tradingagents.cache.manager import get_cache
        mgr = get_cache("DIV")
        with mgr.fetch("dividend_bonus", date, source_fn=lambda: get_dividend_bonus(curr_date=date, market=str(p.get("market", "all")), status=str(p.get("status", "all")))) as (data, hit):
            return data if isinstance(data, str) else str(data)

    def _call_earnings_fc(ticker: str, date: str, p: dict[str, Any]) -> str:
        from tradingagents.cache.manager import get_cache
        mgr = get_cache("EARN")
        with mgr.fetch("earnings_forecast", date, source_fn=lambda: get_earnings_forecast(curr_date=date, forecast_type=str(p.get("forecast_type", "all")))) as (data, hit):
            return data if isinstance(data, str) else str(data)

    def _call_earnings_ex(ticker: str, date: str, p: dict[str, Any]) -> str:
        from tradingagents.cache.manager import get_cache
        mgr = get_cache("EARN")
        with mgr.fetch("earnings_express", date, source_fn=lambda: get_earnings_express(curr_date=date)) as (data, hit):
            return data if isinstance(data, str) else str(data)

    # 工单 17 余项 — 机构一致预期（东财 RPT_WEB_RESPREDICT，实测核实）
    def _call_consensus_estimate(ticker: str, date: str, p: dict[str, Any]) -> str:
        t = ticker.strip()
        # "000000" is the market-page sentinel → market mode (top N by 机构数).
        code = t if (is_astock_code(t) and t != "000000") else None
        return get_consensus_estimate(
            code,
            page_size=int(p.get("page_size", 50)),
        )

    def _call_analyst(ticker: str, date: str, p: dict[str, Any]) -> str:
        from tradingagents.cache.manager import get_cache
        mgr = get_cache("ANALYST")
        with mgr.fetch("analyst_rating", date, source_fn=lambda: get_analyst_rating(curr_date=date, period=str(p.get("period", "一月内")))) as (data, hit):
            return data if isinstance(data, str) else str(data)

    def _call_inst_hold(ticker: str, date: str, p: dict[str, Any]) -> str:
        from tradingagents.cache.manager import get_cache
        mgr = get_cache("INST")
        with mgr.fetch("institutional_hold", date, source_fn=lambda: get_institutional_hold(report_date=date, inst_type=str(p.get("inst_type", "all")), position_type=str(p.get("position_type", "all")))) as (data, hit):
            return data if isinstance(data, str) else str(data)

    def _call_insider_chart(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_insider_change_chart(ticker=ticker, market=str(p.get("market", "all")), curr_date=date)

    # TongDaXin reference data call functions
    def _call_survey_interaction(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_survey_interaction(
            curr_date=date,
            page_size=int(p.get("page_size", 50)),
            page_number=int(p.get("page_number", 1)),
        )

    def _call_company_name_changes(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_company_name_changes(
            start_date=str(p.get("start_date", "")) or None,
            end_date=str(p.get("end_date", "")) or None,
            page_size=int(p.get("page_size", 50)),
            page_number=int(p.get("page_number", 1)),
        )

    def _call_st_changes(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_st_changes(
            start_date=str(p.get("start_date", "")) or None,
            end_date=str(p.get("end_date", "")) or None,
            page_size=int(p.get("page_size", 50)),
            page_number=int(p.get("page_number", 1)),
        )

    def _call_neeq_abnormal_trade(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_neeq_abnormal_trade(
            curr_date=date,
            page_size=int(p.get("page_size", 50)),
            page_number=int(p.get("page_number", 1)),
        )

    def _call_hk_ipo(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_hk_ipo(
            curr_date=date,
            page_size=int(p.get("page_size", 50)),
            page_number=int(p.get("page_number", 1)),
        )

    def _call_us_ipo(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_us_ipo(
            curr_date=date,
            page_size=int(p.get("page_size", 50)),
            page_number=int(p.get("page_number", 1)),
        )

    def _call_futures_position(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_futures_position(
            contract=str(p.get("contract", "IF")),
            curr_date=date,
            page_size=int(p.get("page_size", 50)),
            page_number=int(p.get("page_number", 1)),
        )

    def _call_market_statistics(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_market_statistics(curr_date=date)

    # Phase 12.01 call functions — 板块资金流（东财 datacenter，实测核实）
    def _call_industry_fund_flow(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_board_fund_flow(
            "industry",
            curr_date=date,
            page_size=int(p.get("page_size", 50)),
        )

    def _call_concept_fund_flow(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_board_fund_flow(
            "concept",
            curr_date=date,
            page_size=int(p.get("page_size", 50)),
        )

    # Phase 12.02 call functions — 持仓股东（东财 datacenter/F10，实测核实）
    def _call_holder_num(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_holder_num(ticker, page_size=int(p.get("page_size", 50)))

    def _call_free_holders(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_free_holders(ticker)

    def _call_holder_increase(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_holder_increase(ticker, page_size=int(p.get("page_size", 30)))

    # Phase 12.03 call functions — 公司行动（东财 datacenter，实测核实）
    def _call_pledge_market(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_pledge_market()

    def _call_pledge_industry(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_pledge_industry(page_size=int(p.get("page_size", 50)))

    def _call_pledge_stock(ticker: str, date: str, p: dict[str, Any]) -> str:
        use_ticker = ticker if is_astock_code(ticker) else None
        return get_pledge_stock(
            use_ticker,
            page_size=int(p.get("page_size", 50)),
        )

    def _call_buyback(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_buyback(page_size=int(p.get("page_size", 50)))

    # Phase 12.06 call function — 可转债列表（东财 datacenter，实测核实）
    def _call_convert_bond_list(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_convert_bond_list(page_size=int(p.get("page_size", 50)))

    # Phase 15.01 call functions — 商誉（东财 datacenter 特色数据，实测核实）
    def _call_goodwill_market(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_goodwill_market(page_size=int(p.get("page_size", 12)))

    def _call_goodwill_industry(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_goodwill_industry(
            report_date=str(p.get("report_date", "")),
            page_size=int(p.get("page_size", 50)),
        )

    def _call_goodwill_stock(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_goodwill_stock(
            report_date=str(p.get("report_date", "")),
            page_size=int(p.get("page_size", 50)),
            market=str(p.get("market", "")),
        )

    def _call_goodwill_predict(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_goodwill_predict(
            report_date=str(p.get("report_date", "")),
            page_size=int(p.get("page_size", 50)),
        )

    # Phase 15.01 call function — 股东大会（东财 datacenter，实测核实）
    def _call_shareholder_meeting(ticker: str, date: str, p: dict[str, Any]) -> str:
        t = ticker.strip()
        code = t if (is_astock_code(t) and t != "000000") else ""
        return get_shareholder_meeting(
            ticker=code,
            curr_date=date,
            page_size=int(p.get("page_size", 50)),
            upcoming=bool(p.get("upcoming", False)),
        )

    # Phase 15.02 call functions — 再融资（增发/配股）（东财 datacenter，实测核实）
    def _astock_or_blank(ticker: str) -> str:
        t = ticker.strip()
        return t if (is_astock_code(t) and t != "000000") else ""

    def _call_seo_detail(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_seo_detail(
            ticker=_astock_or_blank(ticker),
            page_size=int(p.get("page_size", 50)),
        )

    def _call_rights_issue(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_rights_issue(
            ticker=_astock_or_blank(ticker),
            page_size=int(p.get("page_size", 50)),
        )

    # Phase 15.02 call function — 估值分析（东财 datacenter，实测核实；个股级）
    def _call_valuation_analysis(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_valuation_analysis(
            ticker=_astock_or_blank(ticker),
            page_size=int(p.get("page_size", 30)),
        )

    # Phase 15.02 call function — 高管持股变动（东财 datacenter，实测核实）
    def _call_executive_hold(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_executive_hold(
            ticker=_astock_or_blank(ticker),
            page_size=int(p.get("page_size", 50)),
        )

    # Phase 16.01 call functions — 公司大事（东财 datacenter，实测核实）
    def _call_major_contract(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_major_contract(
            ticker=_astock_or_blank(ticker),
            page_size=int(p.get("page_size", 50)),
        )

    def _call_mna_activity(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_mna_activity(
            ticker=_astock_or_blank(ticker),
            page_size=int(p.get("page_size", 50)),
        )

    # Phase 16.02 call functions — 委托理财（东财 datacenter，实测核实）
    def _call_wealth_mgmt(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_wealth_mgmt(
            ticker=_astock_or_blank(ticker),
            page_size=int(p.get("page_size", 50)),
        )

    def _call_wealth_mgmt_stat(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_wealth_mgmt_stat(
            year=str(p.get("year", "")),
            page_size=int(p.get("page_size", 50)),
        )

    # Phase 16.02 call function — 预约披露（东财 datacenter，实测核实；个股级）
    def _call_disclosure_appoint(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_disclosure_schedule(
            ticker=_astock_or_blank(ticker),
            curr_date=date,
            page_size=int(p.get("page_size", 24)),
        )

    # Phase 16.03 call functions — 关联交易（东财 datacenter，实测核实）
    def _call_related_trade(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_related_trade(
            ticker=_astock_or_blank(ticker),
            page_size=int(p.get("page_size", 50)),
        )

    # Phase 16.03 call function — 期权龙虎榜（东财 datacenter，实测核实；市场级）
    def _call_option_billboard(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_option_billboard(
            target=str(p.get("target", "159919")),
            curr_date=date if is_astock_code(ticker.strip()) and ticker.strip() != "000000" else "",
            top_n=int(p.get("top_n", 10)),
        )

    # Phase 16.04 call functions — 转融通（东财 datacenter，实测核实）
    def _call_lending_detail(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_lending_detail(
            ticker=_astock_or_blank(ticker),
            page_size=int(p.get("page_size", 50)),
        )

    def _call_lending_monthly(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_lending_monthly(page_size=int(p.get("page_size", 12)))

    def _call_lending_rate(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_lending_rate(page_size=int(p.get("page_size", 20)))

    # Phase 12.04 call function — 公司公告（东财 np-anotice，实测核实）
    # f_node/s_node 公告分类过滤：官方分类树见 stock_notices.py docstring
    def _call_stock_notices(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_stock_notices(
            ticker,
            page_size=int(p.get("page_size", 30)),
            f_node=int(p.get("f_node", 0)),
            s_node=int(p.get("s_node", 0)),
        )

    # Phase 17.01 call functions — 停复牌（东财 datacenter，实测核实；市场-日期型）
    def _call_suspend_resume(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_suspend_resume(
            curr_date=date,
            page_size=int(p.get("page_size", 100)),
        )

    # Phase 17.01 call function — 公司证券投资（东财 datacenter，实测核实）
    def _call_stock_investment(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_stock_investment(
            ticker=_astock_or_blank(ticker),
            report_date=str(p.get("report_date", "")),
            page_size=int(p.get("page_size", 50)),
        )

    # Phase 17.04 call function — 业绩报表（东财 datacenter，实测核实）
    def _call_earnings_report(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_earnings_report(
            ticker=_astock_or_blank(ticker),
            report_date=str(p.get("report_date", "")),
            page_size=int(p.get("page_size", 50)),
        )

    # Phase 17.05 call function — 核心题材（东财 F10，实测核实；个股级必填）
    def _call_core_themes(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_core_themes(ticker=_astock_or_blank(ticker))

    # Phase 17.06 call functions — 涨停板行情（东财 push2ex 五池，实测核实；市场-日期型）
    def _call_zt_pool(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_limit_pool("zt_pool", date=date, page_size=int(p.get("page_size", 500)))

    def _call_dt_pool(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_limit_pool("dt_pool", date=date, page_size=int(p.get("page_size", 500)))

    def _call_zb_pool(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_limit_pool("zb_pool", date=date, page_size=int(p.get("page_size", 500)))

    def _call_qs_pool(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_limit_pool("qs_pool", date=date, page_size=int(p.get("page_size", 500)))

    def _call_cx_pool(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_limit_pool("cx_pool", date=date, page_size=int(p.get("page_size", 500)))

    # Phase 17.07 call function — 千股千评（东财 datacenter，实测核实；个股逐日 / 市场最新日）
    def _call_stock_comment(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_stock_comment(
            ticker=_astock_or_blank(ticker),
            trade_date=date,
            page_size=int(p.get("page_size", 100)),
        )

    # Phase 17.08 call function — 指数成分股（东财 datacenter，实测核实；指数 TYPE/名）
    def _call_index_constituents(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_index_constituents(
            index=p.get("index", ""),
            page_size=int(p.get("page_size", 2000)),
        )

    # Phase 17.09 call function — 一致行动人（东财 datacenter，实测核实；个股逐期 / 报告期全市场）
    def _call_concerted_action(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_concerted_action(
            ticker=_astock_or_blank(ticker),
            trade_date=date,
            page_size=int(p.get("page_size", 500)),
        )

    # Phase 17.10 call function — 股东/高管增减持排名（东财 gdggcg 域，实测核实）
    def _call_holder_change_rank(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_holder_change_rank(
            kind=str(p.get("kind", "shareholder")),
            direction=str(p.get("direction", "increase")),
            period=str(p.get("period", "1")),
            ticker=ticker if is_astock_code(ticker) else "",
            page_size=int(p.get("page_size", 100)),
        )

    # Phase 17.11 call function — 沪深港通（东财 hsgt 域，实测核实）
    def _call_hsgt_flow(ticker: str, date: str, p: dict[str, Any]) -> str:
        view = str(p.get("view", "history")).strip() or "history"
        if view == "top10":
            return get_hsgt_top10(
                channel=str(p.get("channel", "hgt")),
                trade_date=date,
                page_size=int(p.get("page_size", 10)),
            )
        if view == "netbuy":
            return get_hsgt_north_netbuy(
                period=str(p.get("period", "d")),
                page_size=int(p.get("page_size", 60)),
            )
        return get_hsgt_deal_history(
            channel=str(p.get("channel", "north")),
            page_size=int(p.get("page_size", 60)),
        )

    # Phase 17.12 call function — 国家队 / 重要机构持股（东财 gjdcg 域，实测核实）
    def _call_national_hold(ticker: str, date: str, p: dict[str, Any]) -> str:
        view = str(p.get("view", "summary")).strip() or "summary"
        # 报告期口径：仅显式传 trade_date（报告期 YYYY-MM-DD）才锚定，否则取最新报告期
        trade_date = str(p.get("trade_date", "") or "").strip()
        page_size = int(p.get("page_size", 100))
        if view == "stocks":
            return get_national_hold_stocks(
                trade_date=trade_date, page_size=page_size
            )
        if view == "industry":
            return get_national_hold_industry(
                trade_date=trade_date, page_size=page_size
            )
        if view == "orgs":
            return get_national_hold_orgs(trade_date=trade_date, page_size=page_size)
        return get_national_hold_summary()

    # Phase 17.13/17.14 call function — 沪深港通持股（东财 hsgtcg 域，实测核实）
    def _call_hsgt_hold(ticker: str, date: str, p: dict[str, Any]) -> str:
        view = str(p.get("view", "board")).strip() or "board"
        trade_date = str(p.get("trade_date", "") or "").strip()
        page_size = int(p.get("page_size", 100))
        if view == "south":
            return get_hsgt_hold_south(
                channel=str(p.get("channel", "002")),
                trade_date=trade_date,
                page_size=page_size,
            )
        if view == "north":
            return get_hsgt_hold_north(
                channel=str(p.get("channel", "hgt")),
                trade_date=trade_date,
                page_size=page_size,
            )
        if view == "org":
            return get_hsgt_hold_org(
                channel=str(p.get("channel", "north")),
                trade_date=trade_date,
                page_size=page_size,
            )
        return get_hsgt_board_rank(
            board_type=str(p.get("board_type", "industry")),
            page_size=page_size,
        )

    # Phase 17.15 call function — 机构持仓股（东财 zlsj 域，实测核实）
    def _call_inst_hold_rank(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_inst_hold_rank(
            org_type=str(p.get("org_type", "fund")),
            report_date=str(p.get("report_date", "") or "").strip(),
            page_size=int(p.get("page_size", 100)),
        )

    # Phase 17.16 call function — 限售解禁（东财 xsjj 域，实测核实）
    def _call_share_lift(ticker: str, date: str, p: dict[str, Any]) -> str:
        view = str(p.get("view", "detail")).strip() or "detail"
        page_size = int(p.get("page_size", 100))
        if view == "calendar":
            return get_share_lift_calendar(
                period=str(p.get("period", "day")),
                market=str(p.get("market", "all")),
                start_date=str(p.get("start_date", "") or "").strip(),
                end_date=str(p.get("end_date", "") or "").strip(),
                page_size=page_size,
            )
        if view == "summary":
            return get_share_lift_summary(cycle=str(p.get("cycle", "month")))
        return get_share_lift_detail(
            start_date=str(p.get("start_date", "") or "").strip(),
            end_date=str(p.get("end_date", "") or "").strip(),
            code=str(p.get("code", "") or "").strip(),
            market=str(p.get("market", "") or "").strip(),
            page_size=page_size,
        )

    # Phase 17.17 call function — 股东户数排行（东财 gdhs 域，实测核实）
    def _call_holder_num_rank(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_holder_num_rank(
            order=str(p.get("order", "concentrate")),
            report_date=str(p.get("report_date", "") or "").strip(),
            page_size=int(p.get("page_size", 100)),
        )

    # Phase 17.19 call functions — 宏观·银行货币（东财 cjsj 域，实测核实）
    def _call_macro_rrr(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_rrr(limit=int(p.get("limit", 40)))

    def _call_macro_credit(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_credit(limit=int(p.get("limit", 36)))

    # Phase 17.21 call function — 货币供应量 M2/M1/M0（东财 cjsj 域，实测核实）
    def _call_macro_supply(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_supply(limit=int(p.get("limit", 36)))

    # Phase 17.22 call functions — 宏观·增长与需求（东财 cjsj 域，实测核实）
    def _call_macro_retail(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_retail(limit=int(p.get("limit", 36)))

    def _call_macro_industrial(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_industrial(limit=int(p.get("limit", 36)))

    def _call_macro_investment(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_investment(limit=int(p.get("limit", 36)))

    # Phase 17.23 call functions — 宏观·对外经济（东财 cjsj 域，实测核实）
    def _call_macro_customs(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_customs(limit=int(p.get("limit", 36)))

    def _call_macro_reserves(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_reserves(limit=int(p.get("limit", 36)))

    # Phase 17.24 call functions — 宏观·财政收支（东财 cjsj 域，实测核实）
    def _call_macro_fiscal_income(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_fiscal_income(limit=int(p.get("limit", 36)))

    def _call_macro_tax(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_tax(limit=int(p.get("limit", 24)))

    # Phase 17.25 call functions — 宏观·景气与价格指数（东财 cjsj 域，实测核实）
    def _call_macro_boom_index(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_boom_index(limit=int(p.get("limit", 24)))

    def _call_macro_consumer_confidence(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_consumer_confidence(limit=int(p.get("limit", 36)))

    def _call_macro_goods_index(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_goods_index(limit=int(p.get("limit", 36)))

    # Phase 17.26 call functions — 宏观·货币补充与外商直接投资（东财 cjsj 域，实测核实）
    def _call_macro_forex_deposit(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_forex_deposit(limit=int(p.get("limit", 36)))

    def _call_macro_forex_loan(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_forex_loan(limit=int(p.get("limit", 36)))

    def _call_macro_fdi(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_fdi(limit=int(p.get("limit", 20)))

    # Phase 17.27 call function — 宏观·房价指数（东财 cjsj 域，实测核实）
    def _call_macro_house_price(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_house_price(
            month=str(p.get("month") or ""), limit=int(p.get("limit", 70))
        )

    # Phase 17.28 call functions — 宏观·利率与国债收益率（东财 cjsj 域，实测核实）
    def _call_macro_lpr(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_lpr(limit=int(p.get("limit", 36)))

    def _call_macro_treasury_yield(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_treasury_yield(limit=int(p.get("limit", 60)))

    # Phase 17.29 call functions — 资金流向历史（东财 push2his，实测核实）
    def _call_stock_fund_flow_hist(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_stock_fund_flow_hist(ticker, days=int(p.get("days", 60)))

    def _call_market_fund_flow_hist(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_market_fund_flow_hist(days=int(p.get("days", 60)))

    # Phase 17.40 call function — 板块资金流历史（东财 push2his fflow secid=90.BKxxxx）
    def _call_board_fund_flow_hist(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_board_fund_flow_hist(
            board=str(p.get("board") or "半导体"),
            kind=str(p.get("kind") or "industry"),
            days=int(p.get("days", 60)),
        )

    # Phase 17.30 call functions — 成品油价格（东财 cjsj 域，实测核实）
    def _call_macro_oil_price(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_oil_price(
            date=str(p.get("date") or ""), limit=int(p.get("limit", 40))
        )

    def _call_macro_oil_adjust(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_oil_adjust(limit=int(p.get("limit", 36)))

    # Phase 17.31 call functions — 龙虎榜·机构与个股统计（东财 lhb 域，实测核实）
    def _call_lhb_org_daily(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_lhb_org_daily(
            date=str(p.get("date") or ""), limit=int(p.get("limit", 200))
        )

    def _call_lhb_org_seat(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_lhb_org_seat(
            cycle=str(p.get("cycle") or "04"), limit=int(p.get("limit", 200))
        )

    def _call_lhb_stock_statistic(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_lhb_stock_statistic(
            cycle=str(p.get("cycle") or "04"), limit=int(p.get("limit", 200))
        )

    # Phase 17.34 call functions — 龙虎榜·营业部统计（东财 lhb 域营业部维度，实测核实）
    def _call_lhb_seat_daily(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_lhb_seat_daily(
            date=str(p.get("date") or ""), limit=int(p.get("limit", 200))
        )

    def _call_lhb_seat_statistic(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_lhb_seat_statistic(
            cycle=str(p.get("cycle") or "04"), limit=int(p.get("limit", 200))
        )

    def _call_lhb_seat_return(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_lhb_seat_return(
            cycle=str(p.get("cycle") or "04"), limit=int(p.get("limit", 200))
        )

    # Phase 17.34 call function — 个股融资融券历史（东财 rzrq 域个股维度，实测核实）
    def _call_margin_stock_hist(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_margin_stock_hist(
            ticker, limit=int(p.get("limit", 60))
        )

    # Phase 17.34 call function — 宏观·PPI（东财 cjsj 域，实测核实）
    def _call_macro_ppi(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_macro_ppi(limit=int(p.get("limit", 36)))

    # Phase 17.35 call functions — 融资融券·板块区间明细（东财 rzrq 域，实测核实）
    def _call_margin_board_interval(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_margin_board_interval(
            interval_type=str(p.get("interval_type") or "3日"),
            board_type=str(p.get("board_type") or "行业"),
            limit=int(p.get("page_size", 100)),
        )

    # Phase 17.35 call function — 全国股票交易统计月度（东财 cjsj 域，实测核实）
    def _call_stock_trade_statistic(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_stock_trade_statistic(limit=int(p.get("limit", 24)))

    # Phase 17.35 call function — 个股资金流排名（东财 push2 clist，实测核实）
    def _call_stock_fund_flow_rank(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_stock_fund_flow_rank(
            sort=str(p.get("sort") or "main"),
            order=str(p.get("order") or "desc"),
            page_size=int(p.get("page_size", 100)),
        )

    # Phase 17.36 call functions — 融资融券·市场历史（东财 rzrq 域，实测核实）
    def _call_margin_market_hist(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_margin_market_hist(
            market=str(p.get("market") or "sh"), limit=int(p.get("limit", 60))
        )

    # Phase 17.36 call functions — 股东/高管增减持·市场概况（东财 gdggcg 域，实测核实）
    def _call_holder_change_summary(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_holder_change_summary(
            kind=str(p.get("kind") or "shareholder"),
            period=str(p.get("period") or "day"),
            limit=int(p.get("limit", 60)),
        )

    # Phase 17.37 call function — 十大股东（东财 F10，实测核实）
    def _call_top_holders(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_top_holders(
            ticker,
            end_date=str(p.get("end_date") or ""),
            limit=int(p.get("limit", 40)),
        )

    # Phase 17.68 call function — 大笔成交复盘（腾讯 T-1 分笔，实测核实）
    def _call_tick_big_trades(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_tick_big_trades(
            ticker,
            threshold=float(p.get("threshold", 2_000_000)),
            pages=int(p.get("pages", 3)),
        )

    # Phase 17.18 call function — 打新收益率（东财 RPTA_APP_IPOAPPLY，实测核实）
    def _call_ipo_yield(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_ipo_yield(
            order=str(p.get("order", "date")),
            start_date=str(p.get("start_date", "") or "").strip(),
            end_date=str(p.get("end_date", "") or "").strip(),
            page_size=int(p.get("page_size", 100)),
        )

    # Phase 17.20 call function — 机构调研明细（东财 RPT_ORG_SURVEY，实测核实）
    def _call_org_survey(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_org_survey(
            start_date=str(p.get("start_date", "") or "").strip(),
            end_date=str(p.get("end_date", "") or "").strip(),
            page_size=int(p.get("page_size", 100)),
        )

    # Phase 12.05 call function — 研报流（东财 reportapi，实测核实）
    def _call_research_reports(ticker: str, date: str, p: dict[str, Any]) -> str:
        return get_research_reports(
            ticker if is_astock_code(ticker) else None,
            date=date,
            page_size=int(p.get("page_size", 30)),
        )

    # Phase 10 call functions — return markdown strings
    def _call_fund_purchase(ticker: str, date: str, p: dict[str, Any]) -> str:
        data = get_fund_purchase()
        if not data or not data.get("all"):
            return "暂无基金发行数据"
        lines = ["# 基金发行列表\n"]
        lines.append(f"共 {data.get('total', 0)} 只基金\n")
        lines.append("| 基金代码 | 基金简称 | 基金类型 | 最新净值 | 净值日期 | 申购状态 | 赎回状态 | 下一开放日 | 最低购买 | 日累计限额 | 手续费 |")
        lines.append("|---------|---------|---------|---------|---------|---------|---------|---------|---------|---------|--------|")
        for item in data.get("all", [])[:50]:
            values = [item.get(key, "-") for key in ("code", "name", "type", "nav", "nav_date", "subscribe_status", "redeem_status", "next_open", "min_buy", "daily_limit", "fee_rate")]
            lines.append("| " + " | ".join(str(value) for value in values) + " |")
        return "\n".join(lines)

    def _call_fund_announcement(ticker: str, date: str, p: dict[str, Any]) -> str:
        data = get_fund_announcement()
        if not data:
            return "暂无基金公告数据"
        lines = ["# 基金公告\n"]
        for key in ["reports", "dividends", "personnel"]:
            items = data.get(key, [])
            if not items:
                continue
            lines.extend([f"## {key}", ""])
            headers = list(dict.fromkeys(column for item in items for column in item))
            lines.append("| " + " | ".join(headers) + " |")
            lines.append("| " + " | ".join("---" for _ in headers) + " |")
            for item in items[:50]:
                lines.append("| " + " | ".join(str(item.get(column, "-")) for column in headers) + " |")
        return "\n".join(lines)

    def _call_fund_scale(ticker: str, date: str, p: dict[str, Any]) -> str:
        data = get_fund_scale()
        items = data.get("by_type", []) if data else []
        if not items:
            return "暂无基金规模数据"
        lines = ["# 基金规模统计\n"]
        headers = list(dict.fromkeys(column for item in items for column in item))
        lines.extend(["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"])
        for item in items:
            lines.append("| " + " | ".join(str(item.get(column, "-")) for column in headers) + " |")
        return "\n".join(lines)

    def _call_fund_open_info(ticker: str, date: str, p: dict[str, Any]) -> str:
        data = get_fund_open_info()
        items = data.get("items", []) if data else []
        if not items:
            return "暂无开放式基金数据"
        lines = ["# 开放式基金信息\n", f"共 {data.get('total', 0)} 只\n"]
        headers = list(dict.fromkeys(column for item in items for column in item))
        lines.extend(["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"])
        for item in items:
            lines.append("| " + " | ".join(str(item.get(column, "-")) for column in headers) + " |")
        return "\n".join(lines)

    def _call_industry_chain_overview(ticker: str, date: str, p: dict[str, Any]) -> str:
        data = get_industry_chain_overview()
        if not data:
            return "暂无产业链数据"
        lines = ["# 产业链平台\n"]
        cats = data.get("categories", {}).get("categories", {})
        lines.append(f"## 分类 ({len(cats)} 个大类)\n")
        for cat, subs in list(cats.items())[:10]:
            lines.append(f"### {cat}")
            if subs:
                for s in subs[:5]:
                    lines.append(f"- {s}")
        chains = data.get("chains", {})
        for section in ["hot", "new", "all"]:
            items = chains.get(section, [])
            if items:
                lines.append(f"\n## {section}\n")
                for item in items[:10]:
                    lines.append(f"- {item.get('name', '')} ({item.get('change_pct', 0):.2f}%)")
        return "\n".join(lines)

    def _call_industry_chain_categories(ticker: str, date: str, p: dict[str, Any]) -> str:
        data = get_industry_chain_categories()
        if not data:
            return "暂无产业链分类数据"
        lines = ["# 产业链分类\n"]
        for cat, subs in data.get("categories", {}).items():
            lines.append(f"## {cat}")
            if subs:
                for s in subs:
                    lines.append(f"- {s}")
        return "\n".join(lines)

    def _call_industry_chain_chains(ticker: str, date: str, p: dict[str, Any]) -> str:
        data = get_industry_chain_chains()
        if not data:
            return "暂无产业链卡片数据"
        lines = ["# 产业链卡片\n"]
        for section in ["hot", "new", "all"]:
            items = data.get(section, [])
            if items:
                lines.append(f"## {section}\n")
                for item in items:
                    pct = item.get("change_pct", 0)
                    lines.append(f"- {item.get('name', '')} ({pct:+.2f}%)")
        return "\n".join(lines)

    def _call_industry_data_overview(ticker: str, date: str, p: dict[str, Any]) -> str:
        data = get_industry_data_overview()
        if not data:
            return "暂无行业数据"
        lines = ["# 行业数据\n"]
        # Categories
        cats = data.get("list", {}).get("categories", [])
        lines.append(f"## 行业分类 ({len(cats)})\n")
        for c in cats:
            lines.append(f"- {c}")
        # Commodities
        commodities = data.get("commodity", {}).get("commodities", [])
        if commodities:
            lines.append("\n## 商品价格\n")
            for c in commodities:
                lines.append(f"### {c.get('name', '')} ({c.get('unit', '')})")
                lines.append(f"价格: {c.get('price', '--')}  涨跌: {c.get('change', 0):+.2f} ({c.get('change_pct', 0):+.2f}%)")
                hist = c.get("history", [])
                if hist:
                    lines.append("\n| 日期 | 价格 | 涨跌 | 涨跌幅 |")
                    lines.append("|-----|-----|-----|-------|")
                    for h in hist[:10]:
                        lines.append(f"| {h.get('date','')} | {h.get('price','')} | {h.get('change',0):+.2f} | {h.get('change_pct',0):+.2f}% |")
        return "\n".join(lines)

    def _call_industry_list(ticker: str, date: str, p: dict[str, Any]) -> str:
        data = get_industry_list()
        if not data or not data.get("industries"):
            return "暂无行业板块数据"
        lines = ["# 行业板块列表\n"]
        lines.append(f"共 {data.get('total', 0)} 个行业\n")
        lines.append("| 板块名称 | 涨跌幅 | 总市值 | 换手率 | 涨/跌 |")
        lines.append("|---------|-------|-------|-------|-------|")
        for item in data.get("industries", [])[:30]:
            cap = item.get("total_market_cap", 0)
            cap_str = f"{cap/1e8:.0f}亿" if cap else "--"
            lines.append(f"| {item.get('name','')} | {item.get('change_pct',0):+.2f}% | {cap_str} | {item.get('turnover_rate',0):.2f}% | {item.get('up_count',0)}/{item.get('down_count',0)} |")
        return "\n".join(lines)

    def _call_industry_detail(ticker: str, date: str, p: dict[str, Any]) -> str:
        name = str(p.get("name", ""))
        data = get_industry_detail(name=name)
        if not data:
            return "暂无行业详情数据"
        lines = [f"# {name} 行业详情\n"]
        stocks = data.get("stocks", [])
        if stocks:
            lines.append(f"## 成分股 ({len(stocks)})\n")
            for s in stocks[:20]:
                lines.append(f"- {s}")
        history = data.get("history", [])
        if history:
            lines.append(f"\n## 近期走势\n")
            for h in history[:10]:
                lines.append(f"- {h}")
        return "\n".join(lines)

    def _call_industry_commodity(ticker: str, date: str, p: dict[str, Any]) -> str:
        data = get_industry_commodity()
        if not data or not data.get("commodities"):
            return "暂无商品数据"
        lines = ["# 商品价格\n"]
        for c in data.get("commodities", []):
            lines.append(f"## {c.get('name', '')} ({c.get('unit', '')})")
            lines.append(f"价格: {c.get('price', '--')}  涨跌: {c.get('change', 0):+.2f} ({c.get('change_pct', 0):+.2f}%)")
            hist = c.get("history", [])
            if hist:
                lines.append("\n| 日期 | 价格 | 涨跌 | 涨跌幅 |")
                lines.append("|-----|-----|-----|-------|")
                for h in hist:
                    lines.append(f"| {h.get('date','')} | {h.get('price','')} | {h.get('change',0):+.2f} | {h.get('change_pct',0):+.2f}% |")
        return "\n".join(lines)

    def _call_macro_overview(ticker: str, date: str, p: dict[str, Any]) -> str:
        """宏观总览（Phase 15.03 结构化改版）— 四项最新读数速览表.

        GDP 累计值/同比取自 ``get_macro_gdp`` 首行（最新报告期）；CPI 取
        ``monthly`` 按日期最大的一条（akshare 返回升序）；PMI 取企业景气指数
        按季度最大的一条。明细时序由宏观 Tab 的 macro_gdp/cpi/pmi 面板展示。
        """
        data = get_macro_overview()
        rows: list[tuple[str, str, str]] = []
        gdp = data.get("gdp", {}) if data else {}
        trend = gdp.get("trend") or []
        growth = gdp.get("growth") or []
        cpi_monthly = (data.get("cpi", {}) or {}).get("monthly") or []
        pmi_data = (data.get("pmi", {}) or {}).get("data") or []
        if trend:
            q0 = trend[0]
            val = _num(str(q0.get("gdp", 0)))
            rows.append(("GDP累计(亿元)", f"{val:.0f}" if val is not None else "-", str(q0.get("quarter", "-"))))
        if growth:
            g0 = growth[0]
            val = _num(str(g0.get("gdp_growth", 0)))
            rows.append(("GDP同比%", f"{val:.2f}" if val is not None else "-", str(g0.get("quarter", "-"))))
        if cpi_monthly:
            latest = max(cpi_monthly, key=lambda r: str(r.get("日期", "")))
            val = _num(str(latest.get("今值", "")))
            rows.append(("CPI最新读数%", f"{val:.2f}" if val is not None else "-", str(latest.get("日期", "-"))[:10]))
        if pmi_data:
            latest = max(pmi_data, key=lambda r: str(r.get("季度", "")))
            val = _num(str(latest.get("企业景气指数-指数", "")))
            rows.append(("企业景气指数", f"{val:.1f}" if val is not None else "-", str(latest.get("季度", "-"))))
        if not rows:
            return "# 宏观总览 | 暂无数据\n\n⚠️ 宏观数据源均不可用。"
        body = "\n".join(f"{m} | {v} | {q}" for m, v, q in rows)
        return "\n".join([
            "# 宏观总览",
            "# Source: akshare macro_china_gdp / cpi_monthly / enterprise_boom_index",
            f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "指标 | 最新值 | 期间",
            body,
        ])

    def _call_macro_gdp(ticker: str, date: str, p: dict[str, Any]) -> str:
        data = get_macro_gdp()
        if not data or not data.get("trend"):
            return "暂无GDP数据"
        lines = ["# 国内生产总值(GDP)\n"]
        lines.append("## 趋势\n")
        lines.append("| 季度 | GDP(亿元) | 第一产业 | 第二产业 | 第三产业 |")
        lines.append("|-----|---------|---------|---------|--------|")
        for q in data.get("trend", [])[:12]:
            lines.append(f"| {q.get('quarter','')} | {q.get('gdp',0):.0f} | {q.get('primary',0):.0f} | {q.get('secondary',0):.0f} | {q.get('tertiary',0):.0f} |")
        struct = data.get("structure", [])
        if struct:
            lines.append("\n## 产业结构占比\n")
            lines.append("| 季度 | 第一产业% | 第二产业% | 第三产业% |")
            lines.append("|-----|---------|---------|---------|")
            for q in struct[:12]:
                lines.append(f"| {q.get('quarter','')} | {q.get('primary_pct',0):.2f} | {q.get('secondary_pct',0):.2f} | {q.get('tertiary_pct',0):.2f} |")
        return "\n".join(lines)

    def _call_macro_cpi(ticker: str, date: str, p: dict[str, Any]) -> str:
        data = get_macro_cpi()
        if not data:
            return "暂无CPI数据"
        lines = ["# 消费者物价指数(CPI)\n"]
        monthly = data.get("monthly", [])
        if monthly:
            lines.append("## 月度CPI\n")
            for item in monthly[:15]:
                lines.append(f"- {item}")
        yearly = data.get("yearly", [])
        if yearly:
            lines.append("\n## 年度CPI\n")
            for item in yearly[:10]:
                lines.append(f"- {item}")
        return "\n".join(lines)

    def _call_macro_pmi(ticker: str, date: str, p: dict[str, Any]) -> str:
        data = get_macro_pmi()
        if not data or not data.get("data"):
            return "暂无PMI数据"
        lines = ["# 采购经理人指数(PMI)\n"]
        for item in data.get("data", [])[:15]:
            lines.append(f"- {item}")
        return "\n".join(lines)

    def _call_stock_info_panel(ticker: str, date: str, p: dict[str, Any]) -> str:
        """个股信息聚合面板（Phase 15.03 结构化改版）— 四节管道表.

        财务摘要 / 股东变动（同花顺）/ 基金持仓 / 分红，供
        ``_parse_stock_info_panel`` 按节解析。
        """
        data = get_stock_info_panel(code=ticker)
        if not data:
            return "# 个股信息面板 | 暂无数据"
        lines = [
            "# 个股信息面板",
            "# Source: akshare stock_financial_abstract / shareholder_change_ths / …",
            f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
        ]
        fin = data.get("financial", {}) or {}
        fin_rows: list[str] = []
        for label, block in (
            ("营业总收入", fin.get("revenue", {}) or {}),
            ("归母净利润", fin.get("net_profit", {}) or {}),
            ("扣非净利润", fin.get("non_recurring", {}) or {}),
            ("货币资金", fin.get("cash", {}) or {}),
        ):
            if not block or block.get("value") is None:
                continue
            val = _num(str(block.get("value")))
            yoy = _num(str(block.get("yoy"))) if block.get("yoy") is not None else None
            val_s = f"{val:.2f}" if val is not None else "-"
            yoy_s = f"{yoy:.2f}" if yoy is not None else "-"
            fin_rows.append(f"{label} | {val_s} | {yoy_s}")
        if fin_rows:
            lines += ["## 财务摘要", "指标 | 数值(亿) | 同比%", *fin_rows, ""]
        sh = data.get("shareholder", {}) or {}
        sh_rows = []
        for s in (sh.get("shareholders") or [])[:5]:
            sh_rows.append(" | ".join([
                str(s.get("name", "-") or "-"),
                str(s.get("change", "-") or "-"),
                str(s.get("avg_price", "-") or "-"),
                str(s.get("remaining", "-") or "-"),
                str(s.get("period", "-") or "-"),
                str(s.get("method", "-") or "-"),
            ]))
        if sh_rows:
            lines += ["## 股东变动", "股东 | 变动数量 | 交易均价 | 剩余股份 | 变动期间 | 变动途径", *sh_rows, ""]
        fund = data.get("fund", {}) or {}
        fund_rows = []
        for f_item in (fund.get("funds") or [])[:10]:
            pct = _num(str(f_item.get("pct", "")))
            val = _num(str(f_item.get("value", "")))
            fund_rows.append(" | ".join([
                str(f_item.get("name", "-") or "-"),
                f"{pct:.2f}" if pct is not None else "-",
                f"{val / 1e8:.2f}" if val is not None else "-",
            ]))
        if fund_rows:
            lines += ["## 基金持仓", "基金 | 持股% | 市值(亿)", *fund_rows, ""]
        div = data.get("dividend", {}) or {}
        div_rows = []
        for d in (div.get("dividends") or [])[:5]:
            dv = _num(str(d.get("dividend", "")))
            div_rows.append(" | ".join([
                str(d.get("date", "-") or "-"),
                f"{dv:.3f}" if dv is not None else "-",
                str(d.get("status", "-") or "-"),
            ]))
        if div_rows:
            lines += ["## 分红", "日期 | 派息(元) | 状态", *div_rows, ""]
        if not (fin_rows or sh_rows or fund_rows or div_rows):
            return f"# 个股信息面板 | {ticker} | 暂无数据\n\n⚠️ 各数据源均不可用。"
        return "\n".join(lines)

    def _make_financial(fn: Callable[..., str]) -> Callable[[str, str, dict[str, Any]], str]:
        def _call(ticker: str, date: str, p: dict[str, Any]) -> str:
            return fn(ticker, freq=str(p.get("freq", "quarterly")), curr_date=date)

        return _call

    return {
        "chip_distribution": {"call": _call_chip, "parse": _parse_chip_distribution},
        "dragon_tiger": {"call": _call_dragon, "parse": _parse_dragon_tiger},
        "northbound_flow": {"call": _call_northbound, "parse": _parse_northbound},
        "concept_blocks": {"call": _call_concept, "parse": _parse_concept_blocks},
        "profit_forecast": {"call": _call_profit, "parse": _parse_profit_forecast},
        "lockup_expiry": {"call": _call_lockup, "parse": _parse_lockup_expiry},
        "industry_comparison": {"call": _call_industry, "parse": _parse_industry_comparison},
        "hot_stocks": {"call": _call_hot, "parse": _parse_hot_stocks},
        "insider_transactions": {"call": _call_insider, "parse": _parse_insider_transactions},
        "balance_sheet": {
            "call": _make_financial(get_balance_sheet),
            "parse": _parse_financial_csv,
        },
        "cashflow": {
            "call": _make_financial(get_cashflow),
            "parse": _parse_financial_csv,
        },
        "income_statement": {
            "call": _make_financial(get_income_statement),
            "parse": _parse_financial_csv,
        },
        # Phase 7: new features
        "ipo_declaration": {"call": _call_ipo_decl, "parse": _parse_ipo_declaration},
        "ipo_listing": {"call": _call_ipo_list, "parse": _parse_ipo_listing},
        "margin_detail": {"call": _call_margin_detail, "parse": _parse_margin_detail},
        "margin_market_stat": {"call": _call_margin_stat, "parse": _parse_margin_market_stat},
        "margin_industry": {"call": _call_margin_industry, "parse": _parse_margin_industry},
        "investment_calendar": {"call": _call_investment_calendar, "parse": _parse_investment_calendar},
        "seat_activity": {"call": _call_seat_activity, "parse": _parse_seat_activity},
        "stock_activity": {"call": _call_stock_activity, "parse": _parse_stock_activity},
        # Phase 9: new features — cache_ttl per Phase 9 spec §6 (ticket 11):
        # 当日行情类短 TTL，季报类长 TTL；未声明者沿用默认（交易日 4h / 盘后 24h）
        "block_trade_detail": {"call": _call_block_detail, "parse": _parse_block_trade_detail, "cache_ttl": 3600},
        "block_trade_industry": {"call": _call_block_industry, "parse": _parse_block_trade_industry, "cache_ttl": 86400},
        "block_trade_market_stat": {"call": _call_block_market_stat, "parse": _parse_block_trade_market_stat, "cache_ttl": 3600},
        "dividend_bonus": {"call": _call_dividend, "parse": _parse_dividend_bonus, "cache_ttl": 86400},
        "earnings_forecast": {"call": _call_earnings_fc, "parse": _parse_earnings_forecast, "cache_ttl": 86400},
        "earnings_express": {"call": _call_earnings_ex, "parse": _parse_earnings_express, "cache_ttl": 86400},
        "analyst_rating": {"call": _call_analyst, "parse": _parse_analyst_rating, "cache_ttl": 21600},
        # 工单 17 余项: 一致预期（评级汇总+EPS 共识+目标价区间，随研报更新 → 24h）
        "consensus_estimate": {"call": _call_consensus_estimate, "parse": _parse_consensus_estimate, "cache_ttl": 86400},
        "institutional_hold": {"call": _call_inst_hold, "parse": _parse_institutional_hold, "cache_ttl": 259200},
        # Phase 12.01: 板块资金流（东财 datacenter，日频+盘中刷新，当日 1h）
        "industry_fund_flow": {"call": _call_industry_fund_flow, "parse": _parse_board_fund_flow, "cache_ttl": 3600},
        "concept_fund_flow": {"call": _call_concept_fund_flow, "parse": _parse_board_fund_flow, "cache_ttl": 3600},
        # Phase 12.02: 持仓股东（东财 datacenter/F10，实测核实；个股级）
        "holder_num": {"call": _call_holder_num, "parse": _parse_holder_num, "cache_ttl": 86400},
        "free_holders": {"call": _call_free_holders, "parse": _parse_free_holders, "cache_ttl": 259200},
        "holder_increase": {"call": _call_holder_increase, "parse": _parse_holder_increase},
        # Phase 12.03: 公司行动（东财 datacenter，实测核实；回购/质押）
        "pledge_market": {"call": _call_pledge_market, "parse": _parse_pledge_market, "cache_ttl": 86400},
        "pledge_industry": {"call": _call_pledge_industry, "parse": _parse_pledge_industry, "cache_ttl": 86400},
        "pledge_stock": {"call": _call_pledge_stock, "parse": _parse_pledge_stock, "cache_ttl": 86400},
        "buyback": {"call": _call_buyback, "parse": _parse_buyback},
        # Phase 12.06: 可转债列表（东财 datacenter，实测核实）
        "convert_bond_list": {"call": _call_convert_bond_list, "parse": _parse_convert_bond_list, "cache_ttl": 3600},
        # Phase 15.01: 商誉（东财 datacenter 特色数据；季报级 → 24h）
        "goodwill_market": {"call": _call_goodwill_market, "parse": _parse_goodwill_market, "cache_ttl": 86400},
        "goodwill_industry": {"call": _call_goodwill_industry, "parse": _parse_goodwill_industry, "cache_ttl": 86400},
        "goodwill_stock": {"call": _call_goodwill_stock, "parse": _parse_goodwill_stock, "cache_ttl": 86400},
        "goodwill_predict": {"call": _call_goodwill_predict, "parse": _parse_goodwill_predict, "cache_ttl": 86400},
        # Phase 15.01: 股东大会（东财 datacenter；公告级 → 默认 TTL）
        "shareholder_meeting": {"call": _call_shareholder_meeting, "parse": _parse_shareholder_meeting},
        # Phase 15.02: 再融资（增发/配股）（东财 datacenter；发行级 → 默认 TTL）
        "seo_detail": {"call": _call_seo_detail, "parse": _parse_seo_detail},
        "rights_issue": {"call": _call_rights_issue, "parse": _parse_rights_issue},
        # Phase 15.02: 估值分析（东财 datacenter；日频 → 6h）
        "valuation_analysis": {"call": _call_valuation_analysis, "parse": _parse_valuation_analysis, "cache_ttl": 21600},
        # Phase 15.02: 高管持股变动（东财 datacenter；公告级 → 默认 TTL）
        "executive_hold": {"call": _call_executive_hold, "parse": _parse_executive_hold},
        # Phase 16.01: 公司大事（重大合同/并购重组）（东财 datacenter；公告级 → 默认 TTL）
        "major_contract": {"call": _call_major_contract, "parse": _parse_major_contract},
        "mna_activity": {"call": _call_mna_activity, "parse": _parse_mna_activity},
        # Phase 16.02: 委托理财（东财 datacenter；公告级 → 默认 TTL；统计 → 24h）
        "wealth_mgmt": {"call": _call_wealth_mgmt, "parse": _parse_wealth_mgmt},
        "wealth_mgmt_stat": {"call": _call_wealth_mgmt_stat, "parse": _parse_wealth_mgmt_stat, "cache_ttl": 86400},
        # Phase 16.02: 预约披露（东财 datacenter；日频 → 6h）
        "disclosure_appoint": {"call": _call_disclosure_appoint, "parse": _parse_disclosure_appoint, "cache_ttl": 21600},
        # Phase 16.03: 关联交易（东财 datacenter；公告级 → 默认 TTL）
        "related_trade": {"call": _call_related_trade, "parse": _parse_related_trade},
        # Phase 16.03: 期权龙虎榜（东财 datacenter；日频 → 默认 TTL）
        "option_billboard": {"call": _call_option_billboard, "parse": _parse_option_billboard},
        # Phase 16.04: 转融通（东财 datacenter；明细为 2024-09-30 冻结历史 → 24h，
        # 月度统计月频 → 24h，费率日频 → 6h）
        "lending_detail": {"call": _call_lending_detail, "parse": _parse_lending_detail, "cache_ttl": 86400},
        "lending_monthly": {"call": _call_lending_monthly, "parse": _parse_lending_monthly, "cache_ttl": 86400},
        "lending_rate": {"call": _call_lending_rate, "parse": _parse_lending_rate, "cache_ttl": 21600},
        # Phase 17.01: 停复牌（东财 datacenter；市场-日期型 → 默认 TTL）
        "suspend_resume": {"call": _call_suspend_resume, "parse": _parse_suspend_resume},
        # Phase 17.01: 公司证券投资（东财 datacenter；报告期 → 24h）
        "stock_investment": {"call": _call_stock_investment, "parse": _parse_stock_investment, "cache_ttl": 86400},
        # Phase 17.04: 业绩报表（东财 datacenter；季报级 → 24h）
        "earnings_report": {"call": _call_earnings_report, "parse": _parse_earnings_report, "cache_ttl": 86400},
        # Phase 17.05: 核心题材（东财 F10；低频 → 24h）
        "core_themes": {"call": _call_core_themes, "parse": _parse_core_themes, "cache_ttl": 86400},
        # Phase 17.06: 涨停板行情五池（东财 push2ex；日频 → 默认 TTL）
        "zt_pool": {"call": _call_zt_pool, "parse": _parse_limit_pool},
        "dt_pool": {"call": _call_dt_pool, "parse": _parse_limit_pool},
        "zb_pool": {"call": _call_zb_pool, "parse": _parse_limit_pool},
        "qs_pool": {"call": _call_qs_pool, "parse": _parse_limit_pool},
        "cx_pool": {"call": _call_cx_pool, "parse": _parse_limit_pool},
        # Phase 17.07: 千股千评（东财 datacenter；日频 → 默认 TTL）
        "stock_comment": {"call": _call_stock_comment, "parse": _parse_stock_comment},
        # Phase 17.08: 指数成分股（东财 datacenter；日频快照 → 默认 TTL）
        "index_constituents": {
            "call": _call_index_constituents,
            "parse": _parse_index_constituents,
        },
        # Phase 17.09: 一致行动人（东财 datacenter；报告期频 → 默认 TTL）
        "concerted_action": {
            "call": _call_concerted_action,
            "parse": _parse_concerted_action,
        },
        # Phase 17.10: 股东/高管增减持排名（东财 gdggcg 域；快照日频 → 默认 TTL）
        "holder_change_rank": {
            "call": _call_holder_change_rank,
            "parse": _parse_holder_change_rank,
        },
        # Phase 17.11: 沪深港通（东财 hsgt 域；日频/报告期 → 默认 TTL）
        "hsgt_flow": {
            "call": _call_hsgt_flow,
            "parse": _parse_hsgt_flow,
        },
        # Phase 17.12: 国家队 / 重要机构持股（东财 gjdcg 域；报告期 → 默认 TTL）
        "national_hold": {
            "call": _call_national_hold,
            "parse": _parse_national_hold,
        },
        # Phase 17.13: 沪深港通持股（东财 hsgtcg 域；报告期/日频 → 默认 TTL）
        "hsgt_hold": {
            "call": _call_hsgt_hold,
            "parse": _parse_hsgt_hold,
        },
        # Phase 17.15: 机构持仓股（东财 zlsj 域；季报级 → 24h）
        "inst_hold_rank": {
            "call": _call_inst_hold_rank,
            "parse": _parse_inst_hold_rank,
            "cache_ttl": 86400,
        },
        # Phase 17.16: 限售解禁（东财 xsjj 域；解禁日历日频 → 默认 TTL）
        "share_lift": {
            "call": _call_share_lift,
            "parse": _parse_share_lift,
        },
        # Phase 17.17: 股东户数排行（东财 gdhs 域；报告期快照 → 24h）
        "holder_num_rank": {
            "call": _call_holder_num_rank,
            "parse": _parse_holder_num_rank,
            "cache_ttl": 86400,
        },
        # Phase 17.18: 打新收益率（东财 RPTA_APP_IPOAPPLY；上市日频 → 默认 TTL）
        "ipo_yield": {
            "call": _call_ipo_yield,
            "parse": _parse_ipo_yield,
        },
        # Phase 17.19: 宏观·银行货币（东财 cjsj 域；RRR 事件驱动 / 信贷月频 → 24h）
        "macro_rrr": {"call": _call_macro_rrr, "parse": _parse_macro_rrr, "cache_ttl": 86400},
        "macro_credit": {"call": _call_macro_credit, "parse": _parse_macro_credit, "cache_ttl": 86400},
        # Phase 17.20: 机构调研明细（东财 RPT_ORG_SURVEY；公告日频 → 24h）
        "org_survey": {"call": _call_org_survey, "parse": _parse_org_survey, "cache_ttl": 86400},
        # Phase 17.21: 货币供应量 M2/M1/M0（东财 cjsj 域；月频 → 24h）
        "macro_supply": {"call": _call_macro_supply, "parse": _parse_macro_supply, "cache_ttl": 86400},
        # Phase 17.22: 宏观·增长与需求（东财 cjsj 域；月频 → 24h）
        "macro_retail": {"call": _call_macro_retail, "parse": _parse_macro_retail, "cache_ttl": 86400},
        "macro_industrial": {"call": _call_macro_industrial, "parse": _parse_macro_industrial, "cache_ttl": 86400},
        "macro_investment": {"call": _call_macro_investment, "parse": _parse_macro_investment, "cache_ttl": 86400},
        # Phase 17.23: 宏观·对外经济（东财 cjsj 域；月频 → 24h）
        "macro_customs": {"call": _call_macro_customs, "parse": _parse_macro_customs, "cache_ttl": 86400},
        "macro_reserves": {"call": _call_macro_reserves, "parse": _parse_macro_reserves, "cache_ttl": 86400},
        # Phase 17.24: 宏观·财政收支（东财 cjsj 域；财政月频 / 税收季频 → 24h）
        "macro_fiscal_income": {"call": _call_macro_fiscal_income, "parse": _parse_macro_fiscal_income, "cache_ttl": 86400},
        "macro_tax": {"call": _call_macro_tax, "parse": _parse_macro_tax, "cache_ttl": 86400},
        # Phase 17.25: 宏观·景气与价格指数（东财 cjsj 域；季/月频 → 24h）
        "macro_boom_index": {"call": _call_macro_boom_index, "parse": _parse_macro_boom_index, "cache_ttl": 86400},
        "macro_consumer_confidence": {"call": _call_macro_consumer_confidence, "parse": _parse_macro_consumer_confidence, "cache_ttl": 86400},
        "macro_goods_index": {"call": _call_macro_goods_index, "parse": _parse_macro_goods_index, "cache_ttl": 86400},
        # Phase 17.26: 宏观·货币补充与外商直接投资（东财 cjsj 域；月/年频 → 24h）
        "macro_forex_deposit": {"call": _call_macro_forex_deposit, "parse": _parse_macro_forex_deposit, "cache_ttl": 86400},
        "macro_forex_loan": {"call": _call_macro_forex_loan, "parse": _parse_macro_forex_loan, "cache_ttl": 86400},
        "macro_fdi": {"call": _call_macro_fdi, "parse": _parse_macro_fdi, "cache_ttl": 86400},
        # Phase 17.27: 宏观·房价指数（东财 cjsj 域；月频 → 24h）
        "macro_house_price": {"call": _call_macro_house_price, "parse": _parse_macro_house_price, "cache_ttl": 86400},
        # Phase 17.28: 宏观·利率与国债收益率（东财 cjsj 域；LPR 月频/收益率日频 → 24h）
        "macro_lpr": {"call": _call_macro_lpr, "parse": _parse_macro_lpr, "cache_ttl": 86400},
        "macro_treasury_yield": {"call": _call_macro_treasury_yield, "parse": _parse_macro_treasury_yield, "cache_ttl": 86400},
        # Phase 17.29: 资金流向历史（东财 push2his fflow daykline；日频 → 默认 TTL）
        "stock_fund_flow_hist": {"call": _call_stock_fund_flow_hist, "parse": _parse_stock_fund_flow_hist},
        "market_fund_flow_hist": {"call": _call_market_fund_flow_hist, "parse": _parse_market_fund_flow_hist},
        # Phase 17.40: 板块资金流历史（东财 push2his fflow secid=90.BKxxxx；日频 → 默认 TTL）
        "board_fund_flow_hist": {"call": _call_board_fund_flow_hist, "parse": _parse_board_fund_flow_hist},
        # Phase 17.30: 成品油价格（东财 cjsj 域；调价周期约 10 日 → 24h）
        "macro_oil_price": {"call": _call_macro_oil_price, "parse": _parse_macro_oil_price, "cache_ttl": 86400},
        "macro_oil_adjust": {"call": _call_macro_oil_adjust, "parse": _parse_macro_oil_adjust, "cache_ttl": 86400},
        # Phase 17.31: 龙虎榜·机构与个股统计（东财 lhb 域；榜单日频/周期统计 → 24h）
        "lhb_org_daily": {"call": _call_lhb_org_daily, "parse": _parse_lhb_org_daily, "cache_ttl": 86400},
        "lhb_org_seat": {"call": _call_lhb_org_seat, "parse": _parse_lhb_org_seat, "cache_ttl": 86400},
        "lhb_stock_statistic": {"call": _call_lhb_stock_statistic, "parse": _parse_lhb_stock_statistic, "cache_ttl": 86400},
        # Phase 17.34: 龙虎榜·营业部统计（东财 lhb 域营业部维度；榜单日频/周期统计 → 24h）
        "lhb_seat_daily": {"call": _call_lhb_seat_daily, "parse": _parse_lhb_seat_daily, "cache_ttl": 86400},
        "lhb_seat_statistic": {"call": _call_lhb_seat_statistic, "parse": _parse_lhb_seat_statistic, "cache_ttl": 86400},
        "lhb_seat_return": {"call": _call_lhb_seat_return, "parse": _parse_lhb_seat_return, "cache_ttl": 86400},
        # Phase 17.34: 个股融资融券历史（东财 rzrq 域个股维度；日频 → 默认 TTL）
        "margin_stock_hist": {"call": _call_margin_stock_hist, "parse": _parse_margin_stock_hist},
        # Phase 17.34: 宏观·PPI（东财 cjsj 域；月频 → 24h）
        "macro_ppi": {"call": _call_macro_ppi, "parse": _parse_macro_ppi, "cache_ttl": 86400},
        # Phase 17.35: 融资融券·板块区间明细（东财 rzrq 域；区间日频 → 24h）
        "margin_board_interval": {"call": _call_margin_board_interval, "parse": _parse_margin_board_interval, "cache_ttl": 86400},
        # Phase 17.35: 全国股票交易统计月度（东财 cjsj 域；月频 → 24h）
        "stock_trade_statistic": {"call": _call_stock_trade_statistic, "parse": _parse_stock_trade_statistic, "cache_ttl": 86400},
        # Phase 17.35: 个股资金流排名（东财 push2 clist；实时 → 默认 TTL）
        "stock_fund_flow_rank": {"call": _call_stock_fund_flow_rank, "parse": _parse_stock_fund_flow_rank},
        # Phase 17.36: 融资融券·市场历史（东财 rzrq 域；日频 → 24h）
        "margin_market_hist": {"call": _call_margin_market_hist, "parse": _parse_margin_market_hist, "cache_ttl": 86400},
        # Phase 17.36: 股东/高管增减持·市场概况（东财 gdggcg 域；日/月/季频 → 24h）
        "holder_change_summary": {"call": _call_holder_change_summary, "parse": _parse_holder_change_summary, "cache_ttl": 86400},
        # Phase 17.37: 十大股东（东财 F10；报告期频 → 24h）
        "top_holders": {"call": _call_top_holders, "parse": _parse_top_holders, "cache_ttl": 86400},
        # Phase 17.68: 大笔成交复盘（腾讯 T-1 分笔；日频 → 默认 TTL）
        "tick_big_trades": {"call": _call_tick_big_trades, "parse": _parse_tick_big_trades},
        # Phase 12.04: 公司公告（东财 np-anotice，实测核实；及时性 → 默认 TTL）
        "stock_notices": {"call": _call_stock_notices, "parse": _parse_stock_notices},
        # Phase 12.05: 研报流（东财 reportapi，实测核实；券商观点 → 默认 TTL）
        "research_reports": {"call": _call_research_reports, "parse": _parse_research_reports},
        # Phase 15.03 收口：三个孤儿 feature 转结构化（passthrough 5 → 2）
        "insider_change_chart": {"call": _call_insider_chart, "parse": _parse_insider_chart},
        # TongDaXin reference data (market-wide)
        "survey_interaction": {"call": _call_survey_interaction, "parse": _parse_survey_interaction},
        "company_name_changes": {"call": _call_company_name_changes, "parse": _parse_company_name_changes},
        "st_changes": {"call": _call_st_changes, "parse": _parse_st_changes},
        "neeq_abnormal_trade": {"call": _call_neeq_abnormal_trade, "parse": _passthrough_parser},
        "hk_ipo": {"call": _call_hk_ipo, "parse": _parse_hk_ipo},
        "us_ipo": {"call": _call_us_ipo, "parse": _passthrough_parser},
        "futures_position": {"call": _call_futures_position, "parse": _parse_futures_position},
        "market_statistics": {"call": _call_market_statistics, "parse": _parse_market_statistics},
        # Phase 10: TongDaXin 数据菜单新模块
        "fund_purchase": {"call": _call_fund_purchase, "parse": _parse_fund_purchase},
        "fund_announcement": {"call": _call_fund_announcement, "parse": _parse_fund_announcement},
        "fund_scale": {"call": _call_fund_scale, "parse": _parse_fund_scale},
        "fund_open_info": {"call": _call_fund_open_info, "parse": _parse_fund_open_info},
        "industry_chain_categories": {"call": _call_industry_chain_categories, "parse": _parse_industry_chain_categories},
        "industry_chain_chains": {"call": _call_industry_chain_chains, "parse": _parse_industry_chain_chains},
        "industry_chain_overview": {"call": _call_industry_chain_overview, "parse": _parse_industry_chain_overview},
        "industry_list": {"call": _call_industry_list, "parse": _parse_industry_list},
        "industry_detail": {"call": _call_industry_detail, "parse": _parse_industry_detail},
        "industry_commodity": {"call": _call_industry_commodity, "parse": _parse_industry_commodity},
        "industry_data_overview": {"call": _call_industry_data_overview, "parse": _parse_industry_data_overview},
        "macro_gdp": {"call": _call_macro_gdp, "parse": _parse_macro_gdp},
        "macro_cpi": {"call": _call_macro_cpi, "parse": _parse_macro_cpi},
        "macro_pmi": {"call": _call_macro_pmi, "parse": _parse_macro_pmi},
        # Phase 15.03 收口：宏观总览 / 个股信息聚合 转结构化
        "macro_overview": {"call": _call_macro_overview, "parse": _parse_macro_overview},
        "stock_info_panel": {"call": _call_stock_info_panel, "parse": _parse_stock_info_panel},
    }


# Materialized once at import; the underlying vendor adapters carry their own
# caches/limits so rebuilding per request would only add overhead.
FEATURE_TABLE = _build_feature_table()

# Ticket 11: hand every declared cache_ttl to the cache layer so expiry is
# explicit per feature (Phase 9 spec §6). No declaration → default TTL,
# unchanged. The ohlcv special case is preserved inside the cache layer.
for _feature_name, _feature_entry in FEATURE_TABLE.items():
    _declared_ttl = _feature_entry.get("cache_ttl")
    if _declared_ttl:
        register_feature_ttl(_feature_name, _declared_ttl)


def is_astock_code(ticker: str) -> bool:
    """Mirror of a_stock's A-share rule: exactly 6 digits after normalization."""
    t = ticker.strip().upper()
    for suffix in (".SH", ".SZ", ".BJ", ".SS"):
        if t.endswith(suffix):
            t = t[: -len(suffix)]
            break
    for prefix in ("SH", "SZ", "BJ"):
        if t.startswith(prefix):
            t = t[len(prefix):]
            break
    return t.isdigit() and len(t) == 6


class UnknownFeatureError(ValueError):
    """Raised when ``feature`` is not in the dispatch table."""


def run_astock_feature(request: AstockFeatureRequest) -> AstockFeatureResponse:
    """Dispatch one feature call and wrap the result in the envelope.

    Uses unified CacheManager for all caching — no more dual-path.
    """
    entry = FEATURE_TABLE.get(request.feature)
    if entry is None:
        raise UnknownFeatureError(
            f"Unknown feature '{request.feature}'. Available: {sorted(FEATURE_TABLE)}"
        )

    ticker = request.ticker.strip()
    mgr = get_cache(ticker)

    def _execute_source() -> Any:
        res = entry["call"](ticker, request.date, dict(request.params))
        if isinstance(res, tuple) and len(res) == 2:
            return {"data": res[0], "raw_md": res[1]}
        return res

    with mgr.fetch(
        feature=request.feature,
        date=request.date,
        source_fn=_execute_source,
        convert_box=True,
        params=dict(request.params),
    ) as (payload, hit):
        if isinstance(payload, dict) and "data" in payload and "raw_md" in payload:
            data = payload.get("data", {})
            raw_md = str(payload.get("raw_md", ""))
            if not hit:
                # Ensure normalized structure is persisted
                mgr.set(
                    request.feature,
                    request.date,
                    {"data": data, "raw_md": raw_md},
                    params=dict(request.params),
                )
            return AstockFeatureResponse(
                feature=request.feature,
                ticker=ticker,
                date=request.date,
                data=data,
                raw_md=raw_md,
            )

        if hit:
            # Backward compat: old cache format stored raw_md directly
            return AstockFeatureResponse(
                feature=request.feature,
                ticker=ticker,
                date=request.date,
                data={},
                raw_md=str(payload),
            )

        # Cache miss on legacy string output: parse the raw markdown
        raw_md = str(payload)
        data = entry["parse"](raw_md, ticker, request.date, dict(request.params))

        # Store both parsed data and raw markdown in cache
        mgr.set(
            request.feature,
            request.date,
            {"data": data, "raw_md": raw_md},
            params=dict(request.params),
        )

    return AstockFeatureResponse(
        feature=request.feature,
        ticker=ticker,
        date=request.date,
        data=data,
        raw_md=raw_md,
    )
