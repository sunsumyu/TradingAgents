"""Signal Engine — technical analysis, strategy execution, and alerts.

Deep module: small interface (3 methods), large implementation
(multi-indicator signal fusion, strategy backtesting, price/indicator alerts).

Usage::

    from tradingagents.signal_engine import SignalEngine

    engine = SignalEngine()
    result = engine.compute_signals("600519", "1D", ["MACD", "RSI", "KDJ"])
    print(result.composite_score)  # 0-100
    print(result.recommendation)   # "BUY" | "SELL" | "HOLD"
"""

from .engine import SignalEngine
from .models import (
    Alert,
    AlertCondition,
    CompositeSignal,
    Signal,
    SignalStrength,
    SignalType,
    Strategy,
    StrategyResult,
    TradeAction,
)

__all__ = [
    "Signal",
    "SignalType",
    "SignalStrength",
    "CompositeSignal",
    "Strategy",
    "StrategyResult",
    "TradeAction",
    "Alert",
    "AlertCondition",
    "SignalEngine",
]
