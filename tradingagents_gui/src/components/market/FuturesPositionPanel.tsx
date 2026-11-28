/**
 * FuturesPositionPanel — 股指期货持仓龙虎榜面板（Phase 13 批次 7，面板立项）。
 *
 * 后端 `futures_position`（中金所 ccpm，`_parse_futures_position`）返回：
 *   { variety, date, contracts: [ { symbol, volume|long|short:
 *       { items: [{rank, member, value, change}], total } } ] }
 *
 * 每个合约三个榜单（成交量 / 多头持仓 / 空头持仓），逐榜用小表渲染
 * （排序交给共享 `FeatureDataTable`，`kind=raw` 时自动降级 markdown）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface RankRow {
  rank: number | null;
  member: string;
  value: number | null;
  change: number | null;
}

interface Ranking {
  items: RankRow[];
  total: RankRow | null;
}

interface Contract {
  symbol: string;
  volume?: Ranking;
  long?: Ranking;
  short?: Ranking;
}

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  loading?: boolean;
}

const KINDS: { key: keyof Contract; title: string; accent: string; valueLabel: string }[] = [
  { key: "volume", title: "成交量龙虎榜", accent: "#2962FF", valueLabel: "成交量" },
  { key: "long", title: "多头持仓龙虎榜", accent: "#F23645", valueLabel: "多单持仓" },
  { key: "short", title: "空头持仓龙虎榜", accent: "#26A69A", valueLabel: "空单持仓" },
];

function columnsFor(valueLabel: string): FeatureColumn[] {
  return [
    { key: "rank", label: "名次", unit: "count", format: "int" },
    { key: "member", label: "会员简称", unit: "text", format: "text" },
    { key: "value", label: valueLabel, unit: "count", format: "int" },
    { key: "change", label: "增减", unit: "count", format: "signed" },
  ];
}

function rowsOf(ranking?: Ranking): Record<string, unknown>[] {
  if (!ranking) return [];
  const rows = [...(ranking.items ?? [])];
  if (ranking.total) rows.push(ranking.total);
  return rows as unknown as Record<string, unknown>[];
}

export default function FuturesPositionPanel({ data, rawMd = "", loading = false }: Props) {
  const contracts = (data?.contracts as Contract[] | undefined) ?? [];
  const variety = (data?.variety as string) ?? "IF";
  const date = (data?.date as string) ?? "";

  if (!contracts.length) {
    return (
      <div className="h-full min-h-0">
        <FeatureDataTable columns={[]} data={data ?? undefined} rawMd={rawMd} loading={loading} emptyText="暂无股指期货持仓数据" />
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto p-3 space-y-5" data-testid="futures-position-panel">
      <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#7E57C2]" />
        股指期货持仓龙虎榜 · {variety}
        {date ? <span className="text-[10px] text-text-muted font-normal">（{date} · 中金所前20会员排名）</span> : null}
      </div>
      {contracts.map((c) => (
        <div key={c.symbol} className="rounded border border-line/70">
          <div className="px-3 py-1.5 bg-bg-hover/50 text-[12px] text-text-primary font-medium">
            合约 {c.symbol}
          </div>
          <div className="grid grid-cols-1 xl:grid-cols-3 gap-0 divide-y xl:divide-y-0 xl:divide-x divide-line/60">
            {KINDS.map((k) => (
              <div key={k.key} className="min-w-0">
                <div className="text-[11px] text-text-secondary px-3 pt-2 flex items-center gap-1.5">
                  <span className="w-1 h-3 rounded-full" style={{ backgroundColor: k.accent }} />
                  {k.title}
                </div>
                <FeatureDataTable
                  columns={columnsFor(k.valueLabel)}
                  data={{ items: rowsOf(c[k.key] as Ranking | undefined) }}
                  rawMd=""
                  emptyText="暂无数据"
                  className="p-2"
                />
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
