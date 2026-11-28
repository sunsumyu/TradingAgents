/**
 * Shared indicator configuration and helpers for K-line charts.
 *
 * Single source of truth for overlay indicator definitions (MA/EMA),
 * used by both the report-page KlineChart and the TradingView-style
 * main chart (IndicatorBar / TradingViewChart).
 */

import type { KlineData } from "./types";

// ── Overlay indicator config ────────────────────────────────────────────────

export type IndicatorKey =
  | "MA5"
  | "MA10"
  | "MA20"
  | "MA50"
  | "EMA12"
  | "EMA26"
  | "BBI"
  | "SAR"
  | "BOLL";

export interface IndicatorConfig {
  key: IndicatorKey;
  /** 后端 KlineData 字段名；客户端自算 overlay（BBI/SAR）为空串（series 由
   *  TradingViewChart overlayMap 动态 compute 注入）。 */
  field: keyof KlineData | "";
  color: string;
}

export const OVERLAY_INDICATORS: IndicatorConfig[] = [
  { key: "MA5", field: "ma5", color: "#F7B731" },
  { key: "MA10", field: "ma10", color: "#2962FF" },
  { key: "MA20", field: "ma20", color: "#9B59B6" },
  { key: "MA50", field: "ma50", color: "#26A69A" },
  { key: "EMA12", field: "ema12", color: "#E040FB" },
  { key: "EMA26", field: "ema26", color: "#00BCD4" },
  // Phase 17.49: 客户端自算 overlay（BBI 多空指标 / SAR 抛物线），series 由
  // TradingViewChart overlayMap 动态 compute 注入（field 为空串占位）。
  { key: "BBI", field: "", color: "#FF7043" },
  { key: "SAR", field: "", color: "#EEEEEE" },
  { key: "BOLL", field: "", color: "#4DD0E1" },
];

// ── Helpers ─────────────────────────────────────────────────────────────────

/** Latest value of an indicator series, formatted to 2 decimals ("—" when absent). */
export function getLatestIndicatorValue(data: KlineData, field: keyof KlineData): string {
  const arr = data[field] as (number | null)[] | undefined;
  if (!arr || arr.length === 0) return "—";
  const v = arr[arr.length - 1];
  return v != null ? v.toFixed(2) : "—";
}

/**
 * Build ECharts line series for the given active indicators.
 * Indicators without data are silently skipped.
 */
export function buildOverlaySeries(data: KlineData, visible: Set<string>) {
  return OVERLAY_INDICATORS
    .filter(({ key }) => visible.has(key))
    // 客户端自算 overlay（BBI/SAR，field 为空串）由 TradingViewChart overlayMap
    // 动态 compute 注入，不在此构建。
    .filter(({ field }) => field !== "")
    .filter(({ field }) => {
      const arr = data[field as keyof KlineData] as (number | null)[] | undefined;
      return arr && arr.length > 0;
    })
    .map(({ key, field, color }) => ({
      name: key,
      type: "line" as const,
      data: data[field as keyof KlineData] as (number | null)[],
      smooth: true,
      lineStyle: { width: 1.2, color },
      symbol: "none",
      z: 5,
    }));
}

// ── Adjustable indicator parameters (persisted) ─────────────────────────────

export interface MaParams {
  ma5: number;
  ma10: number;
  ma20: number;
  ma50: number;
}

export interface MacdParams {
  fast: number;
  slow: number;
  signal: number;
}

export interface IndicatorParams {
  ma: MaParams;
  macd: MacdParams;
  rsiPeriod: number;
  expma: { short: number; long: number };
  xsChannel: { longPeriod: number; shortPeriod: number; k: number };
  /** Phase 17.44: 新副图指标周期（BIAS/OBV 无周期参数——OBV 恒累计）。 */
  bias: { period: number };
  vr: { period: number };
  mtm: { period: number };
  trix: { period: number };
  /** Phase 17.52: BOLL 布林通道（SMA 周期 + 标准差倍数）。 */
  boll: { period: number; std_dev: number };
  /** Phase 17.53: SAR 加速因子（×100 整数存储：2 = 0.02），调用时 /100。 */
  sar: { af_start: number; af_step: number; af_max: number };
}

