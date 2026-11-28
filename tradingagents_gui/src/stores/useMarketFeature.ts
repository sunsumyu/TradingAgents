/**
 * useMarketFeature — Centralized Hook & In-memory Server-State Cache for A-stock features.
 *
 * Provides:
 * 1. Automatic in-memory caching across tab switches.
 * 2. In-flight request de-duplication.
 * 3. Graceful degradation: preserves data/raw_md seamlessly.
 */

import { useState, useEffect } from "react";
import { api } from "../lib/api";
import type { AstockFeatureEnvelope } from "../lib/types";

// In-memory cache singleton
const featureCache = new Map<string, AstockFeatureEnvelope<any>>();
const inFlightRequests = new Map<string, Promise<AstockFeatureEnvelope<any>>>();

export function getFeatureCacheKey(
  feature: string,
  ticker: string,
  params?: Record<string, unknown>,
): string {
  const paramStr = params && Object.keys(params).length ? JSON.stringify(params) : "";
  return `${feature}:${ticker}:${paramStr}`;
}

export function clearFeatureCache(): void {
  featureCache.clear();
  inFlightRequests.clear();
}

export function useMarketFeature<T = Record<string, unknown>>(
  feature?: string,
  params?: Record<string, unknown>,
  ticker: string = "000000",
  date: string = new Date().toISOString().slice(0, 10),
) {
  const cacheKey = feature ? getFeatureCacheKey(feature, ticker, params) : "";
  const cached = cacheKey
    ? (featureCache.get(cacheKey) as AstockFeatureEnvelope<T> | undefined)
    : undefined;

  const [data, setData] = useState<T | null>(cached?.data ?? null);
  const [rawMd, setRawMd] = useState<string>(cached?.raw_md ?? "");
  const [loading, setLoading] = useState<boolean>(!cached && !!feature);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!feature || !cacheKey) return;

    if (featureCache.has(cacheKey)) {
      const hit = featureCache.get(cacheKey) as AstockFeatureEnvelope<T>;
      setData(hit.data);
      setRawMd(hit.raw_md);
      setLoading(false);
      setError(null);
      return;
    }

    let active = true;
    setLoading(true);

    let promise = inFlightRequests.get(cacheKey);
    if (!promise) {
      promise = api.getAstockFeature<T>(feature, ticker, date, undefined, params);
      inFlightRequests.set(cacheKey, promise);
    }

    promise
      .then((res) => {
        featureCache.set(cacheKey, res);
        inFlightRequests.delete(cacheKey);
        if (!active) return;
        setData(res.data);
        setRawMd(res.raw_md);
        setError(null);
      })
      .catch((err) => {
        inFlightRequests.delete(cacheKey);
        if (!active) return;
        setError(err instanceof Error ? err.message : String(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [feature, cacheKey, ticker, date]);

  return { data, rawMd, loading, error };
}
