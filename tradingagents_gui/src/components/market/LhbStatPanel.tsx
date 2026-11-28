/**
 * LhbStatPanel — 龙虎榜「机构与个股统计」面板（Phase 17.31）。
 *
 * 数据来自东财数据中心 lhb 域三张报表：
 *   RPT_ORGANIZATION_TRADE_DETAILSNEW — 机构买卖每日统计（按上榜日，当日全量）
 *   RPT_ORGANIZATION_SEATNEW          — 机构席位追踪（统计周期 01/02/03/04）
 *   RPT_BILLBOARD_TRADEALLNEW         — 个股上榜统计（统计周期 01/02/03/04）
 *
 * 金额已由后端归一为**万元**（源字段元 × zoom:-4）；占比/涨跌幅已是百分数。
 * 经 FeatureDataTable 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

export type LhbCycle = "01" | "02" | "03" | "04";

export const LHB_CYCLES: { cycle: LhbCycle; name: string }[] = [
  { cycle: "01", name: "近一月" },
  { cycle: "02", name: "近三月" },
  { cycle: "03", name: "近六月" },
  { cycle: "04", name: "近一年" },
];

const ORG_DAILY_COLUMNS: FeatureColumn[] = [
  { key: "date", label: "上榜日期", unit: "date", format: "date" },
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "close", label: "收盘价(元)", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅(%)", unit: "percent", format: "float2" },
  { key: "buy_orgs", label: "买方机构数", unit: "count", format: "int" },
  { key: "sell_orgs", label: "卖方机构数", unit: "count", format: "int" },
  { key: "buy_amt_wan", label: "机构买入总额(万元)", unit: "万元", format: "float2" },
  { key: "sell_amt_wan", label: "机构卖出总额(万元)", unit: "万元", format: "float2" },
  { key: "net_buy_wan", label: "机构买入净额(万元)", unit: "万元", format: "signed" },
  { key: "accum_amt_wan", label: "市场总成交额(万元)", unit: "万元", format: "float2" },
  { key: "ratio_pct", label: "净买额占比(%)", unit: "percent", format: "float2" },
  { key: "turnover_pct", label: "换手率(%)", unit: "percent", format: "float2" },
  { key: "freecap_yi", label: "流通市值(亿)", unit: "亿元", format: "float2" },
  { key: "reason", label: "上榜原因", unit: "text", format: "text" },
];

const ORG_SEAT_COLUMNS: FeatureColumn[] = [
  { key: "cycle", label: "统计周期", unit: "text", format: "text" },
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "board", label: "所属板块", unit: "text", format: "text" },
  { key: "close", label: "收盘价(元)", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅(%)", unit: "percent", format: "float2" },
  { key: "amount_wan", label: "成交金额(万元)", unit: "万元", format: "float2" },
  { key: "onlist_times", label: "上榜次数", unit: "count", format: "int" },
  { key: "buy_amt_wan", label: "买入额(万元)", unit: "万元", format: "float2" },
  { key: "buy_times", label: "买入次数", unit: "count", format: "int" },
  { key: "sell_amt_wan", label: "卖出额(万元)", unit: "万元", format: "float2" },
  { key: "sell_times", label: "卖出次数", unit: "count", format: "int" },
  { key: "net_buy_wan", label: "净买额(万元)", unit: "万元", format: "signed" },
  { key: "m1_pct", label: "近1月(%)", unit: "percent", format: "float2" },
  { key: "m3_pct", label: "近3月(%)", unit: "percent", format: "float2" },
  { key: "m6_pct", label: "近6月(%)", unit: "percent", format: "float2" },
  { key: "y1_pct", label: "近1年(%)", unit: "percent", format: "float2" },
];

const STOCK_STAT_COLUMNS: FeatureColumn[] = [
  { key: "cycle", label: "统计周期", unit: "text", format: "text" },
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "last_date", label: "最近上榜日", unit: "date", format: "date" },
  { key: "close", label: "收盘价(元)", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅(%)", unit: "percent", format: "float2" },
  { key: "onlist_times", label: "上榜次数", unit: "count", format: "int" },
  { key: "buy_amt_wan", label: "龙虎榜买入额(万元)", unit: "万元", format: "float2" },
  { key: "sell_amt_wan", label: "龙虎榜卖出额(万元)", unit: "万元", format: "float2" },
  { key: "net_buy_wan", label: "龙虎榜净买额(万元)", unit: "万元", format: "signed" },
  { key: "deal_amt_wan", label: "龙虎榜总成交额(万元)", unit: "万元", format: "float2" },
  { key: "org_buy_times", label: "买方机构次数", unit: "count", format: "int" },
  { key: "org_sell_times", label: "卖方机构次数", unit: "count", format: "int" },
  { key: "org_net_buy_wan", label: "机构买入净额(万元)", unit: "万元", format: "signed" },
  { key: "org_buy_amt_wan", label: "机构买入总额(万元)", unit: "万元", format: "float2" },
  { key: "org_sell_amt_wan", label: "机构卖出总额(万元)", unit: "万元", format: "float2" },
  { key: "m1_pct", label: "近1月(%)", unit: "percent", format: "float2" },
  { key: "m3_pct", label: "近3月(%)", unit: "percent", format: "float2" },
  { key: "m6_pct", label: "近6月(%)", unit: "percent", format: "float2" },
  { key: "y1_pct", label: "近1年(%)", unit: "percent", format: "float2" },
];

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
  seat?: Record<string, unknown>;
  seatRawMd?: string;
  stockStat?: Record<string, unknown>;
  stockStatRawMd?: string;
  cycle: LhbCycle;
  onCycleChange: (c: LhbCycle) => void;
}

export default function LhbStatPanel({
  daily,
  dailyRawMd,
  seat,
  seatRawMd,
  stockStat,
  stockStatRawMd,
  cycle,
  onCycleChange,
}: Props) {
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2 flex-wrap">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#E91E63]" />
          龙虎榜统计
        </div>
        <div className="flex items-center gap-1">
          {LHB_CYCLES.map((o) => (
            <button
              key={o.cycle}
              onClick={() => onCycleChange(o.cycle)}
              className={
                "px-2 py-0.5 text-[11px] rounded transition-colors " +
                (cycle === o.cycle
                  ? "bg-[#E91E63] text-white"
                  : "text-text-muted hover:text-text-primary")
              }
            >
              {o.name}
            </button>
          ))}
          <span className="text-[10px] text-[#787B86]">（作用于席位追踪 / 上榜统计）</span>
        </div>
      </div>
      <div className="flex-1 min-h-0 flex flex-col divide-y divide-[#1E222D]">
        <Section
          title="机构买卖每日统计（万元）"
          accent="#E91E63"
          data={daily}
          rawMd={dailyRawMd}
          columns={ORG_DAILY_COLUMNS}
          emptyText="暂无机构买卖统计数据"
        />
        <Section
          title="机构席位追踪（万元）"
          accent="#FF9800"
          data={seat}
          rawMd={seatRawMd}
          columns={ORG_SEAT_COLUMNS}
          emptyText="暂无机构席位追踪数据"
        />
        <Section
          title="个股上榜统计（万元）"
          accent="#2962FF"
          data={stockStat}
          rawMd={stockStatRawMd}
          columns={STOCK_STAT_COLUMNS}
          emptyText="暂无个股上榜统计数据"
        />
      </div>
    </div>
  );
}
