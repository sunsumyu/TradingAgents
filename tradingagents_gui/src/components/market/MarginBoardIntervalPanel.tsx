/**
 * MarginBoardIntervalPanel — 融资融券「板块区间明细」面板（Phase 17.35）。
 *
 * 数据来自东财数据中心 rzrq 域 RPTA_WEB_BKQJYMXN（板块区间交易明细）：
 * 3日/5日/10日 区间 × 行业/概念/地域 板块体系（与 margin_industry 当日口径互补）。
 * 金额已由后端保持**元**（与 margin_detail/margin_industry 同口径）；占比已是百分数。
 * 经 FeatureDataTable 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

export type MarginIntervalType = "3日" | "5日" | "10日";
export type MarginBoardType = "行业" | "概念" | "地域";

export const MARGIN_INTERVALS: MarginIntervalType[] = ["3日", "5日", "10日"];
export const MARGIN_BOARD_TYPES: MarginBoardType[] = ["行业", "概念", "地域"];

const COLUMNS: FeatureColumn[] = [
  { key: "board", label: "板块名称", unit: "text", format: "text" },
  { key: "fin_balance", label: "融资余额(元)", unit: "元", format: "float2" },
  { key: "fin_ratio_pct", label: "融资余额占比(%)", unit: "percent", format: "float2" },
  { key: "fin_buy", label: "区间融资买入(元)", unit: "元", format: "float2" },
  { key: "fin_repay", label: "区间融资偿还(元)", unit: "元", format: "float2" },
  { key: "fin_netbuy", label: "区间融资净买入(元)", unit: "元", format: "signed" },
  { key: "margin_balance", label: "两融余额(元)", unit: "元", format: "float2" },
  { key: "loan_balance", label: "融券余额(元)", unit: "元", format: "float2" },
  { key: "loan_vol", label: "融券余量(股)", unit: "股", format: "int" },
  { key: "loan_netsell", label: "区间融券净卖出(元)", unit: "元", format: "signed" },
];

interface Props {
  data?: Record<string, unknown>;
  rawMd?: string;
  intervalType: MarginIntervalType;
  boardType: MarginBoardType;
  onIntervalChange: (v: MarginIntervalType) => void;
  onBoardTypeChange: (v: MarginBoardType) => void;
}

export default function MarginBoardIntervalPanel({
  data,
  rawMd,
  intervalType,
  boardType,
  onIntervalChange,
  onBoardTypeChange,
}: Props) {
  const items = Array.isArray((data as { items?: unknown })?.items)
    ? ((data as { items: Record<string, unknown>[] }).items)
    : [];
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2 flex-wrap">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#00BCD4]" />
          板块区间明细
        </div>
        <div className="flex items-center gap-1">
          {MARGIN_INTERVALS.map((v) => (
            <button
              key={v}
              onClick={() => onIntervalChange(v)}
              className={
                "px-2 py-0.5 text-[11px] rounded transition-colors " +
                (intervalType === v
                  ? "bg-[#00BCD4] text-white"
                  : "text-text-muted hover:text-text-primary")
              }
            >
              {v}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-1">
          {MARGIN_BOARD_TYPES.map((v) => (
            <button
              key={v}
              onClick={() => onBoardTypeChange(v)}
              className={
                "px-2 py-0.5 text-[11px] rounded transition-colors " +
                (boardType === v
                  ? "bg-[#FF9800] text-white"
                  : "text-text-muted hover:text-text-primary")
              }
            >
              {v}
            </button>
          ))}
        </div>
        {(data as { trade_date?: string } | undefined)?.trade_date && (
          <span className="text-[10px] text-[#787B86]">
            截止 {(data as { trade_date?: string }).trade_date}
          </span>
        )}
      </div>
      <FeatureDataTable
        columns={COLUMNS}
        data={data}
        rawMd={rawMd ?? ""}
        kind={items.length ? "table" : "raw"}
        emptyText="暂无融资融券板块区间数据"
      />
    </div>
  );
}
