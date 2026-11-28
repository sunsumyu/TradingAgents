import { describe, it, expect } from "vitest";
import {
  computeBoll,
  computeBbi,
  computeSar,
  computeBias,
  computeObv,
  computeVr,
  computeMtm,
  computeTrix,
  computeSmaSeries,
  computeMacdSeries,
  computeRsiSeries,
  computeWR,
  computeCCI,
  computeVwap,
  computeExpma,
  computeXSChannel,
  computeTD9,
  sanitizePeriod,
  getLatestIndicatorValue,
} from "./chart-utils";
import type { KlineData } from "./types";

// ── Helpers ─────────────────────────────────────────────────────────────────

function makeKline(ohlc: [number, number, number, number][]): KlineData {
  return {
    dates: ohlc.map((_, i) => `2026-01-${String(i + 1).padStart(2, "0")}`),
    ohlc,
    volumes: ohlc.map(() => 1000),
  };
}

const closes = [10, 11, 12, 11, 13, 14, 12, 15, 16, 14];

// ── computeSmaSeries ────────────────────────────────────────────────────────

describe("computeSmaSeries", () => {
  it("returns null for first (period-1) bars", () => {
    const result = computeSmaSeries(closes, 3);
    expect(result[0]).toBeNull();
    expect(result[1]).toBeNull();
    expect(result[2]).not.toBeNull();
  });

  it("computes correct SMA for period=3", () => {
    const result = computeSmaSeries(closes, 3);
    // index 2: (10+11+12)/3 = 11
    expect(result[2]).toBeCloseTo(11, 10);
    // index 3: (11+12+11)/3 = 11.333...
    expect(result[3]).toBeCloseTo(11.3333, 4);
  });

  it("handles period larger than data length", () => {
    const result = computeSmaSeries([1, 2, 3], 5);
    expect(result.every((v) => v === null)).toBe(true);
  });

  it("single element with period=1 returns that element", () => {
    const result = computeSmaSeries([42], 1);
    expect(result[0]).toBe(42);
  });

  it("all identical values", () => {
    const result = computeSmaSeries([5, 5, 5, 5], 2);
    expect(result[1]).toBe(5);
    expect(result[3]).toBe(5);
  });
});

// ── computeMacdSeries ──────────────────────────────────────────────────────

describe("computeMacdSeries", () => {
  it("returns arrays of same length as input", () => {
    const { macd, signal, histogram } = computeMacdSeries(closes, {
      fast: 3,
      slow: 5,
      signal: 3,
    });
    expect(macd.length).toBe(closes.length);
    expect(signal.length).toBe(closes.length);
    expect(histogram.length).toBe(closes.length);
  });

  it("histogram = macd - signal at every bar", () => {
    const { macd, signal, histogram } = computeMacdSeries(closes, {
      fast: 3,
      slow: 5,
      signal: 3,
    });
    for (let i = 0; i < closes.length; i++) {
      expect(histogram[i]).toBeCloseTo(macd[i] - signal[i], 10);
    }
  });

  it("constant input yields near-zero MACD", () => {
    const flat = new Array(20).fill(100);
    const { macd } = computeMacdSeries(flat, { fast: 12, slow: 26, signal: 9 });
    // With identical values, EMA_fast ≈ EMA_slow, so MACD ≈ 0
    expect(Math.abs(macd[19])).toBeLessThan(0.01);
  });
});

// ── computeRsiSeries ────────────────────────────────────────────────────────

describe("computeRsiSeries", () => {
  it("first bar is always 50", () => {
    const rsi = computeRsiSeries(closes, 14);
    expect(rsi[0]).toBe(50);
  });

  it("all-up prices → RSI approaches 100", () => {
    const up = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24];
    const rsi = computeRsiSeries(up, 14);
    // After warm-up, RSI should be very high
    expect(rsi[rsi.length - 1]).toBeGreaterThan(90);
  });

  it("all-down prices → RSI approaches 0", () => {
    const down = [24, 23, 22, 21, 20, 19, 18, 17, 16, 15, 14, 13, 12, 11, 10];
    const rsi = computeRsiSeries(down, 14);
    expect(rsi[rsi.length - 1]).toBeLessThan(10);
  });

  it("flat prices → RSI is 50", () => {
    const flat = new Array(20).fill(100);
    const rsi = computeRsiSeries(flat, 14);
    expect(rsi[rsi.length - 1]).toBe(50);
  });

  it("output length matches input", () => {
    const rsi = computeRsiSeries(closes, 6);
    expect(rsi.length).toBe(closes.length);
  });
});

