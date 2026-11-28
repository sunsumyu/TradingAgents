/**
 * GlobalQuotesPanel — 港股 / 美股行情列表（Phase 17.37）。
 *
 * 数据来自 `GET /api/global-quotes`：push2 全集（代码/名称，日缓存）+ 腾讯批量行情
 * （内存缓存，交易时段 20s / 盘后 300s）+ 服务端过滤/排序/分页，与 StockListPanel
 * （A 股行情列表，Phase 17.32）同契约。前端只渲染当前页（100 条/页）。
 *
 * 交互：
 *   - 代码/名称/英文名搜索（300ms 防抖）
 *   - 板块筛选：hk=主板/创业板/基金REITs/牛熊证/涡轮；us=NYSE/NASDAQ/AMEX
 *   - 点击表头按该列排序（服务端）
 *   - 服务端分页（上一页/下一页）
 *   - 交易时段每 30s 自动刷新（hk 09:30-16:10 / us 21:30-05:10 北京时间近似）
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Download, Loader2, RefreshCw, Search } from "lucide-react";
import { api } from "../../lib/api";
import type {
  FeatureColumn,
  GlobalQuoteItem,
  GlobalQuotesResponse,
} from "../../lib/types";
import { downloadCsv } from "../shared/GenericDataTable";

const PAGE_SIZE = 100;
const REFRESH_INTERVAL = 30_000;
const SEARCH_DEBOUNCE = 300;

const HK_BOARDS: { key: string; label: string }[] = [
  { key: "all", label: "全部" },
  { key: "main", label: "主板" },
  { key: "gem", label: "创业板" },
  { key: "funds", label: "基金REITs" },
  { key: "cbbc", label: "牛熊证" },
  { key: "warrant", label: "涡轮" },
];

const US_BOARDS: { key: string; label: string }[] = [
  { key: "all", label: "全部" },
  { key: "nyse", label: "NYSE" },
  { key: "nasdaq", label: "NASDAQ" },
  { key: "amex", label: "AMEX" },
];

interface Column {
  key: string;
  label: string;
  align: "left" | "right";
  sortable: boolean;
  /** 板块可见性：undefined = 全部可见 */
  markets?: ("hk" | "us")[];
  render: (row: GlobalQuoteItem) => string;
  colored?: boolean;
}

function fmt(v: number | null | undefined, digits = 2): string {
  if (v == null || !Number.isFinite(v)) return "—";
  return v.toLocaleString("zh-CN", { maximumFractionDigits: digits });
}

export const GLOBAL_QUOTE_COLUMNS: Column[] = [
  { key: "code", label: "代码", align: "left", sortable: true, render: (r) => r.code },
  { key: "name", label: "名称", align: "left", sortable: true, render: (r) => r.name },
  { key: "price", label: "最新价", align: "right", sortable: true, render: (r) => fmt(r.price) },
  {
    key: "chg_pct",
    label: "涨跌幅",
    align: "right",
    sortable: true,
    colored: true,
    render: (r) => (r.chg_pct == null ? "—" : `${r.chg_pct > 0 ? "+" : ""}${r.chg_pct.toFixed(2)}%`),
  },
  {
    key: "chg",
    label: "涨跌额",
    align: "right",
    sortable: true,
    render: (r) => (r.chg == null ? "—" : `${r.chg > 0 ? "+" : ""}${r.chg.toFixed(2)}`),
  },
  { key: "amount", label: "成交额(亿)", align: "right", sortable: true, render: (r) => fmt(r.amount) },
  { key: "turnover_pct", label: "换手率", align: "right", sortable: true, markets: ["us"], render: (r) => (r.turnover_pct == null ? "—" : `${r.turnover_pct.toFixed(2)}%`) },
  { key: "pe", label: "PE(TTM)", align: "right", sortable: true, render: (r) => fmt(r.pe) },
  { key: "amplitude", label: "振幅", align: "right", sortable: true, render: (r) => fmt(r.amplitude) },
  { key: "mcap_yi", label: "总市值(亿)", align: "right", sortable: true, render: (r) => fmt(r.mcap_yi) },
  { key: "float_mcap_yi", label: "流通市值(亿)", align: "right", sortable: true, render: (r) => fmt(r.float_mcap_yi) },
  { key: "eng_name", label: "英文名", align: "left", sortable: false, render: (r) => r.eng_name || "—" },
];

