/**
 * WatchlistPanel — Right sidebar watchlist with grouped tickers.
 *
 * Groups are persisted in localStorage under the phase-4 spec key
 * "tradingagents_watchlist_groups". The first group ("自选股") is
 * always present and cannot be deleted; its tickers receive any
 * items orphaned by a group deletion.
 *
 * Each group is collapsible/expandable with state also persisted.
 * Tickers can be moved between groups via a small dropdown that
 * appears on hover. No drag-and-drop — keeps the compact sidebar simple.
 */

import { useState, useEffect, useCallback, useRef, useMemo } from "react";
import { Plus, X, ChevronDown, ChevronRight, Edit2, Trash2, MoreHorizontal, Download, Eraser } from "lucide-react";
import type { WatchlistItem, WatchlistGroup } from "./types";
import { COLORS } from "./chart-theme";
import { useRealtimePrices } from "../../lib/useRealtimePrices";
import {
  loadWatchlistGroups,
  saveWatchlistGroups,
  loadFromServer,
  syncToServer,
} from "./watchlist-store";
import { downloadCsv } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

// ── Props ───────────────────────────────────────────────────────────────────

interface Props {
  onSelect: (ticker: string) => void;
  currentTicker?: string;
}

// ── Component ───────────────────────────────────────────────────────────────