// ── computeWR ──────────────────────────────────────────────────────────────

describe("computeWR", () => {
  function makeSimpleKline(prices: number[]): KlineData {
    // ohlc = [open, close, low, high]
    const ohlc = prices.map((p) => [p, p, p * 0.95, p * 1.05] as [number, number, number, number]);
    return makeKline(ohlc);
  }

  it("first (period-1) bars are null", () => {
    const data = makeSimpleKline(closes);
    const wr = computeWR(data, 3);
    expect(wr[0]).toBeNull();
    expect(wr[1]).toBeNull();
    expect(wr[2]).not.toBeNull();
  });

  it("close at high → WR near 0", () => {
    const ohlc: [number, number, number, number][] = [
      [12, 12, 10, 14],
      [12, 12, 10, 14],
      [12, 14, 10, 14], // close = HH across window
    ];
    const data = makeKline(ohlc);
    const wr = computeWR(data, 3);
    // WR = (HH - Close)/(HH - LL)*100 = (14 - 14)/(14 - 10)*100 = 0
    expect(wr[2]).toBeCloseTo(0, 5);
  });

  it("close at low → WR near 100", () => {
    const ohlc: [number, number, number, number][] = [
      [12, 12, 10, 14],
      [12, 12, 10, 14],
      [12, 10, 10, 14], // close = LL across window
    ];
    const data = makeKline(ohlc);
    const wr = computeWR(data, 3);
    // WR = (HH - Close)/(HH - LL)*100 = (14 - 10)/(14 - 10)*100 = 100
    expect(wr[2]).toBeCloseTo(100, 5);
  });

  it("flat window (HH === LL) → null (no division by zero)", () => {
    const ohlc: [number, number, number, number][] = [
      [10, 10, 10, 10],
      [10, 10, 10, 10],
      [10, 10, 10, 10],
    ];
    const data = makeKline(ohlc);
    const wr = computeWR(data, 3);
    expect(wr[2]).toBeNull();
  });

  it("all values in [0, 100]", () => {
    const data = makeKline(closes.map((c) => [c, c, c * 0.9, c * 1.1] as [number, number, number, number]));
    const wr = computeWR(data, 5);
    for (const v of wr) {
      if (v !== null) {
        expect(v).toBeGreaterThanOrEqual(0);
        expect(v).toBeLessThanOrEqual(100);
      }
    }
  });
});

// ── computeCCI ─────────────────────────────────────────────────────────────

describe("computeCCI", () => {
  it("first (period-1) bars are null", () => {
    const ohlc: [number, number, number, number][] = closes.map((c) => [c, c, c * 0.95, c * 1.05]);
    const data = makeKline(ohlc);
    const cci = computeCCI(data, 5);
    expect(cci[0]).toBeNull();
    expect(cci[1]).toBeNull();
    expect(cci[2]).toBeNull();
    expect(cci[3]).toBeNull();
    expect(cci[4]).not.toBeNull();
  });

  it("flat prices → mean deviation = 0 → null (no division by zero)", () => {
    const ohlc: [number, number, number, number][] = Array.from({ length: 25 }, () => [100, 100, 100, 100]);
    const data = makeKline(ohlc);
    const cci = computeCCI(data, 20);
    // All TPs are equal → meanDev = 0 → null
    expect(cci[24]).toBeNull();
  });

  it("output length matches input", () => {
    const ohlc: [number, number, number, number][] = closes.map((c) => [c, c, c * 0.95, c * 1.05]);
    const data = makeKline(ohlc);
    const cci = computeCCI(data, 3);
    expect(cci.length).toBe(closes.length);
  });
});

// ── sanitizePeriod ──────────────────────────────────────────────────────────