export const DEFAULT_INDICATOR_PARAMS: IndicatorParams = {
  ma: { ma5: 5, ma10: 10, ma20: 20, ma50: 50 },
  macd: { fast: 12, slow: 26, signal: 9 },
  rsiPeriod: 14,
  expma: { short: 12, long: 50 },
  xsChannel: { longPeriod: 100, shortPeriod: 10, k: 11 },
  bias: { period: 20 },
  vr: { period: 26 },
  mtm: { period: 12 },
  trix: { period: 12 },
  boll: { period: 20, std_dev: 2 },
  sar: { af_start: 2, af_step: 2, af_max: 20 },
};

export const INDICATOR_PARAM_MIN = 1;
export const INDICATOR_PARAM_MAX = 250;

const INDICATOR_PARAMS_KEY = "tradingagents_indicator_params";

function defaultParams(): IndicatorParams {
  return {
    ma: { ...DEFAULT_INDICATOR_PARAMS.ma },
    macd: { ...DEFAULT_INDICATOR_PARAMS.macd },
    rsiPeriod: DEFAULT_INDICATOR_PARAMS.rsiPeriod,
    expma: { ...DEFAULT_INDICATOR_PARAMS.expma },
    xsChannel: { ...DEFAULT_INDICATOR_PARAMS.xsChannel },
    bias: { ...DEFAULT_INDICATOR_PARAMS.bias },
    vr: { ...DEFAULT_INDICATOR_PARAMS.vr },
    mtm: { ...DEFAULT_INDICATOR_PARAMS.mtm },
    trix: { ...DEFAULT_INDICATOR_PARAMS.trix },
    boll: { ...DEFAULT_INDICATOR_PARAMS.boll },
    sar: { ...DEFAULT_INDICATOR_PARAMS.sar },
  };
}

/** Coerce to an integer within [min, max], falling back when invalid. */
export function sanitizePeriod(value: unknown, fallback: number): number {
  const n = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(n) || !Number.isInteger(n)) return fallback;
  if (n < INDICATOR_PARAM_MIN || n > INDICATOR_PARAM_MAX) return fallback;
  return n;
}

export function loadIndicatorParams(): IndicatorParams {
  const params = defaultParams();
  try {
    const raw = localStorage.getItem(INDICATOR_PARAMS_KEY);
    if (!raw) return params;
    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed === "object") {
      if (parsed.ma && typeof parsed.ma === "object") {
        (["ma5", "ma10", "ma20", "ma50"] as const).forEach((k) => {
          params.ma[k] = sanitizePeriod(parsed.ma[k], params.ma[k]);
        });
      }
      if (parsed.macd && typeof parsed.macd === "object") {
        (["fast", "slow", "signal"] as const).forEach((k) => {
          params.macd[k] = sanitizePeriod(parsed.macd[k], params.macd[k]);
        });
        if (params.macd.slow <= params.macd.fast) params.macd = { ...DEFAULT_INDICATOR_PARAMS.macd };
      }
      params.rsiPeriod = sanitizePeriod(parsed.rsiPeriod, params.rsiPeriod);
      if (parsed.expma && typeof parsed.expma === "object") {
        params.expma.short = sanitizePeriod(parsed.expma.short, params.expma.short);
        params.expma.long = sanitizePeriod(parsed.expma.long, params.expma.long);
      }
      if (parsed.xsChannel && typeof parsed.xsChannel === "object") {
        params.xsChannel.longPeriod = sanitizePeriod(parsed.xsChannel.longPeriod, params.xsChannel.longPeriod);
        params.xsChannel.shortPeriod = sanitizePeriod(parsed.xsChannel.shortPeriod, params.xsChannel.shortPeriod);
        params.xsChannel.k = sanitizePeriod(parsed.xsChannel.k, params.xsChannel.k);
      }
    }
  } catch {
    // corrupted JSON falls back to defaults
  }
  return params;
}

export function saveIndicatorParams(params: IndicatorParams): void {
  try {
    localStorage.setItem(INDICATOR_PARAMS_KEY, JSON.stringify(params));
  } catch {
    // persistence is best-effort
  }
}

// ── Frontend indicator recompute (parity with backend) ──────────────────────

/**
 * pandas ewm(adjust=True) mean, written as the equivalent running
 * numerator/denominator recursion:  y_t = (x_t + (1-α)·num) / (1 + (1-α)·den).
 * With span=window this is exactly stockstats' `ema()`, which is what the
 * backend uses for MACD, so values agree to float precision.
 */