export default function WatchlistPanel({ onSelect, currentTicker }: Props) {
  const [groups, setGroups] = useState<WatchlistGroup[]>(() => loadWatchlistGroups());
  const [input, setInput] = useState("");
  // Which group is receiving the next "Add ticker" action
  const [activeGroupId, setActiveGroupId] = useState<string>(() => groups[0]?.id ?? "");
  /** Phase 17.63: 分组内按涨跌幅降序排列（盯盘：强弱个股一眼可见）。 */
  const [sortByPct, setSortByPct] = useState(false);
  const [editingGroupId, setEditingGroupId] = useState<string | null>(null);
  const [editingName, setEditingName] = useState("");
  const editInputRef = useRef<HTMLInputElement>(null);
  const prevGroupsRef = useRef<WatchlistGroup[]>(groups);
  const syncTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const skipSyncRef = useRef(false);

  // ── Server sync on mount ────────────────────────────────────────────────
  useEffect(() => {
    let cancelled = false;
    loadFromServer(groups).then((merged) => {
      if (!cancelled) {
        skipSyncRef.current = true; // skip sync for server-originated change
        setGroups(merged);
        prevGroupsRef.current = merged;
      }
    });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ── Save to localStorage + debounced server sync ────────────────────────
  useEffect(() => {
    saveWatchlistGroups(groups);

    // Skip server sync for server-originated changes
    if (skipSyncRef.current) {
      skipSyncRef.current = false;
      return;
    }

    // Compute deletions by diffing with previous state
    const prev = prevGroupsRef.current;
    const prevTickerSet = new Set(
      prev.flatMap((g) => g.items.map((i) => `${g.id}:${i.ticker}`)),
    );
    const currTickerSet = new Set(
      groups.flatMap((g) => g.items.map((i) => `${g.id}:${i.ticker}`)),
    );
    const deletedItems: { group_id: string; ticker: string }[] = [];
    for (const key of prevTickerSet) {
      if (!currTickerSet.has(key)) {
        const [group_id, ticker] = key.split(":");
        deletedItems.push({ group_id, ticker });
      }
    }
    const prevGroupIds = new Set(prev.map((g) => g.id));
    const currGroupIds = new Set(groups.map((g) => g.id));
    const deletedGroupIds = [...prevGroupIds].filter((id) => !currGroupIds.has(id));

    prevGroupsRef.current = groups;

    // Debounce server sync (500ms)
    if (syncTimerRef.current) clearTimeout(syncTimerRef.current);
    syncTimerRef.current = setTimeout(() => {
      syncToServer(groups, deletedGroupIds, deletedItems).then((result) => {
        if (result) {
          // Apply server-merged state back (handles cross-device changes)
          const synced = result.groups.map((g) => ({
            id: g.id,
            name: g.name,
            items: g.items,
            collapsed: g.collapsed,
          }));
          skipSyncRef.current = true;
          setGroups(synced);
          prevGroupsRef.current = synced;
        }
      });
    }, 500);

    return () => {
      if (syncTimerRef.current) clearTimeout(syncTimerRef.current);
    };
  }, [groups]);

  useEffect(() => {
    if (editingGroupId) editInputRef.current?.focus();
  }, [editingGroupId]);

  // ── Realtime quotes (HTTP polling, 5s) ───────────────────────────────────
  const allTickers = useMemo(
    () => groups.flatMap((g) => g.items.map((i) => i.ticker)),
    [groups],
  );
  const realtimePrices = useRealtimePrices(allTickers);

  /** Merge the polled snapshot onto stored items (polled data wins). */
  const priceFor = useCallback(
    (ticker: string): WatchlistItem | null => {
      const rt = realtimePrices.get(ticker);
      if (!rt) return null;
      return {
        ticker,
        lastPrice: rt.price,
        change: rt.change,
        changePercent: rt.changePct,
        name: rt.name ?? undefined,
      };
    },
    [realtimePrices],
  );

  /** Phase 17.55: 全部分组自选股快照导出 CSV（含实时价/涨跌幅，所见即所得）。 */
  const exportCsv = useCallback(() => {
    const columns: FeatureColumn[] = [
      { key: "group", label: "分组", unit: "text", format: "text" },
      { key: "ticker", label: "代码", unit: "text", format: "text" },
      { key: "name", label: "名称", unit: "text", format: "text" },
      { key: "price", label: "最新价", unit: "元", format: "float2" },
      { key: "change", label: "涨跌额", unit: "元", format: "float2" },
      { key: "chg_pct", label: "涨跌幅", unit: "percent", format: "float2" },
    ];
    const rows = groups.flatMap((g) =>
      g.items.map((i) => {
        const rt = priceFor(i.ticker);
        return {
          group: g.name,
          ticker: i.ticker,
          name: rt?.name ?? i.name ?? "",
          price: rt?.lastPrice ?? null,
          change: rt?.change ?? null,
          chg_pct: rt?.changePercent ?? null,
        };
      }),
    );
    downloadCsv(columns, rows, `watchlist_${new Date().toISOString().slice(0, 10)}.csv`);
  }, [groups, priceFor]);

  // ── Ticker operations ────────────────────────────────────────────────────

  const addItem = useCallback(() => {
    // Phase 17.64: 支持分隔符批量导入（逗号/分号/空格/换行分隔多代码）
    const tickers = input
      .split(/[,;\s]+/)
      .map((t) => t.trim().toUpperCase())
      .filter((t) => t.length > 0);
    setGroups((prev) =>
      prev.map((g) => {
        if (g.id !== activeGroupId) return g;
        const have = new Set(g.items.map((i) => i.ticker));
        const add = tickers.filter((t) => !have.has(t));
        if (add.length === 0) return g;
        return { ...g, items: [...g.items, ...add.map((ticker) => ({ ticker }))] };
      }),
    );
    setInput("");
  }, [input, activeGroupId]);

  /** Phase 17.64: 清空当前分组（保留分组本身）。 */
  const clearGroup = useCallback(() => {
    setGroups((prev) =>
      prev.map((g) => (g.id === activeGroupId ? { ...g, items: [] } : g)),
    );
  }, [activeGroupId]);

  const removeItem = useCallback((ticker: string) => {
    setGroups((prev) =>
      prev.map((g) => ({ ...g, items: g.items.filter((i) => i.ticker !== ticker) })),
    );
  }, []);

  const moveItem = useCallback((fromGroupId: string, toGroupId: string, ticker: string) => {
    if (fromGroupId === toGroupId) return;
    setGroups((prev) => {
      let movedItem: WatchlistItem | undefined;
      const next = prev.map((g) => {
        if (g.id === fromGroupId) {
          movedItem = g.items.find((i) => i.ticker === ticker);
          return { ...g, items: g.items.filter((i) => i.ticker !== ticker) };
        }
        return g;
      });
      if (!movedItem) return prev;
      return next.map((g) => {
        if (g.id !== toGroupId) return g;
        if (g.items.some((i) => i.ticker === ticker)) return g;
        return { ...g, items: [...g.items, movedItem!] };
      });
    });
  }, []);

  // ── Group operations ─────────────────────────────────────────────────────

  const addGroup = useCallback(() => {
    const id = `g_${Date.now()}`;
    setGroups((prev) => [...prev, { id, name: `分组${prev.length}`, items: [], collapsed: false }]);
  }, []);

  const removeGroup = useCallback(
    (groupId: string) => {
      const defaultGroup = groups[0];
      if (!defaultGroup || groupId === defaultGroup.id) return; // can't delete default
      setGroups((prev) => {
        const deleted = prev.find((g) => g.id === groupId);
        const itemsToKeep = deleted?.items ?? [];
        return prev
          .filter((g) => g.id !== groupId)
          .map((g) =>
            g.id === defaultGroup.id
              ? {
                  ...g,
                  items: [
                    ...g.items,
                    ...itemsToKeep.filter((i) => !g.items.some((x) => x.ticker === i.ticker)),
                  ],
                }
              : g,
          );
      });
    },
    [groups],
  );

  const toggleCollapse = useCallback((groupId: string) => {
    setGroups((prev) =>
      prev.map((g) => (g.id === groupId ? { ...g, collapsed: !g.collapsed } : g)),
    );
  }, []);

  const renameGroup = useCallback(
    (groupId: string) => {
      const trimmed = editingName.trim();
      if (!trimmed) return;
      setGroups((prev) => prev.map((g) => (g.id === groupId ? { ...g, name: trimmed } : g)));
      setEditingGroupId(null);
    },
    [editingName],
  );

  // Total count across all groups
  const totalCount = groups.reduce((s, g) => s + g.items.length, 0);

  // ── Render ─────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col h-full bg-[#131722] border-l border-[#2B2B43] text-xs">
      {/* Header */}
      <div className="flex items-center justify-between px-3 h-8 border-b border-[#2B2B43]">
        <span className="text-[#787B86] font-medium">Watchlist</span>
        <span className="text-[#787B86] text-[10px]">{totalCount}</span>
      </div>

      {/* Add ticker input */}
      <div className="flex items-center gap-1 px-2 py-1.5 border-b border-[#2B2B43]">
        <select
          value={activeGroupId}
          onChange={(e) => setActiveGroupId(e.target.value)}
          className="bg-[#1E222D] text-[#D1D4DC] text-[10px] px-1 py-1 rounded border border-[#2B2B43] focus:outline-none focus:border-[#2962FF] w-[72px] truncate"
          title="添加到哪个分组"
        >
          {groups.map((g) => (
            <option key={g.id} value={g.id}>
              {g.name}
            </option>
          ))}
        </select>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && addItem()}
          placeholder="Add ticker...（可批量：逗号/空格分隔）"
          title="支持批量导入：逗号/分号/空格/换行分隔多个 6 位代码"
          className="flex-1 bg-[#1E222D] text-[#D1D4DC] text-xs px-2 py-1 rounded border border-[#2B2B43] focus:outline-none focus:border-[#2962FF] placeholder:text-[#787B86]"
        />
        <button
          onClick={addItem}
          className="p-1 text-[#787B86] hover:text-[#D1D4DC] transition-colors"
        >
          <Plus size={14} />
        </button>
        <button
          onClick={exportCsv}
          className="p-1 text-[#787B86] hover:text-[#D1D4DC] transition-colors"
          title="导出全部分组快照 CSV（含实时价）"
        >
          <Download size={14} />
        </button>
        <button
          onClick={clearGroup}
          className="p-1 text-[#787B86] hover:text-[#F23645] transition-colors"
          title="清空当前分组（保留分组本身）"
        >
          <Eraser size={14} />
        </button>
      </div>

      {/* Phase 17.62: 分组涨跌概览条（盯盘场景：整体强弱一眼可见） */}
      {(() => {
        const active = groups.find((g) => g.id === activeGroupId);
        if (!active || active.items.length === 0) return null;
        let up = 0;
        let down = 0;
        let flat = 0;
        let sumPct = 0;
        let counted = 0;
        for (const item of active.items) {
          const rt = priceFor(item.ticker);
          const pct = rt?.changePercent;
          if (pct == null) continue;
          if (pct > 0) up += 1;
          else if (pct < 0) down += 1;
          else flat += 1;
          sumPct += pct;
          counted += 1;
        }
        const avg = counted > 0 ? sumPct / counted : 0;
        return (
          <div className="flex items-center gap-2 px-2 py-1 border-b border-[#2B2B43] text-[10px] tabular-nums flex-shrink-0">
            <span className="text-[#787B86]">{active.name}</span>
            <span className="text-[#F23645]">涨 {up}</span>
            <span className="text-[#26A69A]">跌 {down}</span>
            <span className="text-[#787B86]">平 {flat}</span>
            <span className={avg > 0 ? "text-[#F23645]" : avg < 0 ? "text-[#26A69A]" : "text-[#787B86]"}>
              均 {counted > 0 ? (avg > 0 ? "+" : "") + avg.toFixed(2) + "%" : "—"}
            </span>
            <button
              onClick={() => setSortByPct((v) => !v)}
              className={"ml-auto px-1 rounded " + (sortByPct ? "text-[#2962FF]" : "text-[#787B86] hover:text-[#D1D4DC]")}
              title="按涨跌幅排序组内个股"
            >
              {sortByPct ? "已按涨跌幅排序" : "排序"}
            </button>
          </div>
        );
      })()}

      {/* Groups list */}
      <div className="flex-1 overflow-y-auto">
        {groups.map((group) => (
          <div key={group.id} className="border-b border-[#2B2B43]">
            {/* Group header */}
            <div
              className="flex items-center h-7 px-2 gap-1 cursor-pointer hover:bg-[#1E222D] transition-colors select-none"
              onClick={() => toggleCollapse(group.id)}
            >
              {group.collapsed ? (
                <ChevronRight size={10} className="text-[#787B86] shrink-0" />
              ) : (
                <ChevronDown size={10} className="text-[#787B86] shrink-0" />
              )}

              {editingGroupId === group.id ? (
                <input
                  ref={editInputRef}
                  value={editingName}
                  onChange={(e) => setEditingName(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") renameGroup(group.id);
                    if (e.key === "Escape") setEditingGroupId(null);
                  }}
                  onBlur={() => renameGroup(group.id)}
                  onClick={(e) => e.stopPropagation()}
                  className="flex-1 bg-[#1E222D] text-[#D1D4DC] text-[11px] px-1 py-0.5 rounded border border-[#2962FF] focus:outline-none"
                />
              ) : (
                <span className="flex-1 text-[11px] font-medium text-[#787B86] truncate">
                  {group.name}
                </span>
              )}

              <span className="text-[9px] text-[#4C525E] tabular-nums">{group.items.length}</span>

              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setEditingGroupId(group.id);
                  setEditingName(group.name);
                }}
                className="p-0.5 text-[#787B86] hover:text-[#D1D4DC] transition-colors"
                title="重命名分组"
              >
                <Edit2 size={9} />
              </button>

              {group.id !== groups[0]?.id && (
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    removeGroup(group.id);
                  }}
                  className="p-0.5 text-[#787B86] hover:text-[#F23645] transition-colors"
                  title="删除分组（标的回流到自选股）"
                >
                  <Trash2 size={9} />
                </button>
              )}
            </div>

            {/* Column headers (shown when expanded and has items) */}
            {!group.collapsed && group.items.length > 0 && (
              <div className="grid grid-cols-[1fr_60px_50px_40px] px-3 py-1 text-[10px] text-[#787B86] border-t border-[#2B2B43]">
                <span>Symbol</span>
                <span className="text-right">Last</span>
                <span className="text-right">Chg</span>
                <span className="text-right">Chg%</span>
              </div>
            )}

            {/* Ticker rows */}
            {!group.collapsed && (
              <>
                {(sortByPct
                  ? [...group.items].sort((a, b) => {
                      // 按涨跌幅降序；无实时数据的排尾（保持原相对顺序）
                      const pa = priceFor(a.ticker)?.changePercent;
                      const pb = priceFor(b.ticker)?.changePercent;
                      if (pa == null && pb == null) return 0;
                      if (pa == null) return 1;
                      if (pb == null) return -1;
                      return pb - pa;
                    })
                  : group.items
                ).map((item) => (
                  <TickerRow
                    key={item.ticker}
                    item={priceFor(item.ticker) ?? item}
                    isActive={item.ticker === currentTicker}
                    groupId={group.id}
                    allGroups={groups}
                    onSelect={onSelect}
                    onRemove={removeItem}
                    onMove={moveItem}
                  />
                ))}
              </>
            )}
          </div>
        ))}

        {/* Add-group button */}
        <button
          onClick={addGroup}
          className="w-full flex items-center justify-center gap-1 py-1.5 text-[10px] text-[#787B86] hover:bg-[#1E222D] hover:text-[#D1D4DC] transition-colors"
        >
          <Plus size={10} />
          新建分组
        </button>
      </div>
    </div>
  );
}

