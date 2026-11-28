"""Chip (筹码) distribution estimation from historical OHLCV data.

Uses a simplified cost-weighted model with time decay.
Refactored into a Deep Module with dual-track output:
- Pure calculation model (`compute_chip_distribution`)
- Agent markdown formatter (`format_chip_distribution_markdown`)
- Dual-track entry point (`get_chip_distribution_structured`)
- Backward-compatible agent facade (`get_chip_distribution`)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Annotated, Any

import pandas as pd

from .utils import normalize_ticker

logger = logging.getLogger(__name__)


@dataclass
class PriceLevelChipItem:
    """One price bin of the chip distribution."""

    price: float
    ratio: float
    is_peak: bool = False


@dataclass
class ChipDistributionResult:
    """Structured calculation result of chip distribution."""

    price_levels: list[PriceLevelChipItem] = field(default_factory=list)
    current_price: float | None = None
    profit_ratio: float | None = None
    avg_cost: float | None = None
    peak_price: float | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary matching the API schema."""
        if self.error:
            return {"price_levels": [], "error": self.error}
        return {
            "price_levels": [
                {"price": lvl.price, "ratio": lvl.ratio, "is_peak": lvl.is_peak}
                for lvl in self.price_levels
            ],
            "current_price": self.current_price,
            "profit_ratio": self.profit_ratio,
            "avg_cost": self.avg_cost,
            "peak_price": self.peak_price,
        }


def compute_chip_distribution(
    df: pd.DataFrame | None,
    curr_date: str,
    days: int = 90,
    code: str = "",
) -> ChipDistributionResult:
    """Pure mathematical calculation of chip distribution from OHLCV data."""
    if df is None or df.empty:
        return ChipDistributionResult(error=f"无法获取 {code} 的历史数据")

    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.sort_values("Date")

    curr_dt = datetime.strptime(curr_date, "%Y-%m-%d")
    cutoff = curr_dt - timedelta(days=days)
    df = df[df["Date"] <= pd.Timestamp(curr_dt)]
    df = df[df["Date"] >= pd.Timestamp(cutoff)]

    if df.empty:
        return ChipDistributionResult(error=f"{code} 在最近 {days} 天无交易数据")

    price_min = df["Low"].min()
    price_max = df["High"].max()
    if price_max <= price_min:
        return ChipDistributionResult(error=f"{code} 价格区间异常")

    num_bins = 20
    bin_edges = pd.RangeIndex(num_bins + 1).to_series().apply(
        lambda i: price_min + (price_max - price_min) * i / num_bins
    )
    chip_counts = [0.0] * num_bins

    for _, row in df.iterrows():
        day_high = row["High"]
        day_low = row["Low"]
        day_vol = row["Volume"]
        day_date = row["Date"]
        days_ago = (curr_dt - day_date).days
        decay = max(0.1, 1.0 - days_ago / (days * 1.5))

        for i in range(num_bins):
            bin_low, bin_high = bin_edges[i], bin_edges[i + 1]
            overlap_low = max(day_low, bin_low)
            overlap_high = min(day_high, bin_high)
            if overlap_high > overlap_low and day_high > day_low:
                fraction = (overlap_high - overlap_low) / (day_high - day_low)
                chip_counts[i] += fraction * day_vol * decay

    total = sum(chip_counts)
    if total <= 0:
        return ChipDistributionResult(error=f"{code} 筹码计算结果为空")

    chip_pct = [c / total * 100 for c in chip_counts]

    max_idx = chip_counts.index(max(chip_counts))
    peak_price = (bin_edges[max_idx] + bin_edges[max_idx + 1]) / 2

    avg_cost = sum(
        (bin_edges[i] + bin_edges[i + 1]) / 2 * chip_pct[i]
        for i in range(num_bins)
    ) / 100

    last_close = float(df["Close"].iloc[-1])
    profit_chips = sum(
        chip_pct[i]
        for i in range(num_bins)
        if (bin_edges[i] + bin_edges[i + 1]) / 2 < last_close
    )

    levels = [
        PriceLevelChipItem(
            price=round(float((bin_edges[i] + bin_edges[i + 1]) / 2), 2),
            ratio=round(float(chip_pct[i]), 1),
            is_peak=(i == max_idx),
        )
        for i in range(num_bins)
    ]

    return ChipDistributionResult(
        price_levels=levels,
        current_price=round(last_close, 2),
        profit_ratio=round(float(profit_chips), 1),
        avg_cost=round(float(avg_cost), 2),
        peak_price=round(float(peak_price), 2),
    )


def format_chip_distribution_markdown(
    res: ChipDistributionResult,
    code: str,
    days: int,
) -> str:
    """Format structured chip calculation result as markdown for LLM Agent prompt consumption."""
    if res.error:
        return res.error

    lines = [
        f"## 筹码分布分析: {code} (最近 {days} 天)",
        f"当前价: {res.current_price:.2f}",
        f"筹码峰值价: {res.peak_price:.2f}",
        f"平均成本: {res.avg_cost:.2f}",
        f"获利盘比例: {res.profit_ratio:.1f}%",
        "",
        "价格区间 | 筹码占比 | 柱状图",
        "-" * 50,
    ]

    max_bar = 30
    max_pct = max((lvl.ratio for lvl in res.price_levels), default=0.0)
    for lvl in res.price_levels:
        bar_len = int(lvl.ratio / max_pct * max_bar) if max_pct > 0 else 0
        bar = "█" * bar_len
        marker = " ◄ 峰值" if lvl.is_peak else ""
        lines.append(f"  {lvl.price:8.2f} | {lvl.ratio:5.1f}% | {bar}{marker}")

    profit_chips = res.profit_ratio or 0.0
    last_close = res.current_price or 0.0
    lines.extend([
        "",
        "### 筹码分析要点:",
        f"- 套牢盘 ({last_close:.2f} 以上): {100 - profit_chips:.1f}%",
        f"- 获利盘 ({last_close:.2f} 以下): {profit_chips:.1f}%",
        f"- 筹码集中度: 峰值在 {res.peak_price:.2f}",
    ])

    return "\n".join(lines)


def get_chip_distribution_structured(
    symbol: str,
    curr_date: str,
    days: int = 90,
) -> tuple[dict[str, Any], str]:
    """Dual-track entry point: returns (structured_dict, markdown_str)."""
    from .ohlcv import load_ohlcv_astock

    code = normalize_ticker(symbol)
    try:
        data = load_ohlcv_astock(code, curr_date)
        res = compute_chip_distribution(data, curr_date, days=days, code=code)
        md = format_chip_distribution_markdown(res, code, days)
        return res.to_dict(), md
    except Exception as e:
        err_msg = f"Error computing chip distribution for {code}: {str(e)}"
        return {"price_levels": [], "error": err_msg}, err_msg


def get_chip_distribution(
    symbol: Annotated[str, "A-stock code"],
    curr_date: Annotated[str, "Current date YYYY-mm-dd"],
    days: Annotated[int, "Number of days to analyze for chip accumulation"] = 90,
) -> str:
    """Estimate chip (筹码) distribution from historical OHLCV data (Agent markdown facade)."""
    _, md = get_chip_distribution_structured(symbol, curr_date, days)
    return md
