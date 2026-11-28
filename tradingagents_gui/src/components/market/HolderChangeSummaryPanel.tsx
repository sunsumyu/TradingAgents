/**
 * HolderChangeSummaryPanel — 股东/高管增减持「市场概况」面板（Phase 17.36）。
 *
 * 数据来自东财数据中心 gdggcg 域 RPTA_WEB_GDSCTJ（股东）/ RPTA_WEB_GGSCTJ（高管）
 * 市场概况汇总时序：全市场增持/减持金额·股数·次数按 日/月/季 粒度，
 * 恒等式 净变动 = 增持 − 减持（金额与股数双口径成立）。
 * 金额已归一万元、股数归一万股；沪深300 收盘/涨跌幅为配套行情。
 * 经 FeatureDataTable 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

export type HolderChangeKind = "shareholder" | "executive";
export type HolderChangePeriod = "day" | "month" | "quarter";

export const HOLDER_CHANGE_KINDS: { key: HolderChangeKind; label: string }[] = [
  { key: "shareholder", label: "股东增减持" },
  { key: "executive", label: "高管持股" },
];

export const HOLDER_CHANGE_PERIODS: { key: HolderChangePeriod; label: string }[] = [
  { key: "day", label: "日" },
  { key: "month", label: "月" },
  { key: "quarter", label: "季" },
];

const COLUMNS: FeatureColumn[] = [
  { key: "date", label: "日期", unit: "date", format: "date" },
  { key: "increase_amt_wan", label: "增持金额(万元)", unit: "万元", format: "float2" },
  { key: "increase_times", label: "增持次数", unit: "count", format: "int" },
  { key: "decrease_amt_wan", label: "减持金额(万元)", unit: "万元", format: "float2" },
  { key: "decrease_times", label: "减持次数", unit: "count", format: "int" },
  { key: "net_amt_wan", label: "净变动金额(万元)", unit: "万元", format: "signed" },
  { key: "increase_shares_wan", label: "增持股数(万股)", unit: "万股", format: "float2" },
  { key: "decrease_shares_wan", label: "减持股数(万股)", unit: "万股", format: "float2" },
  { key: "net_shares_wan", label: "净变动股数(万股)", unit: "万股", format: "signed" },
  { key: "hs300_close", label: "沪深300收盘", unit: "count", format: "float2" },
  { key: "hs300_chg_pct", label: "沪深300涨跌幅(%)", unit: "percent", format: "float2" },
];

interface Props {
  data?: Record<string, unknown>;
  rawMd?: string;
  kind: HolderChangeKind;
  period: HolderChangePeriod;
  onKindChange: (k: HolderChangeKind) => void;
  onPeriodChange: (p: HolderChangePeriod) => void;
}

export default function HolderChangeSummaryPanel({
  data,
  rawMd,
  kind,
  period,
  onKindChange,
  onPeriodChange,
}: Props) {
  const items = Array.isArray((data as { items?: unknown })?.items)
    ? ((data as { items: Record<string, unknown>[] }).items)
    : [];
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2 flex-wrap">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#E91E63]" />
          市场概况
        </div>
        <div className="flex items-center gap-1">
          {HOLDER_CHANGE_KINDS.map((o) => (
            <button
              key={o.key}
              onClick={() => onKindChange(o.key)}
              className={
                "px-2 py-0.5 text-[11px] rounded transition-colors " +
                (kind === o.key
                  ? "bg-[#E91E63] text-white"
                  : "text-text-muted hover:text-text-primary")
              }
            >
              {o.label}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-1">
          {HOLDER_CHANGE_PERIODS.map((o) => (
            <button
              key={o.key}
              onClick={() => onPeriodChange(o.key)}
              className={
                "px-2 py-0.5 text-[11px] rounded transition-colors " +
                (period === o.key
                  ? "bg-[#E91E63]/80 text-white"
                  : "text-text-muted hover:text-text-primary")
              }
            >
              {o.label}
            </button>
          ))}
        </div>
      </div>
      <FeatureDataTable
        columns={COLUMNS}
        data={data}
        rawMd={rawMd ?? ""}
        kind={items.length ? "table" : "raw"}
        emptyText="暂无增减持市场概况数据"
      />
    </div>
  );
}