// ── Ticker row with move-to-group dropdown ─────────────────────────────────

function TickerRow({
  item,
  isActive,
  groupId,
  allGroups,
  onSelect,
  onRemove,
  onMove,
}: {
  item: WatchlistItem;
  isActive: boolean;
  groupId: string;
  allGroups: WatchlistGroup[];
  onSelect: (ticker: string) => void;
  onRemove: (ticker: string) => void;
  onMove: (fromGroupId: string, toGroupId: string, ticker: string) => void;
}) {
  const [showMove, setShowMove] = useState(false);
  const moveRef = useRef<HTMLDivElement>(null);

  // Close move dropdown on outside click
  useEffect(() => {
    if (!showMove) return;
    const handler = (e: MouseEvent) => {
      if (!moveRef.current?.contains(e.target as Node)) setShowMove(false);
    };
    window.addEventListener("mousedown", handler);
    return () => window.removeEventListener("mousedown", handler);
  }, [showMove]);

  const isPositive = (item.changePercent ?? 0) >= 0;
  const changeColor = isPositive ? COLORS.up : COLORS.down;
  const otherGroups = allGroups.filter((g) => g.id !== groupId);

  return (
    <div
      onClick={() => onSelect(item.ticker)}
      className="grid grid-cols-[1fr_60px_50px_40px] items-center px-3 py-1.5 cursor-pointer transition-colors group"
      style={{
        backgroundColor: isActive ? "#2A2E39" : "transparent",
      }}
      onMouseEnter={(e) => {
        if (!isActive) e.currentTarget.style.backgroundColor = "#1E222D";
      }}
      onMouseLeave={(e) => {
        if (!isActive) e.currentTarget.style.backgroundColor = "transparent";
      }}
    >
      <div className="flex items-center gap-1 min-w-0">
        <span className="font-medium text-[#D1D4DC] truncate">{item.ticker}</span>

        {/* Move-to dropdown trigger */}
        {otherGroups.length > 0 && (
          <div ref={moveRef} className="relative">
            <button
              onClick={(e) => {
                e.stopPropagation();
                setShowMove((v) => !v);
              }}
              className="opacity-0 group-hover:opacity-100 text-[#787B86] hover:text-[#D1D4DC] transition-all p-0"
              title="移动到其他分组"
            >
              <MoreHorizontal size={10} />
            </button>
            {showMove && (
              <div className="absolute top-4 left-0 z-20 min-w-[80px] py-1 rounded bg-[#1E222D] border border-[#2B2B43] shadow-lg">
                {otherGroups.map((g) => (
                  <button
                    key={g.id}
                    onClick={(e) => {
                      e.stopPropagation();
                      onMove(groupId, g.id, item.ticker);
                      setShowMove(false);
                    }}
                    className="block w-full text-left px-2 py-1 text-[10px] text-[#D1D4DC] hover:bg-[#2A2E39] transition-colors"
                  >
                    → {g.name}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        <button
          onClick={(e) => {
            e.stopPropagation();
            onRemove(item.ticker);
          }}
          className="opacity-0 group-hover:opacity-100 text-[#787B86] hover:text-[#F23645] transition-all"
        >
          <X size={10} />
        </button>
      </div>
      <span className="text-right font-mono text-[#D1D4DC]">
        {item.lastPrice?.toFixed(2) ?? "—"}
      </span>
      <span className="text-right font-mono" style={{ color: changeColor }}>
        {item.change != null
          ? `${item.change >= 0 ? "+" : ""}${item.change.toFixed(2)}`
          : "—"}
      </span>
      <span className="text-right font-mono" style={{ color: changeColor }}>
        {item.changePercent != null
          ? `${item.changePercent >= 0 ? "+" : ""}${item.changePercent.toFixed(2)}%`
          : "—"}
      </span>
    </div>
  );
}