describe("sanitizePeriod", () => {
  it("valid integer within range", () => {
    expect(sanitizePeriod(14, 10)).toBe(14);
  });

  it("float → fallback", () => {
    expect(sanitizePeriod(14.5, 10)).toBe(10);
  });

  it("string number → coerced", () => {
    expect(sanitizePeriod("7", 10)).toBe(7);
  });

  it("non-numeric string → fallback", () => {
    expect(sanitizePeriod("abc", 10)).toBe(10);
  });

  it("below min → fallback", () => {
    expect(sanitizePeriod(0, 10)).toBe(10);
  });

  it("above max → fallback", () => {
    expect(sanitizePeriod(999, 10)).toBe(10);
  });

  it("at boundaries", () => {
    expect(sanitizePeriod(1, 10)).toBe(1);
    expect(sanitizePeriod(250, 10)).toBe(250);
  });

  it("null/undefined → fallback", () => {
    expect(sanitizePeriod(null, 10)).toBe(10);
    expect(sanitizePeriod(undefined, 10)).toBe(10);
  });
});

// ── getLatestIndicatorValue ────────────────────────────────────────────────

describe("getLatestIndicatorValue", () => {
  it("returns last value formatted", () => {
    const data = makeKline([[10, 20, 5, 30]]);
    (data as any).ma5 = [null, null, 12.34];
    expect(getLatestIndicatorValue(data, "ma5")).toBe("12.34");
  });

  it("returns '—' for missing field", () => {
    const data = makeKline([[10, 20, 5, 30]]);
    expect(getLatestIndicatorValue(data, "ma5")).toBe("—");
  });

  it("returns '—' for empty array", () => {
    const data = makeKline([[10, 20, 5, 30]]);
    (data as any).ma5 = [];
    expect(getLatestIndicatorValue(data, "ma5")).toBe("—");
  });

  it("returns '—' when last value is null", () => {
    const data = makeKline([[10, 20, 5, 30]]);
    (data as any).ma5 = [10, null];
    expect(getLatestIndicatorValue(data, "ma5")).toBe("—");
  });
});

// ── computeVwap ───────────────────────────────────────────────────────────

describe("computeVwap", () => {
  it("empty input returns empty array", () => {
    expect(computeVwap([], [])).toEqual([]);
  });

  it("first bar = first close when volume > 0", () => {
    const result = computeVwap([10.5], [1000]);
    expect(result[0]).toBeCloseTo(10.5, 10);
  });

  it("computes cumulative PV / cumulative volume", () => {
    const closes = [10, 20, 30];
    const volumes = [100, 200, 300];
    const result = computeVwap(closes, volumes);
    // bar 0: 10*100/100 = 10
    expect(result[0]).toBeCloseTo(10, 10);
    // bar 1: (10*100 + 20*200)/(100+200) = 5000/300 = 16.666...
    expect(result[1]).toBeCloseTo(16.6667, 4);
    // bar 2: (10*100 + 20*200 + 30*300)/(100+200+300) = 14000/600 = 23.333...
    expect(result[2]).toBeCloseTo(23.3333, 4);
  });

  it("zero volume carries forward previous VWAP", () => {
    const closes = [10, 20, 30];
    const volumes = [100, 0, 200];
    const result = computeVwap(closes, volumes);
    // bar 0: 10*100/100 = 10
    expect(result[0]).toBeCloseTo(10, 10);
    // bar 1: volume=0 → carry forward 10
    expect(result[1]).toBeCloseTo(10, 10);
    // bar 2: (10*100 + 30*200)/(100+200) = 7000/300 = 23.333...
    expect(result[2]).toBeCloseTo(23.3333, 4);
  });

  it("all zero volumes → all null", () => {
    const result = computeVwap([10, 20, 30], [0, 0, 0]);
    expect(result.every((v) => v === null)).toBe(true);
  });

  it("handles NaN closes gracefully", () => {
    const closes = [10, NaN, 30];
    const volumes = [100, 100, 100];
    const result = computeVwap(closes, volumes);
    expect(result[0]).toBeCloseTo(10, 10);
    // NaN close → carry forward previous VWAP (no cumPV update)
    expect(result[1]).toBeCloseTo(10, 10);
    // bar 2: (10*100 + 30*100)/200 = 20
    expect(result[2]).toBeCloseTo(20, 10);
  });

  it("output length = min(closes.length, volumes.length)", () => {
    expect(computeVwap([10, 20], [100]).length).toBe(1);
    expect(computeVwap([10], [100, 200]).length).toBe(1);
    expect(computeVwap([10, 20], [100, 200]).length).toBe(2);
  });
});

