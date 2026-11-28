"""Market data and chart data endpoints."""

from fastapi import APIRouter, HTTPException

from tradingagents.cache.manager import register_feature_ttl

from ..chart_data import build_chart_data
from ..chart_data.fetchers import is_minute_interval
from ..market_data import build_market_data
from ..schemas import ChartDataRequest, MarketDataRequest, MarketDataResponse

router = APIRouter()

# Minute chart pulls are slow (a 60m Sina fetch takes ~20s) and the frontend
# re-requests them on every viewport switch — cache briefly so repeats are
# instant while staying fresh enough for intraday charts.
register_feature_ttl("chart_data_minute", 180)


@router.post("/api/market-data")
async def get_market_data(request: MarketDataRequest):
    """Fetch chart data, fundamentals, and news without running agents.

    PG cache: hit → return from DB (~5ms), miss → fetch APIs + write PG.
    Cache key: {ticker}:market_data:{date}:1.0:{hash}
    """
    from tradingagents.cache.manager import get_cache

    mgr = get_cache(request.ticker)

    def _source():
        resp = build_market_data(request.ticker, request.date)
        # Convert Pydantic model → dict for PG storage
        return resp.model_dump()

    with mgr.fetch("market_data", request.date, source_fn=_source) as (data, hit):
        if hit:
            # PG returns plain dict; FastAPI serializes it the same way
            return data
        # First call: data is already a dict from _source's model_dump()
        return data


@router.post("/api/chart-data")
async def get_chart_data(request: ChartDataRequest):
    """Fetch chart data with configurable date range for the TradingView chart.

    Returns kline, MACD, RSI, Bollinger, and fund flow data for the specified
    number of calendar days.

    Minute intervals go through the cache layer with a short TTL (see
    ``register_feature_ttl("chart_data_minute")``); daily bars keep the
    historical uncached path (already fast via inner ohlcv caches).
    """
    if request.interval and is_minute_interval(request.interval):
        from tradingagents.cache.manager import get_cache

        mgr = get_cache(request.ticker)

        def _source():
            chart = build_chart_data(
                {}, request.ticker, request.date, days=request.days, interval=request.interval
            )
            return chart.model_dump() if chart is not None else None

        with mgr.fetch(
            "chart_data_minute", request.date, _source,
            days=request.days, interval=request.interval,
        ) as (data, hit):
            if data is None:
                raise HTTPException(
                    status_code=404, detail=f"No chart data available for {request.ticker}"
                )
            return {
                "ticker": request.ticker,
                "date": request.date,
                "days": request.days,
                "interval": request.interval,
                **data,
            }

    chart = build_chart_data(
        {}, request.ticker, request.date, days=request.days, interval=request.interval
    )
    if chart is None:
        raise HTTPException(status_code=404, detail=f"No chart data available for {request.ticker}")
    return {
        "ticker": request.ticker,
        "date": request.date,
        "days": request.days,
        "interval": request.interval,
        "kline": chart.kline,
        "macd": chart.macd,
        "rsi": chart.rsi,
        "bollinger": chart.bollinger,
        "fundFlow": chart.fundFlow,
    }