function signClass(v: number | null | undefined): string {
  if (v == null || v === 0) return "text-[#787B86]";
  return v > 0 ? "text-[#F23645]" : "text-[#26A69A]";
}

interface Props {
  market: "hk" | "us";
  /** 仅用于测试/预览：给定初始数据，跳过首屏加载态。 */
  initialData?: GlobalQuotesResponse | null;
}

export default function GlobalQuotesPanel({ market, initialData = null }: Props) {
  const [data, setData] = useState<GlobalQuotesResponse | null>(initialData);
  const [loading, setLoading] = useState(!initialData);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);

  const [searchInput, setSearchInput] = useState("");
  const [q, setQ] = useState("");
  const [board, setBoard] = useState("all");
  const [sort, setSort] = useState("amount");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);

  const abortRef = useRef<AbortController | null>(null);
  const reqIdRef = useRef(0);

  // 搜索防抖
  useEffect(() => {
    const t = setTimeout(() => {
      setQ(searchInput.trim());
      setPage(1);
    }, SEARCH_DEBOUNCE);
    return () => clearTimeout(t);
  }, [searchInput]);

  /** Phase 17.58: 港美股列表导出——按当前筛选/排序循环拉全量页后 buildCsv。 */
  const exportAll = useCallback(async () => {
    setExporting(true);
    try {
      const cols: FeatureColumn[] = [
        { key: "code", label: "代码", unit: "text", format: "text" },
        { key: "name", label: "名称", unit: "text", format: "text" },
        { key: "price", label: "最新价", unit: "元", format: "float2" },
        { key: "chg_pct", label: "涨跌幅", unit: "percent", format: "float2" },
        { key: "chg", label: "涨跌额", unit: "元", format: "float2" },
        { key: "amount", label: "成交额(亿)", unit: "亿元", format: "float2" },
        { key: "pe", label: "PE(TTM)", unit: "ratio", format: "float2" },
        { key: "amplitude", label: "振幅", unit: "percent", format: "float2" },
        { key: "mcap_yi", label: "总市值(亿)", unit: "亿元", format: "float2" },
        { key: "float_mcap_yi", label: "流通市值(亿)", unit: "亿元", format: "float2" },
        { key: "eng_name", label: "英文名", unit: "text", format: "text" },
        { key: "board", label: "板块", unit: "text", format: "text" },
      ];
      const all: Record<string, unknown>[] = [];
      const pageSize = 500;
      for (let page = 1; page <= 40; page++) {
        const resp = await api.getGlobalQuotes(
          { market, board, q, sort, order, page, page_size: pageSize },
          undefined,
        );
        all.push(...(resp.items as unknown as Record<string, unknown>[]));
        if (resp.items.length < pageSize) break;
      }
      downloadCsv(cols, all, `global_quotes_${market}_${new Date().toISOString().slice(0, 10)}.csv`);
    } finally {
      setExporting(false);
    }
  }, [market, board, q, sort, order]);

  const fetchData = useCallback(
    async (opts?: { force?: boolean; silent?: boolean }) => {
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      const reqId = ++reqIdRef.current;
      if (!opts?.silent) setLoading(true);
      try {
        const resp = await api.getGlobalQuotes(
          { market, board, q, sort, order, page, page_size: PAGE_SIZE, refresh: opts?.force },
          ctrl.signal,
        );
        if (reqId !== reqIdRef.current) return; // 丢弃过期响应
        setData(resp);
        setError(null);
      } catch (err: any) {
        if (err?.name === "AbortError") return;
        if (reqId !== reqIdRef.current) return;
        setError(err?.message ?? String(err));
      } finally {
        if (reqId === reqIdRef.current) setLoading(false);
      }
    },
    [market, board, q, sort, order, page],
  );

  // 条件变化 → 拉取
  useEffect(() => {
    fetchData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [market, board, q, sort, order, page]);

  // 定时刷新（静默；页面隐藏时跳过）
  useEffect(() => {
    const timer = setInterval(() => {
      if (typeof document !== "undefined" && document.hidden) return;
      fetchData({ silent: true });
    }, REFRESH_INTERVAL);
    return () => {
      clearInterval(timer);
      abortRef.current?.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [market, board, q, sort, order, page]);

  const toggleSort = (key: string) => {
    if (sort === key) {
      setOrder((o) => (o === "asc" ? "desc" : "asc"));
    } else {
      setSort(key);
      setOrder("desc");
    }
    setPage(1);
  };

  const boards = market === "hk" ? HK_BOARDS : US_BOARDS;
  const columns = useMemo(
    () => GLOBAL_QUOTE_COLUMNS.filter((c) => !c.markets || c.markets.includes(market)),
    [market],
  );
  const currency = market === "hk" ? "港元" : "美元";

  const pageCount = useMemo(
    () => (data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1),
    [data],
  );

  const breadth = data?.breadth;

  return (
    <div className="h-full flex flex-col min-h-0 bg-[#0D1117] text-[#D1D4DC]">
      {/* ── 工具栏 ─────────────────────────────────────────── */}
      <div className="flex items-center gap-3 px-3 py-2 border-b border-[#1E222D] flex-wrap flex-shrink-0">
        <div className="relative">
          <Search size={12} className="absolute left-2 top-1/2 -translate-y-1/2 text-[#4C525E]" />
          <input
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder={`搜索代码 / 名称 / 英文名`}
            className="w-44 pl-6 pr-2 py-1 text-[11px] rounded bg-[#131722] border border-[#1E222D] text-[#D1D4DC] placeholder:text-[#4C525E] outline-none focus:border-[#2962FF]"
          />
        </div>

        <div className="flex items-center gap-1">
          <span className="text-[10px] text-[#4C525E] mr-1">板块</span>
          {boards.map((b) => (
            <button
              key={b.key}
              onClick={() => { setBoard(b.key); setPage(1); }}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                board === b.key ? "bg-[#2A2E39] text-[#D1D4DC]" : "text-[#787B86] hover:text-[#D1D4DC]"
              }`}
            >
              {b.label}
            </button>
          ))}
        </div>

        <div className="flex-1" />

        {breadth && (
          <div className="flex items-center gap-2 text-[11px] tabular-nums">
            <span className="text-[#F23645]">涨 {breadth.up}</span>
            <span className="text-[#26A69A]">跌 {breadth.down}</span>
            <span className="text-[#787B86]">平 {breadth.flat}</span>
          </div>
        )}

        <button
          onClick={() => fetchData({ force: true })}
          className="flex items-center gap-1 px-2 py-0.5 text-[11px] text-[#787B86] hover:text-[#D1D4DC] rounded hover:bg-[#2A2E39]/60"
          title="强制刷新"
        >
          <RefreshCw size={11} />
          刷新
        </button>
        <button
          onClick={exportAll}
          disabled={exporting}
          className="flex items-center gap-1 px-2 py-0.5 text-[11px] text-[#787B86] hover:text-[#D1D4DC] rounded hover:bg-[#2A2E39]/60 disabled:opacity-40"
          title="导出 CSV（按当前筛选/排序拉取全量）"
        >
          {exporting
            ? <Loader2 size={11} className="animate-spin" />
            : <Download size={11} />}
          {exporting ? "导出中…" : "导出"}
        </button>
      </div>

      {/* ── 表体 ───────────────────────────────────────────── */}
      <div className="flex-1 min-h-0 overflow-auto">
        {error && !data ? (
          <div className="flex flex-col items-center justify-center h-full gap-2 text-xs">
            <span className="text-[#F23645]">✕ {error}</span>
            <button onClick={() => fetchData()} className="px-2 py-1 rounded bg-[#2A2E39] text-[#D1D4DC] hover:bg-[#363A45]">
              重试
            </button>
          </div>
        ) : loading && !data ? (
          <div className="flex items-center justify-center h-full text-xs text-[#787B86] gap-2">
            <Loader2 size={14} className="animate-spin" /> 加载{market === "hk" ? "港股" : "美股"}行情…
          </div>
        ) : !data || data.items.length === 0 ? (
          <div className="flex items-center justify-center h-full text-xs text-[#787B86]">
            {q ? "没有匹配的标的" : "暂无行情数据"}
          </div>
        ) : (
          <table className="w-full border-collapse text-[11px]">
            <thead className="sticky top-0 z-10 bg-[#131722]">
              <tr className="border-b border-[#1E222D]">
                {columns.map((col) => {
                  const active = sort === col.key;
                  return (
                    <th
                      key={col.key}
                      onClick={col.sortable ? () => toggleSort(col.key) : undefined}
                      className={`px-2 py-1.5 font-medium text-[#787B86] whitespace-nowrap ${
                        col.align === "right" ? "text-right" : "text-left"
                      } ${col.sortable ? "cursor-pointer select-none hover:text-[#D1D4DC]" : ""}`}
                      title={col.sortable ? `按 ${col.label} 排序` : undefined}
                    >
                      <span className="inline-flex items-center gap-0.5">
                        {col.label}
                        {active && (order === "asc" ? <ArrowUp size={9} /> : <ArrowDown size={9} />)}
                      </span>
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody>
              {data.items.map((row) => (
                <tr key={`${row.board}-${row.code}`} className="border-b border-[#1E222D]/50 hover:bg-[#2A2E39]/40">
                  <td className="px-2 py-1 font-mono text-[#2962FF] whitespace-nowrap">{row.code}</td>
                  <td className="px-2 py-1 text-[#D1D4DC] whitespace-nowrap max-w-[150px] truncate" title={row.name}>
                    {row.name}
                  </td>
                  <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">{fmt(row.price)}</td>
                  <td className={`px-2 py-1 text-right tabular-nums ${signClass(row.chg_pct)}`}>
                    {row.chg_pct == null ? "—" : `${row.chg_pct > 0 ? "+" : ""}${row.chg_pct.toFixed(2)}%`}
                  </td>
                  <td className={`px-2 py-1 text-right tabular-nums ${signClass(row.chg)}`}>
                    {row.chg == null ? "—" : `${row.chg > 0 ? "+" : ""}${row.chg.toFixed(2)}`}
                  </td>
                  <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">{fmt(row.amount)}</td>
                  {market === "us" && (
                    <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">
                      {row.turnover_pct == null ? "—" : `${row.turnover_pct.toFixed(2)}%`}
                    </td>
                  )}
                  <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">{fmt(row.pe)}</td>
                  <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">{fmt(row.amplitude)}</td>
                  <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]" title={`${currency}总市值`}>
                    {fmt(row.mcap_yi)}
                  </td>
                  <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]" title={`${currency}流通市值`}>
                    {fmt(row.float_mcap_yi)}
                  </td>
                  <td className="px-2 py-1 text-[#787B86] whitespace-nowrap max-w-[160px] truncate" title={row.eng_name}>
                    {row.eng_name || "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* ── 分页 / 元信息 ──────────────────────────────────── */}
      {data && (
        <div className="flex items-center justify-between px-3 py-1.5 border-t border-[#1E222D] text-[10px] text-[#787B86] flex-shrink-0">
          <span>
            共 {data.total.toLocaleString("zh-CN")} 只（{currency}）
            {data.as_of ? ` · ${data.as_of.replace("T", " ")}` : ""}
          </span>
          <div className="flex items-center gap-2">
            <span>
              {data.page} / {pageCount} 页
            </span>
            <button
              className="p-0.5 rounded hover:bg-[#2A2E39] disabled:opacity-30"
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={data.page <= 1}
              aria-label="上一页"
            >
              <ChevronLeft size={12} />
            </button>
            <button
              className="p-0.5 rounded hover:bg-[#2A2E39] disabled:opacity-30"
              onClick={() => setPage((p) => Math.min(pageCount, p + 1))}
              disabled={data.page >= pageCount}
              aria-label="下一页"
            >
              <ChevronRight size={12} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