function emaAdjust(values: number[], span: number): number[] {
  const a = 2 / (span + 1);
  const out: number[] = new Array(values.length);
  let num = 0;
  let den = 0;
  for (let i = 0; i < values.length; i++) {
    num = values[i] + (1 - a) * num;
    den = 1 + (1 - a) * den;
    out[i] = num / den;
  }
  return out;
}

/** stockstats' `smma()`: ewm(alpha=1/window, adjust=True). */
function smmaAdjust(values: number[], window: number): number[] {
  const a = 1 / window;
  const out: number[] = new Array(values.length);
  let num = 0;
  let den = 0;
  for (let i = 0; i < values.length; i++) {
    num = values[i] + (1 - a) * num;
    den = 1 + (1 - a) * den;
    out[i] = num / den;
  }
  return out;
}

/**
 * Simple moving average with null warm-up, mirroring the backend's
 * `_compute_ma` (values are left unrounded; display rounds to 2 decimals,
 * so |frontend − backend| stays ≤ 0.005).
 */
export function computeSmaSeries(closes: number[], period: number): (number | null)[] {
  const out: (number | null)[] = new Array(closes.length).fill(null);
  let sum = 0;
  for (let i = 0; i < closes.length; i++) {
    sum += closes[i];
    if (i >= period) sum -= closes[i - period];
    if (i >= period - 1) out[i] = sum / period;
  }
  return out;
}

/**
 * MACD (fast/slow/signal) on close prices, matching stockstats' formula:
 * MACD = EMA_fast − EMA_slow, signal = EMA_signal(MACD), hist = MACD − signal.
 * All series are defined from the first bar (adjust=True EMAs).
 */
export function computeMacdSeries(
  closes: number[],
  params: MacdParams,
): { macd: number[]; signal: number[]; histogram: number[] } {
  const emaFast = emaAdjust(closes, params.fast);
  const emaSlow = emaAdjust(closes, params.slow);
  const macd = closes.map((_, i) => emaFast[i] - emaSlow[i]);
  const signal = emaAdjust(macd, params.signal);
  const histogram = macd.map((v, i) => v - signal[i]);
  return { macd, signal, histogram };
}

/**
 * RSI over `period` bars, matching stockstats' formula: SMMA-smoothed
 * (alpha = 1/period) up/down moves, RSI = 100·up/(up+down); flat windows
 * yield 50. The first bar has no change and maps to 50, like the backend.
 */
export function computeRsiSeries(closes: number[], period: number): number[] {
  const n = closes.length;
  const up: number[] = new Array(n);
  const down: number[] = new Array(n);
  up[0] = 0;
  down[0] = 0;
  for (let i = 1; i < n; i++) {
    const diff = closes[i] - closes[i - 1];
    up[i] = diff > 0 ? diff : 0;
    down[i] = diff < 0 ? -diff : 0;
  }
  const upS = smmaAdjust(up, period);
  const downS = smmaAdjust(down, period);
  const out: number[] = new Array(n);
  for (let i = 0; i < n; i++) {
    const total = upS[i] + downS[i];
    out[i] = total !== 0 ? (100 * upS[i]) / total : 50;
  }
  if (n > 0) out[0] = 50;
  return out;
}

// ── Sub-panel indicators ────────────────────────────────────────────────────

/** Indicators selectable in each sub-panel slot. */
export type SubIndicatorKey =
  | "MACD"
  | "RSI"
  | "Bollinger"
  | "KDJ"
  | "WR"
  | "CCI"
  | "EXPMA"
  | "XSChannel"
  | "TD9"
  | "BIAS"
  | "OBV"
  | "VR"
  | "MTM"
  | "TRIX";

export const SUB_INDICATORS: { key: SubIndicatorKey; label: string }[] = [
  { key: "MACD", label: "MACD" },
  { key: "RSI", label: "RSI" },
  { key: "Bollinger", label: "BOLL" },
  { key: "KDJ", label: "KDJ" },
  { key: "WR", label: "WR" },
  { key: "CCI", label: "CCI" },
  { key: "EXPMA", label: "EXPMA" },
  { key: "XSChannel", label: "薛斯通道" },
  { key: "TD9", label: "神奇九转" },
  { key: "BIAS", label: "BIAS" },
  { key: "OBV", label: "OBV" },
  { key: "VR", label: "VR" },
  { key: "MTM", label: "MTM" },
  { key: "TRIX", label: "TRIX" },
];

