/**
 * GlobalIndicesStrip — 全球指数概览条（Phase 17.39）。
 *
 * 数据来自 `GET /api/global-indices`（腾讯源，10 指数：A 股四 + 港股三 + 美股三大，
 * 内存缓存 交易时段 60s / 盘后 600s）。横向滚动卡片，涨跌配色市场页惯例
 * （红涨 #F23645 / 绿跌 #26A69A），60s 静默轮询。
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../lib/api";
import type { GlobalIndexItem, GlobalIndicesResponse } from "../../lib/types";

const REFRESH_INTERVAL = 60_000;

function signClass(v: number | null | undefined): string {
  if (v == null || v === 0) return "text-[#787B86]";
  return v > 0 ? "text-[#F23645]" : "text-[#26A69A]";
}

interface Props {
  /** 仅用于测试/预览：给定初始数据，跳过首屏加载态。 */
  initialData?: GlobalIndicesResponse | null;
}

export default function GlobalIndicesStrip({ initialData = null }: Props) {
  const [data, setData] = useState<GlobalIndicesResponse | null>(initialData);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const fetchData = useCallback(
    async (silent = true) => {
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      try {
        const resp = await api.getGlobalIndices(ctrl.signal);
        setData(resp);
        setError(null);
      } catch (err: any) {
        if (err?.name === "AbortError") return;
        if (!silent) setError(err?.message ?? String(err));
      }
    },
    [],
  );

  useEffect(() => {
    if (!initialData) fetchData(true);
    const timer = setInterval(() => {
      if (typeof document !== "undefined" && document.hidden) return;
      fetchData(true);
    }, REFRESH_INTERVAL);
    return () => {
      clearInterval(timer);
      abortRef.current?.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const items: GlobalIndexItem[] = data?.items ?? [];
  if (!items.length) {
    return error ? (
      <div className="px-3 py-1 text-[10px] text-[#F23645] border-b border-[#1E222D]">全球指数加载失败：{error}</div>
    ) : null;
  }

  return (
    <div className="flex items-center gap-2 px-3 py-1.5 border-b border-[#1E222D] overflow-x-auto flex-shrink-0">
      <span className="text-[10px] text-[#4C525E] flex-shrink-0">全球指数</span>
      {items.map((i) => (
        <div
          key={`${i.region}-${i.code}`}
          className="flex items-center gap-1.5 px-2 py-0.5 rounded bg-[#131722] flex-shrink-0"
          title={`${i.name}（${i.currency}）${i.quote_time}`}
        >
          <span className="text-[10px] text-[#787B86]">{i.name}</span>
          <span className="text-[11px] tabular-nums text-[#D1D4DC]">
            {i.price == null ? "—" : i.price.toLocaleString("zh-CN", { maximumFractionDigits: 2 })}
          </span>
          <span className={`text-[10px] tabular-nums ${signClass(i.chg_pct)}`}>
            {i.chg_pct == null ? "—" : `${i.chg_pct > 0 ? "+" : ""}${i.chg_pct.toFixed(2)}%`}
          </span>
        </div>
      ))}
      {data?.as_of && (
        <span className="text-[9px] text-[#4C525E] flex-shrink-0 ml-auto">{data.as_of.replace("T", " ")}</span>
      )}
    </div>
  );
}
