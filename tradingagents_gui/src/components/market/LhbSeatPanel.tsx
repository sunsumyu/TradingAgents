/**
 * LhbSeatPanel — 龙虎榜「营业部统计」面板（Phase 17.34）。
 *
 * 数据来自东财数据中心 lhb 域营业部维度三张报表：
 *   RPT_OPERATEDEPT_ACTIVE        — 每日活跃营业部（按上榜日，当日全量）
 *   RPT_OPERATEDEPT_LIST_STATISTICS — 营业部上榜统计（统计周期 01/02/03/04）
 *   RPT_RATEDEPT_RETURNT_RANKING   — 营业部回报排行（上榜后 1/2/3/5/10 日表现）
 *
 * 金额已由后端归一为**万元**（源字段元 × zoom:-4）；涨幅/概率已是百分数。
 * 经 FeatureDataTable 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

export type LhbSeatCycle = "01" | "02" | "03" | "04";

export const LHB_SEAT_CYCLES: { cycle: LhbSeatCycle; name: string }[] = [
  { cycle: "01", name: "近一月" },
  { cycle: "02", name: "近三月" },
  { cycle: "03", name: "近六月" },
  { cycle: "04", name: "近一年" },
];

const SEAT_DAILY_COLUMNS: FeatureColumn[] = [
  { key: "date", label: "上榜日期", unit: "date", format: "date" },
  { key: "abbr", label: "营业部简称", unit: "text", format: "text" },
  { key: "full_name", label: "营业部全称", unit: "text", format: "text" },
  { key: "buy_times", label: "买入次数", unit: "count", format: "int" },
  { key: "sell_times", label: "卖出次数", unit: "count", format: "int" },
  { key: "buy_amt_wan", label: "买入额(万元)", unit: "万元", format: "float2" },
  { key: "sell_amt_wan", label: "卖出额(万元)", unit: "万元", format: "float2" },
  { key: "net_amt_wan", label: "净额(万元)", unit: "万元", format: "signed" },
  { key: "stock", label: "上榜股", unit: "text", format: "text" },
];

const SEAT_STAT_COLUMNS: FeatureColumn[] = [
  { key: "cycle", label: "统计周期", unit: "text", format: "text" },
  { key: "abbr", label: "营业部简称", unit: "text", format: "text" },
  { key: "full_name", label: "营业部全称", unit: "text", format: "text" },
  { key: "onlist_times", label: "上榜次数", unit: "count", format: "int" },
  { key: "amount_wan", label: "动用资金总额(万元)", unit: "万元", format: "float2" },
  { key: "buy_amt_wan", label: "买入资金(万元)", unit: "万元", format: "float2" },
  { key: "buy_times", label: "买入次数", unit: "count", format: "int" },
  { key: "sell_amt_wan", label: "卖出资金(万元)", unit: "万元", format: "float2" },
  { key: "sell_times", label: "卖出次数", unit: "count", format: "int" },
];

const SEAT_RETURN_COLUMNS: FeatureColumn[] = [
  { key: "cycle", label: "统计周期", unit: "text", format: "text" },
  { key: "abbr", label: "营业部简称", unit: "text", format: "text" },
  { key: "full_name", label: "营业部全称", unit: "text", format: "text" },
];
for (const d of ["1", "2", "3", "5", "10"] as const) {
  SEAT_RETURN_COLUMNS.push(
    { key: `avg_increase_${d}d_pct`, label: `上榜后${d}日平均涨幅(%)`, unit: "percent", format: "signed" },
    { key: `rise_prob_${d}d_pct`, label: `${d}日上涨概率(%)`, unit: "percent", format: "float2" },
    { key: `sample_${d}d`, label: `${d}日样本数`, unit: "count", format: "int" },
  );
}

const asItems = (data?: Record<string, unknown>): Record<string, unknown>[] =>
  Array.isArray((data as { items?: unknown })?.items)
    ? ((data as { items: Record<string, unknown>[] }).items)
    : [];

function Section({
  title,
  accent,
  data,
  rawMd,
  columns,
  emptyText,
}: {
  title: string;
  accent: string;
  data?: Record<string, unknown>;
  rawMd?: string;
  columns: FeatureColumn[];
  emptyText: string;
}) {
  const items = asItems(data);
  return (
    <div className="flex-1 min-h-0 flex flex-col">
      <div className="text-[12px] text-[#D1D4DC] font-medium px-3 pt-2 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full" style={{ backgroundColor: accent }} />
        {title}
        {items.length > 0 && (
          <span className="text-[10px] text-[#787B86] font-normal">
            共 {items.length} 条
          </span>
        )}
      </div>
      <FeatureDataTable
        columns={columns}
        data={data}
        rawMd={rawMd ?? ""}
        kind={items.length ? "table" : "raw"}
        emptyText={emptyText}
      />
    </div>
  );
}

interface Props {
  daily?: Record<string, unknown>;
  dailyRawMd?: string;
  statistic?: Record<string, unknown>;
  statisticRawMd?: string;
  seatReturn?: Record<string, unknown>;
  seatReturnRawMd?: string;
  cycle: LhbSeatCycle;
  onCycleChange: (c: LhbSeatCycle) => void;
}

export default function LhbSeatPanel({
  daily,
  dailyRawMd,
  statistic,
  statisticRawMd,
  seatReturn,
  seatReturnRawMd,
  cycle,
  onCycleChange,
}: Props) {
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2 flex-wrap">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#7E57C2]" />
          营业部统计
        </div>
        <div className="flex items-center gap-1">
          {LHB_SEAT_CYCLES.map((o) => (
            <button
              key={o.cycle}
              onClick={() => onCycleChange(o.cycle)}
              className={
                "px-2 py-0.5 text-[11px] rounded transition-colors " +
                (cycle === o.cycle
                  ? "bg-[#7E57C2] text-white"
                  : "text-text-muted hover:text-text-primary")
              }
            >
              {o.name}
            </button>
          ))}
          <span className="text-[10px] text-[#787B86]">（作用于上榜统计 / 回报排行）</span>
        </div>
      </div>
      <div className="flex-1 min-h-0 flex flex-col divide-y divide-[#1E222D]">
        <Section
          title="每日活跃营业部（万元，按净额降序）"
          accent="#7E57C2"
          data={daily}
          rawMd={dailyRawMd}
          columns={SEAT_DAILY_COLUMNS}
          emptyText="暂无每日活跃营业部数据"
        />
        <Section
          title="营业部上榜统计（万元）"
          accent="#FF9800"
          data={statistic}
          rawMd={statisticRawMd}
          columns={SEAT_STAT_COLUMNS}
          emptyText="暂无营业部上榜统计数据"
        />
        <Section
          title="营业部回报排行（上榜后表现，%）"
          accent="#2962FF"
          data={seatReturn}
          rawMd={seatReturnRawMd}
          columns={SEAT_RETURN_COLUMNS}
          emptyText="暂无营业部回报排行数据"
        />
      </div>
    </div>
  );
}