/**
 * Williams %R, computed purely on the frontend from OHLC.
 * WR = (HH − Close) / (HH − LL) × 100 over a rolling window; 0–100 range.
 * The first `period − 1` bars are null. ohlc rows are [open, close, low, high].
 */
export function computeWR(data: KlineData, period = 14): (number | null)[] {
  const ohlc = data.ohlc ?? [];
  const out: (number | null)[] = new Array(ohlc.length).fill(null);
  for (let i = period - 1; i < ohlc.length; i++) {
    let hh = -Infinity;
    let ll = Infinity;
    for (let j = i - period + 1; j <= i; j++) {
      if (ohlc[j][3] > hh) hh = ohlc[j][3];
      if (ohlc[j][2] < ll) ll = ohlc[j][2];
    }
    if (hh === ll) continue; // flat window — leave null rather than divide by zero
    const close = ohlc[i][1];
    out[i] = ((hh - close) / (hh - ll)) * 100;
  }
  return out;
}

/**
 * Commodity Channel Index, computed purely on the frontend from OHLC.
 * TP = (H + L + C) / 3; CCI = (TP − SMA(TP)) / (0.015 × mean|TP − SMA(TP)|).
 * The first `period − 1` bars are null. ohlc rows are [open, close, low, high].
 */
export function computeCCI(data: KlineData, period = 20): (number | null)[] {
  const ohlc = data.ohlc ?? [];
  const tp = ohlc.map((row) => (row[3] + row[2] + row[1]) / 3);
  const out: (number | null)[] = new Array(ohlc.length).fill(null);
  for (let i = period - 1; i < ohlc.length; i++) {
    let sum = 0;
    for (let j = i - period + 1; j <= i; j++) sum += tp[j];
    const sma = sum / period;
    let devSum = 0;
    for (let j = i - period + 1; j <= i; j++) devSum += Math.abs(tp[j] - sma);
    const meanDev = devSum / period;
    if (meanDev === 0) continue;
    out[i] = (tp[i] - sma) / (0.015 * meanDev);
  }
  return out;
}

/**
 * EXPMA — two exponential moving averages on close prices.
 * Returns short and long EMA series (all defined from bar 0, adjust=True).
 */
export function computeExpma(
  closes: number[],
  shortPeriod: number,
  longPeriod: number,
): { short: number[]; long: number[] } {
  return {
    short: emaAdjust(closes, shortPeriod),
    long: emaAdjust(closes, longPeriod),
  };
}

/**
 * XS Channel (薛斯通道) — two nested EMA-based channels.
 * Upper = EMA(high, L) + K * (EMA(high, L) - EMA(low, S))
 * Lower = EMA(low, L) - K * (EMA(high, S) - EMA(low, S))
 * L = longPeriod, S = shortPeriod.
 */
export function computeXSChannel(
  data: KlineData,
  longPeriod: number,
  shortPeriod: number,
  k: number,
): { upper: (number | null)[]; lower: (number | null)[] } {
  const ohlc = data.ohlc ?? [];
  const n = ohlc.length;
  if (n === 0) return { upper: [], lower: [] };

  const highs = ohlc.map((r) => r[3]); // high = index 3
  const lows = ohlc.map((r) => r[2]);  // low = index 2

  const emaHighL = emaAdjust(highs, longPeriod);
  const emaLowL = emaAdjust(lows, longPeriod);
  const emaHighS = emaAdjust(highs, shortPeriod);
  const emaLowS = emaAdjust(lows, shortPeriod);

  const upper: (number | null)[] = new Array(n);
  const lower: (number | null)[] = new Array(n);

  for (let i = 0; i < n; i++) {
    upper[i] = emaHighL[i] + k * (emaHighL[i] - emaLowS[i]);
    lower[i] = emaLowL[i] - k * (emaHighS[i] - emaLowL[i]);
  }

  return { upper, lower };
}