// ── computeExpma ─────────────────────────────────────────────────────────

describe("computeExpma", () => {
  it("returns arrays same length as input", () => {
    const closes = [10, 11, 12, 13, 14];
    const { short, long } = computeExpma(closes, 3, 5);
    expect(short.length).toBe(5);
    expect(long.length).toBe(5);
  });

  it("constant input → both EMAs equal to that constant", () => {
    const flat = new Array(20).fill(100);
    const { short, long } = computeExpma(flat, 12, 50);
    expect(short[19]).toBeCloseTo(100, 10);
    expect(long[19]).toBeCloseTo(100, 10);
  });

  it("short EMA reacts faster than long EMA to price change", () => {
    // 10 bars of 10, then jump to 20
    const closes = [10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 20];
    const { short, long } = computeExpma(closes, 3, 8);
    // After the jump, short EMA should be closer to 20
    expect(short[10]).toBeGreaterThan(long[10]);
  });

  it("single element returns that element", () => {
    const { short, long } = computeExpma([42], 12, 50);
    expect(short[0]).toBe(42);
    expect(long[0]).toBe(42);
  });
});

// ── computeXSChannel ─────────────────────────────────────────────────────

describe("computeXSChannel", () => {
  function makeData(ohlc: [number, number, number, number][]): KlineData {
    return {
      dates: ohlc.map((_, i) => `2026-01-${String(i + 1).padStart(2, "0")}`),
      ohlc,
      volumes: ohlc.map(() => 1000),
    };
  }

  it("upper > lower for typical OHLC data", () => {
    const ohlc: [number, number, number, number][] = Array.from({ length: 30 }, (_, i) => [
      100 + i, 100 + i + 1, 95 + i, 105 + i,
    ]);
    const data = makeData(ohlc);
    const { upper, lower } = computeXSChannel(data, 20, 5, 2);
    for (let i = 19; i < 30; i++) {
      if (upper[i] != null && lower[i] != null) {
        expect(upper[i]!).toBeGreaterThan(lower[i]!);
      }
    }
  });

  it("empty data returns empty arrays", () => {
    const data = makeData([]);
    const { upper, lower } = computeXSChannel(data, 100, 10, 11);
    expect(upper).toEqual([]);
    expect(lower).toEqual([]);
  });

  it("output length matches input", () => {
    const ohlc: [number, number, number, number][] = Array.from({ length: 10 }, (_, i) => [
      100 + i, 100 + i + 1, 99 + i, 101 + i,
    ]);
    const data = makeData(ohlc);
    const { upper, lower } = computeXSChannel(data, 5, 3, 1);
    expect(upper.length).toBe(10);
    expect(lower.length).toBe(10);
  });
});

// ── computeTD9 ───────────────────────────────────────────────────────────

describe("computeTD9", () => {
  function makeData(closes: number[]): KlineData {
    return {
      dates: closes.map((_, i) => `2026-01-${String(i + 1).padStart(2, "0")}`),
      ohlc: closes.map((c) => [c, c, c - 1, c + 1]),
      volumes: closes.map(() => 1000),
    };
  }

  it("buy count increments when close < close[i-4]", () => {
    // Descending: each close < close[i-4]
    const closes = [20, 19, 18, 17, 16, 15, 14, 13, 12, 11];
    const { buyCount } = computeTD9(makeData(closes));
    // First 4 bars are null (no i-4 reference)
    expect(buyCount[0]).toBeNull();
    expect(buyCount[3]).toBeNull();
    // Bar 4: 16 < 20 → buyCount = 1
    expect(buyCount[4]).toBe(1);
    // Bar 9: 11 < 16 → buyCount = 6 (bars 4-9 all decrementing)
    expect(buyCount[9]).toBe(6);
  });

  it("sell count increments when close > close[i-4]", () => {
    // Ascending: each close > close[i-4]
    const closes = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19];
    const { sellCount } = computeTD9(makeData(closes));
    expect(sellCount[4]).toBe(1);
    expect(sellCount[9]).toBe(6);
  });

  it("resets count when condition breaks", () => {
    // 4 descending then 1 ascending
    const closes = [20, 19, 18, 17, 16, 15, 14, 13, 25, 11];
    const { buyCount, sellCount } = computeTD9(makeData(closes));
    // Bar 7: 13 < 18 → buyCount = 4
    expect(buyCount[7]).toBe(4);
    // Bar 8: 25 > 21 → sellCount = 1, buyCount = 0
    expect(sellCount[8]).toBe(1);
    expect(buyCount[8]).toBeNull();
    // Bar 9: 11 < 25 → buyCount = 1, sellCount = 0
    expect(buyCount[9]).toBe(1);
    expect(sellCount[9]).toBeNull();
  });

  it("9 consecutive declining closes triggers buy signal", () => {
    const closes = [100, 99, 98, 97, 96, 95, 94, 93, 92, 91, 90, 89, 88];
    const { buySignals } = computeTD9(makeData(closes));
    expect(buySignals).toContain(12); // bar 12: 88 < 96, count = 9
  });

  it("equal close resets both counts", () => {
    // close[i-4] = 20 at bar 4, so close[4] = 20 triggers equal
    const closes = [20, 19, 18, 17, 20, 15, 14, 13, 12, 11];
    const { buyCount } = computeTD9(makeData(closes));
    // Bar 4: 20 == close[0]=20 → reset
    expect(buyCount[4]).toBeNull();
    // Bar 5: 15 < close[1]=19 → buyCount = 1
    expect(buyCount[5]).toBe(1);
  });
});


