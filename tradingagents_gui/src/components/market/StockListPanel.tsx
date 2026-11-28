/**
 * StockListPanel — 全市场行情列表（约 5,200+ 只 A 股）。
 *
 * 数据来自 `GET /api/stock-list`：腾讯批量行情 + 服务端过滤/排序/分页。
 * 前端只渲染当前页（100 条/页），不做整表虚拟滚动 —— 5000+ 行不会进 DOM。
 *
 * 交互：
 *   - 代码/名称搜索（300ms 防抖）
 *   - 市场筛选：全部 / 沪 / 深 / 北
 *   - 板块筛选：全部 / 主板 / 科创板 / 创业板 / 北交所
 *   - 点击表头按该列排序（服务端）
 *   - 服务端分页（上一页/下一页）
 *   - 交易时段每 15s 自动刷新
 *   - 行点击进入个股分析；行尾「加自选」写入本地自选股
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Download, Loader2, RefreshCw, Search, Star } from "lucide-react";
import { api } from "../../lib/api";
import type {
  StockListBoard,
  StockListMarket,
  StockListResponse,
} from "../../lib/types";
import { loadWatchlistGroups, saveWatchlistGroups, syncToServer } from "../tradingview/watchlist-store";
import { downloadCsv } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

const PAGE_SIZE = 100;
const REFRESH_INTERVAL = 15_000;
const SEARCH_DEBOUNCE = 300;

const MARKETS: { key: StockListMarket; label: string }[] = [
  { key: "all", label: "全部" },
  { key: "sh", label: "沪" },
  { key: "sz", label: "深" },
  { key: "bj", label: "北" },
];

const BOARDS: { key: StockListBoard; label: string }[] = [
  { key: "all", label: "全部" },
  { key: "main", label: "主板" },
  { key: "star", label: "科创板" },
  { key: "gem", label: "创业板" },
  { key: "bse", label: "北交所" },
];

interface Column {
  key: string;
  label: string;
  align: "left" | "right";
  sortable: boolean;
  /** 单元格渲染 */
  render: (row: StockListResponse["items"][number]) => string;
  /** 涨跌配色（仅涨跌幅列） */
  colored?: boolean;
}

function fmt(v: number | null | undefined, digits = 2): string {
  if (v == null || !Number.isFinite(v)) return "—";
  return v.toFixed(digits);
}

export const STOCK_LIST_COLUMNS: Column[] = [
  { key: "code", label: "代码", align: "left", sortable: true, render: (r) => r.code },
  { key: "name", label: "名称", align: "left", sortable: true, render: (r) => r.name },
  { key: "price", label: "最新价", align: "right", sortable: true, render: (r) => fmt(r.price) },
  {
    key: "change_pct",
    label: "涨跌幅",
    align: "right",
    sortable: true,
    colored: true,
    render: (r) => (r.change_pct == null ? "—" : `${r.change_pct > 0 ? "+" : ""}${r.change_pct.toFixed(2)}%`),
  },
  {
    key: "change",
    label: "涨跌额",
    align: "right",
    sortable: true,
    render: (r) => (r.change == null ? "—" : `${r.change > 0 ? "+" : ""}${r.change.toFixed(2)}`),
  },
  { key: "amount", label: "成交额(亿)", align: "right", sortable: true, render: (r) => fmt(r.amount) },
  { key: "turnover_pct", label: "换手率", align: "right", sortable: true, render: (r) => (r.turnover_pct == null ? "—" : `${r.turnover_pct.toFixed(2)}%`) },
  { key: "volume_ratio", label: "量比", align: "right", sortable: true, render: (r) => fmt(r.volume_ratio) },
  { key: "pe_ttm", label: "PE(TTM)", align: "right", sortable: true, render: (r) => fmt(r.pe_ttm) },
  { key: "pb", label: "PB", align: "right", sortable: true, render: (r) => fmt(r.pb) },
  { key: "mcap_yi", label: "总市值(亿)", align: "right", sortable: true, render: (r) => fmt(r.mcap_yi) },
  { key: "float_mcap_yi", label: "流通市值(亿)", align: "right", sortable: true, render: (r) => fmt(r.float_mcap_yi) },
];

function signClass(v: number | null | undefined): string {
  if (v == null || v === 0) return "text-[#787B86]";
  return v > 0 ? "text-[#F23645]" : "text-[#26A69A]";
}

interface Props {
  onStockClick?: (code: string, name: string) => void;
  /** 仅用于测试/预览：给定初始数据，跳过首屏加载态。 */
  initialData?: StockListResponse | null;
}