/**
 * TD Sequential (神奇九转) — DeMark sequential buy/sell countdown.
 * Buy setup: close[i] < close[i-4] → buyCount++; else reset.
 * Sell setup: close[i] > close[i-4] → sellCount++; else reset.
 * A count reaching 9 is a signal.
 */
export function computeTD9(data: KlineData): {
  buyCount: (number | null)[];
  sellCount: (number | null)[];
  buySignals: number[];
  sellSignals: number[];
} {
  const ohlc = data.ohlc ?? [];
  const n = ohlc.length;
  const buyCount: (number | null)[] = new Array(n).fill(null);
  const sellCount: (number | null)[] = new Array(n).fill(null);
  const buySignals: number[] = [];
  const sellSignals: number[] = [];

  let bCount = 0;
  let sCount = 0;

  for (let i = 4; i < n; i++) {
    const close = ohlc[i][1]; // close = index 1
    const close4 = ohlc[i - 4][1];

    if (close < close4) {
      bCount++;
      sCount = 0;
    } else if (close > close4) {
      sCount++;
      bCount = 0;
    } else {
      bCount = 0;
      sCount = 0;
    }

    buyCount[i] = bCount > 0 ? bCount : null;
    sellCount[i] = sCount > 0 ? sCount : null;

    if (bCount === 9) buySignals.push(i);
    if (sCount === 9) sellSignals.push(i);
  }

  return { buyCount, sellCount, buySignals, sellSignals };
}

// ── Intraday timeline helpers ──────────────────────────────────────────────

/**
 * Volume-Weighted Average Price (VWAP) for intraday timeline.
 * VWAP[i] = Σ(close[0..i] × volume[0..i]) / Σ(volume[0..i]).
 * Returns a series the same length as the input; null when volume is zero.
 */
export function computeVwap(
  closes: number[],
  volumes: number[],
): (number | null)[] {
  const n = Math.min(closes.length, volumes.length);
  if (n === 0) return [];
  const out: (number | null)[] = new Array(n);
  let cumPV = 0;
  let cumVol = 0;
  for (let i = 0; i < n; i++) {
    const v = volumes[i];
    if (!Number.isFinite(v) || v <= 0) {
      // No volume — carry forward previous VWAP or null
      out[i] = cumVol > 0 ? cumPV / cumVol : null;
      continue;
    }
    const c = closes[i];
    if (!Number.isFinite(c)) {
      out[i] = cumVol > 0 ? cumPV / cumVol : null;
      continue;
    }
    cumPV += c * v;
    cumVol += v;
    out[i] = cumPV / cumVol;
  }
  return out;
}


// ── Phase 17.43: BIAS / OBV / VR / MTM / TRIX ────────────────────────────────

/**
 * 乖离率 BIAS，computed purely on the frontend from OHLC.
 * BIAS = (Close − SMA(Close, N)) / SMA(Close, N) × 100.
 * The first `period − 1` bars are null. ohlc rows are [open, close, low, high].
 */
export function computeBias(data: KlineData, period = 20): (number | null)[] {
  const ohlc = data.ohlc ?? [];
  const closes = ohlc.map((r) => r[1]);
  const out: (number | null)[] = new Array(closes.length).fill(null);
  for (let i = period - 1; i < closes.length; i++) {
    let sum = 0;
    for (let j = i - period + 1; j <= i; j++) sum += closes[j];
    const ma = sum / period;
    if (ma === 0) continue;
    out[i] = ((closes[i] - ma) / ma) * 100;
  }
  return out;
}

/**
 * 能量潮 OBV，computed purely on the frontend from OHLC + volumes.
 * OBV = Σ sign(ΔClose) × Volume（累计）；首根 bar 基准 0。
 */
export function computeObv(data: KlineData): number[] {
  const ohlc = data.ohlc ?? [];
  const vols = data.volumes ?? [];
  const out: number[] = new Array(ohlc.length).fill(0);
  let acc = 0;
  for (let i = 1; i < ohlc.length; i++) {
    const prev = ohlc[i - 1][1];
    const cur = ohlc[i][1];
    const sign = cur > prev ? 1 : cur < prev ? -1 : 0;
    acc += sign * (vols[i] ?? 0);
    out[i] = acc;
  }
  return out;
}