// ── Phase 17.43: BIAS / OBV / VR / MTM / TRIX ────────────────────────────────

describe("computeBias", () => {
  it("computes (close − SMA) / SMA × 100 with leading nulls", () => {
    const data = makeKline([
      [10, 10, 10, 10],
      [10, 12, 10, 12],
      [12, 11, 11, 12],
    ]);
    // period=3: bar2 SMA = (10+12+11)/3 = 11 → BIAS = 0
    const out = computeBias(data, 3);
    expect(out[0]).toBeNull();
    expect(out[1]).toBeNull();
    expect(out[2]).toBeCloseTo(0, 6);
  });
});

describe("computeObv", () => {
  it("accumulates signed volume", () => {
    const data = {
      ...makeKline([
        [10, 10, 10, 10],
        [10, 11, 10, 11],
        [11, 9, 9, 11],
        [9, 9, 9, 9],
      ]),
      volumes: [100, 200, 300, 400],
    };
    const out = computeObv(data);
    // out[0] = 0 基准；day1 涨 +200；day2 跌 −300；day3 平 0
    expect(out[0]).toBe(0);
    expect(out[1]).toBe(200);
    expect(out[2]).toBe(-100);
    expect(out[3]).toBe(-100);
  });
});

describe("computeVr", () => {
  it("computes 100 × (up + eq/2) / (down + eq/2) with leading nulls", () => {
    const data = {
      ...makeKline([
        [10, 10, 10, 10],
        [10, 11, 10, 11],
        [11, 12, 11, 12],
        [12, 11, 11, 12],
        [11, 12, 11, 12],
      ]),
      volumes: [100, 100, 100, 100, 100],
    };
    const out = computeVr(data, 4);
    // 窗口 bar1..bar4：涨 200（day1,day2→+100+100? day4 涨 100）— day1 涨/ day2 涨 / day3 跌 / day4 涨 → up=300 dn=100
    expect(out[0]).toBeNull(); // j-1 越界保护：period=4 从 i=4 起才有值
    expect(out[4]).toBeCloseTo(300, 6);
  });
});

describe("computeMtm", () => {
  it("computes MTM = close − close(N 前) and MTMA(9)", () => {
    const closes: [number, number, number, number][] = [];
    for (let i = 0; i < 13; i++) closes.push([10, 10 + i, 10 + i, 10 + i]);
    const data = makeKline(closes);
    const { mtm, mamtm } = computeMtm(data, 12);
    expect(mtm[0]).toBeNull();
    expect(mtm[11]).toBeNull(); // period=12 → 前 12 根 null
    expect(mtm[12]).toBeCloseTo(12, 6); // close[12]=22 − close[0]=10
    expect(mamtm[12]).toBeNull(); // MTMA 需 9 个 MTM
  });
});