export default function StockListPanel({ onStockClick, initialData = null }: Props) {
  const [data, setData] = useState<StockListResponse | null>(initialData);
  const [loading, setLoading] = useState(!initialData);
  const [error, setError] = useState<string | null>(null);

  const [searchInput, setSearchInput] = useState("");
  const [q, setQ] = useState("");
  const [market, setMarket] = useState<StockListMarket>("all");
  const [board, setBoard] = useState<StockListBoard>("all");
  const [sort, setSort] = useState("change_pct");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);

  const [added, setAdded] = useState<Set<string>>(new Set());
  const [exporting, setExporting] = useState(false);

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

  /** Phase 17.57: 全市场列表导出——按当前筛选/排序循环拉全量页后 buildCsv。 */
  const exportAll = useCallback(async () => {
    setExporting(true);
    try {
      const cols: FeatureColumn[] = [
        { key: "code", label: "代码", unit: "text", format: "text" },
        { key: "name", label: "名称", unit: "text", format: "text" },
        { key: "price", label: "最新价", unit: "元", format: "float2" },
        { key: "change_pct", label: "涨跌幅", unit: "percent", format: "float2" },
        { key: "change", label: "涨跌额", unit: "元", format: "float2" },
        { key: "amount", label: "成交额(亿)", unit: "亿元", format: "float2" },
        { key: "turnover_pct", label: "换手率", unit: "percent", format: "float2" },
        { key: "volume_ratio", label: "量比", unit: "ratio", format: "float2" },
        { key: "pe_ttm", label: "PE(TTM)", unit: "ratio", format: "float2" },
        { key: "pb", label: "PB", unit: "ratio", format: "float2" },
        { key: "mcap_yi", label: "总市值(亿)", unit: "亿元", format: "float2" },
        { key: "float_mcap_yi", label: "流通市值(亿)", unit: "亿元", format: "float2" },
      ];
      const all: Record<string, unknown>[] = [];
      const pageSize = 500;
      for (let page = 1; page <= 20; page++) {
        const resp = await api.getStockList(
          { market, board, q, sort, order, page, page_size: pageSize },
          undefined,
        );
        all.push(...(resp.items as unknown as Record<string, unknown>[]));
        if (resp.items.length < pageSize) break;
      }
      downloadCsv(cols, all, `stock_list_${market}_${new Date().toISOString().slice(0, 10)}.csv`);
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
        const resp = await api.getStockList(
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

  const handleAdd = (code: string, name: string) => {
    try {
      const groups = loadWatchlistGroups();
      if (!groups.length) return;
      const g = groups[0];
      if (!g.items.some((i) => i.ticker === code)) {
        g.items.push({ ticker: code, name });
        saveWatchlistGroups(groups);
        syncToServer(groups).catch(() => {});
      }
      setAdded((prev) => new Set(prev).add(code));
    } catch {
      /* ignore */
    }
  };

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
            placeholder="搜索代码 / 名称"
            className="w-44 pl-6 pr-2 py-1 text-[11px] rounded bg-[#131722] border border-[#1E222D] text-[#D1D4DC] placeholder:text-[#4C525E] outline-none focus:border-[#2962FF]"
          />
        </div>

        <div className="flex items-center gap-1">
          <span className="text-[10px] text-[#4C525E] mr-1">市场</span>
          {MARKETS.map((m) => (
            <button
              key={m.key}
              onClick={() => { setMarket(m.key); setPage(1); }}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                market === m.key ? "bg-[#2A2E39] text-[#D1D4DC]" : "text-[#787B86] hover:text-[#D1D4DC]"
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1">
          <span className="text-[10px] text-[#4C525E] mr-1">板块</span>
          {BOARDS.map((b) => (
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
            <Loader2 size={14} className="animate-spin" /> 加载全市场行情…
          </div>
        ) : !data || data.items.length === 0 ? (
          <div className="flex items-center justify-center h-full text-xs text-[#787B86]">
            {q ? "没有匹配的股票" : "暂无行情数据"}
          </div>
        ) : (
          <table className="w-full border-collapse text-[11px]">
            <thead className="sticky top-0 z-10 bg-[#131722]">
              <tr className="border-b border-[#1E222D]">
                {STOCK_LIST_COLUMNS.map((col) => {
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
                <th className="px-2 py-1.5 font-medium text-[#787B86] text-right whitespace-nowrap">操作</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((row) => (
                <tr
                  key={row.code}
                  className="border-b border-[#1E222D]/50 hover:bg-[#2A2E39]/40 cursor-pointer"
                  onClick={() => onStockClick?.(row.code, row.name)}
                >
                  <td className="px-2 py-1 font-mono text-[#2962FF] whitespace-nowrap">{row.code}</td>
                  <td className="px-2 py-1 text-[#D1D4DC] whitespace-nowrap max-w-[140px] truncate" title={row.name}>
                    {row.name}
                  </td>
                  <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">{fmt(row.price)}</td>
                  <td className={`px-2 py-1 text-right tabular-nums ${signClass(row.change_pct)}`}>
                    {row.change_pct == null ? "—" : `${row.change_pct > 0 ? "+" : ""}${row.change_pct.toFixed(2)}%`}
                  </td>
                  <td className={`px-2 py-1 text-right tabular-nums ${signClass(row.change)}`}>
                    {row.change == null ? "—" : `${row.change > 0 ? "+" : ""}${row.change.toFixed(2)}`}
                  </td>
                  <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">{fmt(row.amount)}</td>
                  <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">
                    {row.turnover_pct == null ? "—" : `${row.turnover_pct.toFixed(2)}%`}
                  </td>
                  <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">{fmt(row.volume_ratio)}</td>
                  <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">{fmt(row.pe_ttm)}</td>
                  <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">{fmt(row.pb)}</td>
                  <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">{fmt(row.mcap_yi)}</td>
                  <td className="px-2 py-1 text-right tabular-nums text-[#D1D4DC]">{fmt(row.float_mcap_yi)}</td>
                  <td className="px-2 py-1 text-right whitespace-nowrap">
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        handleAdd(row.code, row.name);
                      }}
                      className={`inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded text-[10px] ${
                        added.has(row.code)
                          ? "text-[#F0B90B]"
                          : "text-[#787B86] hover:text-[#F0B90B] hover:bg-[#2A2E39]"
                      }`}
                      title="加入自选股"
                    >
                      <Star size={10} fill={added.has(row.code) ? "currentColor" : "none"} />
                      {added.has(row.code) ? "已加" : "自选"}
                    </button>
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
            共 {data.total.toLocaleString("zh-CN")} 只
            {data.as_of ? ` · ${data.as_of.replace("T", " ")}` : ""}
            {data.source === "pg_snapshot" ? " · 快照降级" : ""}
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