/**
 * 成交量比率 VR，computed purely on the frontend from OHLC + volumes.
 * VR = 100 × (UpVol + EqVol/2) / (DownVol + EqVol/2) over a rolling window.
 * The first `period − 1` bars are null; denominator zero → null.
 */
export function computeVr(data: KlineData, period = 26): (number | null)[] {
  const ohlc = data.ohlc ?? [];
  const vols = data.volumes ?? [];
  const out: (number | null)[] = new Array(ohlc.length).fill(null);
  for (let i = period; i < ohlc.length; i++) {
    let up = 0;
    let dn = 0;
    let eq = 0;
    for (let j = i - period + 1; j <= i; j++) {
      const d = ohlc[j][1] - ohlc[j - 1][1];
      const v = vols[j] ?? 0;
      if (d > 0) up += v;
      else if (d < 0) dn += v;
      else eq += v;
    }
    const dnSide = dn + eq / 2;
    if (dnSide === 0) continue;
    out[i] = (100 * (up + eq / 2)) / dnSide;
  }
  return out;
}

/**
 * 动量指标 MTM 及其信号线 MTMA（SMA 9），computed purely on the frontend.
 * MTM = Close − Close(N 前)；MTMA = SMA(MTM, 9)。
 */
export function computeMtm(
  data: KlineData,
  period = 12,
): { mtm: (number | null)[]; mamtm: (number | null)[] } {
  const ohlc = data.ohlc ?? [];
  const mtm: (number | null)[] = new Array(ohlc.length).fill(null);
  for (let i = period; i < ohlc.length; i++) {
    mtm[i] = ohlc[i][1] - ohlc[i - period][1];
  }
  const mamtm: (number | null)[] = new Array(ohlc.length).fill(null);
  for (let i = 8; i < ohlc.length; i++) {
    let sum = 0;
    let ok = true;
    for (let j = i - 8; j <= i; j++) {
      const v = mtm[j];
      if (v == null) {
        ok = false;
        break;
      }
      sum += v;
    }
    if (ok) mamtm[i] = sum / 9;
  }
  return { mtm, mamtm };
}

/**
 * 三重指数平滑 TRIX 及信号线 MATRIX，computed purely on the frontend.
 * TRIX = ΔEMA3(EMA3(EMA3(Close, N))) × 100；MATRIX = SMA(TRIX, 9)。
 */
export function computeTrix(
  data: KlineData,
  period = 12,
): { trix: (number | null)[]; matrix: (number | null)[] } {
  const closes = (data.ohlc ?? []).map((r) => r[1]);
  // 标准 ewm(span=n, adjust=False)（与后端 _ema 同口径）：首值 = 首个非空值，
  // 递推 y = x × k + prev × (1 − k)，k = 2/(n+1)。
  const emaAt = (src: (number | null)[], n: number): (number | null)[] => {
    const out: (number | null)[] = new Array(src.length).fill(null);
    const k = 2 / (n + 1);
    let prev: number | null = null;
    for (let i = 0; i < src.length; i++) {
      const v = src[i];
      if (v == null) continue;
      prev = prev == null ? v : v * k + prev * (1 - k);
      out[i] = prev;
    }
    return out;
  };
  const e1 = emaAt(closes as (number | null)[], period);
  const e2 = emaAt(e1, period);
  const e3 = emaAt(e2, period);
  const trix: (number | null)[] = new Array(closes.length).fill(null);
  for (let i = 1; i < closes.length; i++) {
    const a = e3[i];
    const b = e3[i - 1];
    if (a != null && b != null && b !== 0) trix[i] = ((a - b) / b) * 100;
  }
  const matrix: (number | null)[] = new Array(closes.length).fill(null);
  for (let i = 8; i < closes.length; i++) {
    let sum = 0;
    let ok = true;
    for (let j = i - 8; j <= i; j++) {
      const v = trix[j];
      if (v == null) {
        ok = false;
        break;
      }
      sum += v;
    }
    if (ok) matrix[i] = sum / 9;
  }
  return { trix, matrix };
}

// ── Phase 17.49: 主图 overlay 扩展 BBI / SAR ─────────────────────────────────

/**
 * 多空指标 BBI = (MA3 + MA6 + MA12 + MA24) / 4（与后端 chart_engine 同公式）。
 * Warm-up 内的 bar 为 null。
 */