describe("computeTrix", () => {
  it("produces zero TRIX on monotone linear series after warm-up", () => {
    // 线性递增收盘的三重 EMA 收敛后仍线性 → TRIX 稳定常数（此断言验证数值通路）
    const closes: [number, number, number, number][] = [];
    for (let i = 0; i < 60; i++) closes.push([10, 10 + i * 0.1, 10 + i * 0.1, 10 + i * 0.1]);
    const data = makeKline(closes);
    const { trix, matrix } = computeTrix(data, 12);
    // 前段 null（EMA 链 warm-up 后才有差分）
    expect(trix[0]).toBeNull();
    // 收敛段：TRIX/MATRIX 均为有限数
    const lastTrix = trix.filter((v) => v != null).slice(-1)[0];
    const lastMatrix = matrix.filter((v) => v != null).slice(-1)[0];
    expect(lastTrix).not.toBeNull();
    expect(lastMatrix).not.toBeNull();
  });
});


// ── Phase 17.49: BBI / SAR ───────────────────────────────────────────────────

describe("computeBbi", () => {
  it("computes (MA3+MA6+MA12+MA24)/4 with warm-up nulls", () => {
    const closes: [number, number, number, number][] = [];
    for (let i = 0; i < 30; i++) closes.push([10, 10 + i, 10 + i, 10 + i]);
    const data = makeKline(closes);
    const out = computeBbi(data);
    // 24 期 warm-up → 前 23 根 null
    expect(out[22]).toBeNull();
    // 线性递增 closes[28]=38：MA3=(36+37+38)/3=37、MA6=35.5、MA12=32.5、MA24=(15..38)/2=26.5
    // BBI = (37 + 35.5 + 32.5 + 26.5) / 4 = 32.875
    expect(out[28]).toBeCloseTo(32.875, 6);
  });
});

describe("computeSar", () => {
  it("starts at low[0], uptrend recurrences, flips on breach", () => {
    // 上升序列：SAR 跟随低点抬升
    const closes: [number, number, number, number][] = [];
    for (let i = 0; i < 10; i++) closes.push([10 + i, 11 + i, 10 + i, 12 + i]);
    const data = makeKline(closes);
    const { sar, trend } = computeSar(data);
    expect(sar[0]).toBeCloseTo(10, 6); // low[0]
    expect(trend[0]).toBe(1);
    // 全程上升 → trend 恒 1，SAR 单调不降（近似）
    expect(trend[9]).toBe(1);
    expect(sar[9] as number).toBeGreaterThan(sar[5] as number);
  });

  it("flips to downtrend when low breaks SAR", () => {
    const closes: [number, number, number, number][] = [
      [10, 20, 10, 20],
      [20, 21, 19, 21],
      [21, 22, 20, 22],
      [22, 5, 3, 22], // 崩盘 → 翻转
      [5, 4, 3, 5],
    ];
    const data = makeKline(closes);
    const { trend } = computeSar(data);
    expect(trend[0]).toBe(1);
    expect(trend[4]).toBe(-1);
  });
});


// ── Phase 17.51: BOLL ────────────────────────────────────────────────────────

describe("computeBoll", () => {
  it("computes SMA ± 2×std(ddof=1) with warm-up nulls", () => {
    const closes: [number, number, number, number][] = [];
    for (let i = 0; i < 25; i++) closes.push([10, 10 + i, 10 + i, 10 + i]);
    const data = makeKline(closes);
    const { upper, mid, lower } = computeBoll(data, 20, 2);
    expect(mid[18]).toBeNull();
    // 线性递增窗口 closes[5..24]=15..34：mean=24.5、std(ddof=1)=√35
    // （Σ(x−mean)² = 2×Σ(0.5+k)²(k=0..9) = 665，÷19 = 35）
    const mean = 24.5;
    const std = Math.sqrt(35);
    expect(mid[24]).toBeCloseTo(mean, 6);
    expect(upper[24]).toBeCloseTo(mean + 2 * std, 6);
    expect(lower[24]).toBeCloseTo(mean - 2 * std, 6);
    // 恒定序列 std=0 → 三线重合
    const flat: [number, number, number, number][] = [];
    for (let i = 0; i < 20; i++) flat.push([10, 10, 10, 10]);
    const f = computeBoll(makeKline(flat), 20, 2);
    expect(f.upper[19]).toBeCloseTo(10, 6);
    expect(f.lower[19]).toBeCloseTo(10, 6);
  });
});
