/**
 * LendingPanel — 转融通面板（Phase 16.04）。
 *
 * 两个子页签，数据来自中证金融（经东财 datacenter，均实测核实）：
 *   - 月度统计（lending_monthly）：转融资成交/偿还/余额、转融券余额、
 *     保证金比例、上证指数（按月份降序）
 *   - 费率（lending_rate）：转融资费率曲线 3/7/14/28/182 天（按交易日降序）
 *
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { useState } from "react";
import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  monthly?: Record<string, unknown> | null;
  rate?: Record<string, unknown> | null;
  detail?: Record<string, unknown> | null;
  monthlyRawMd?: string;
  rateRawMd?: string;
  detailRawMd?: string;
  loading?: boolean;
}

const MONTHLY_COLUMNS: FeatureColumn[] = [
  { key: "month", label: "月份", unit: "text", format: "text" },
  { key: "fin_trade_yi", label: "转融资成交(亿)", unit: "亿元", format: "float2" },
  { key: "fin_return_yi", label: "转融资偿还(亿)", unit: "亿元", format: "float2" },
  { key: "fin_balance_yi", label: "转融资余额(亿)", unit: "亿元", format: "float2" },
  { key: "sl_balance_yi", label: "转融券余额(亿)", unit: "亿元", format: "float2" },
  { key: "deposit_yi", label: "总保证金(亿)", unit: "亿元", format: "float2" },
  { key: "avg_deposit_ratio_pct", label: "平均保证金比例", unit: "percent", format: "float2" },
  { key: "low_deposit_ratio_pct", label: "最低保证金比例", unit: "percent", format: "float2" },
  { key: "sh_index", label: "上证指数", unit: "ratio", format: "float2" },
];

const RATE_COLUMNS: FeatureColumn[] = [
  { key: "trade_date", label: "日期", unit: "date", format: "date" },
  { key: "rate3_pct", label: "3天", unit: "percent", format: "float2" },
  { key: "rate7_pct", label: "7天", unit: "percent", format: "float2" },
  { key: "rate14_pct", label: "14天", unit: "percent", format: "float2" },
  { key: "rate28_pct", label: "28天", unit: "percent", format: "float2" },
  { key: "rate182_pct", label: "182天", unit: "percent", format: "float2" },
];

const DETAIL_COLUMNS: FeatureColumn[] = [
  { key: "trade_date", label: "交易日期", unit: "date", format: "date" },
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "close_price", label: "收盘价(元)", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅", unit: "percent", format: "float2" },
  { key: "beg_balance_wan", label: "期初出借(万股)", unit: "万股", format: "float2" },
  { key: "end_balance_wan", label: "期末出借(万股)", unit: "万股", format: "float2" },
  { key: "balance_wan", label: "出借余额(万股)", unit: "万股", format: "float2" },
];

type SubTab = "monthly" | "rate" | "detail";

export default function LendingPanel({
  monthly,
  rate,
  detail,
  monthlyRawMd = "",
  rateRawMd = "",
  detailRawMd = "",
  loading = false,
}: Props) {
  const [subTab, setSubTab] = useState<SubTab>("monthly");

  const conf: Record<
    SubTab,
    { data?: Record<string, unknown> | null; rawMd: string; cols: FeatureColumn[]; empty: string }
  > = {
    monthly: { data: monthly, rawMd: monthlyRawMd, cols: MONTHLY_COLUMNS, empty: "暂无转融通月度数据" },
    rate: { data: rate, rawMd: rateRawMd, cols: RATE_COLUMNS, empty: "暂无转融资费率数据" },
    detail: { data: detail, rawMd: detailRawMd, cols: DETAIL_COLUMNS, empty: "暂无出借明细数据" },
  };
  const c = conf[subTab];
  const items = (c.data?.items as unknown[] | undefined) ?? [];

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#5C6BC0]" />
          转融通（中证金融）
        </div>
        <div className="flex gap-1">
          {(
            [
              ["monthly", "月度统计"],
              ["rate", "转融资费率"],
              ["detail", "出借明细"],
            ] as [SubTab, string][]
          ).map(([key, label]) => (
            <button
              key={key}
              onClick={() => setSubTab(key)}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                subTab === key
                  ? "bg-bg-hover text-text-primary"
                  : "text-text-secondary hover:text-text-primary"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <div className="flex-1 min-h-0">
        <FeatureDataTable
          columns={c.cols}
          data={c.data ?? undefined}
          kind={items.length ? "table" : "raw"}
          rawMd={c.rawMd}
          loading={loading}
          emptyText={c.empty}
        />
      </div>
    </div>
  );
}