export function computeBbi(data: KlineData): (number | null)[] {
  const closes = (data.ohlc ?? []).map((r) => r[1]);
  const smaAt = (n: number): (number | null)[] => {
    const out: (number | null)[] = new Array(closes.length).fill(null);
    for (let i = n - 1; i < closes.length; i++) {
      let sum = 0;
      for (let j = i - n + 1; j <= i; j++) sum += closes[j];
      out[i] = sum / n;
    }
    return out;
  };
  const ma3 = smaAt(3);
  const ma6 = smaAt(6);
  const ma12 = smaAt(12);
  const ma24 = smaAt(24);
  const out: (number | null)[] = new Array(closes.length).fill(null);
  for (let i = 0; i < closes.length; i++) {
    const a = ma3[i], b = ma6[i], c = ma12[i], d = ma24[i];
    if (a != null && b != null && c != null && d != null) {
      out[i] = (a + b + c + d) / 4;
    }
  }
  return out;
}

/**
 * 抛物线 SAR（TDX 风格递推，与后端 _compute_sar 同公式/同默认 AF）。
 * ohlc rows are [open, close, low, high]。
 */
export function computeSar(
  data: KlineData,
  afStart = 0.02,
  afStep = 0.02,
  afMax = 0.2,
): { sar: (number | null)[]; trend: (1 | -1)[] } {
  const ohlc = data.ohlc ?? [];
  const high = ohlc.map((r) => r[3]);
  const low = ohlc.map((r) => r[2]);
  const n = ohlc.length;
  const sar: (number | null)[] = new Array(n).fill(null);
  const trend: (1 | -1)[] = new Array(n).fill(1);
  if (n === 0) return { sar, trend };

  let cur: 1 | -1 = 1;
  let af = afStart;
  let ep = high[0];
  const sarVals: number[] = new Array(n).fill(0);
  sarVals[0] = low[0];
  sar[0] = low[0];

  for (let i = 1; i < n; i++) {
    const prevSar = sarVals[i - 1];
    if (cur === 1) {
      sarVals[i] = prevSar + af * (ep - prevSar);
      sarVals[i] = Math.min(sarVals[i], low[i - 1]);
      if (i >= 2) sarVals[i] = Math.min(sarVals[i], low[i - 2]);
      if (low[i] < sarVals[i]) {
        cur = -1;
        sarVals[i] = ep;
        ep = low[i];
        af = afStart;
      } else if (high[i] > ep) {
        ep = high[i];
        af = Math.min(af + afStep, afMax);
      }
    } else {
      sarVals[i] = prevSar + af * (ep - prevSar);
      sarVals[i] = Math.max(sarVals[i], high[i - 1]);
      if (i >= 2) sarVals[i] = Math.max(sarVals[i], high[i - 2]);
      if (high[i] > sarVals[i]) {
        cur = 1;
        sarVals[i] = ep;
        ep = high[i];
        af = afStart;
      } else if (low[i] < ep) {
        ep = low[i];
        af = Math.min(af + afStep, afMax);
      }
    }
    sar[i] = sarVals[i];
    trend[i] = cur;
  }
  return { sar, trend };
}

/**
 * 布林通道 BOLL（与后端 _compute_boll 同公式）：mid = SMA(Close, N)，
 * upper/lower = mid ± stdDev × std(Close, N)（ddof=1）。前 N−1 根 null。
 */
export function computeBoll(
  data: KlineData,
  period = 20,
  stdDev = 2,
): { upper: (number | null)[]; mid: (number | null)[]; lower: (number | null)[] } {
  const closes = (data.ohlc ?? []).map((r) => r[1]);
  const n = closes.length;
  const upper: (number | null)[] = new Array(n).fill(null);
  const mid: (number | null)[] = new Array(n).fill(null);
  const lower: (number | null)[] = new Array(n).fill(null);
  for (let i = period - 1; i < n; i++) {
    let sum = 0;
    for (let j = i - period + 1; j <= i; j++) sum += closes[j];
    const mean = sum / period;
    let sq = 0;
    for (let j = i - period + 1; j <= i; j++) sq += (closes[j] - mean) ** 2;
    const std = Math.sqrt(sq / (period - 1));
    mid[i] = mean;
    upper[i] = mean + stdDev * std;
    lower[i] = mean - stdDev * std;
  }
  return { upper, mid, lower };
}
