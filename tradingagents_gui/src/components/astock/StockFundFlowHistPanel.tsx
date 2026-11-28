/**
 * StockFundFlowHistPanel — 个股资金流历史面板（Phase 17.29）。
 *
 * 数据来自东财 push2his `fflow/daykline`（`stock_fund_flow_hist`，逐日
 * 主力/超大单/大单/中单/小单 净流入与净占比时序，金额已归一亿元）。
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  loading?: boolean;
}

const COLUMNS: FeatureColumn[] = [
  { key: "date", label: "日期", unit: "date", format: "date" },
  { key: "close", label: "收盘价", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅", unit: "percent", format: "float2" },
  { key: "main_net_yi", label: "主力净流入(亿)", unit: "亿元", format: "float2" },
  { key: "main_pct", label: "主力净占比", unit: "percent", format: "float2" },
  { key: "super_net_yi", label: "超大单(亿)", unit: "亿元", format: "float2" },
  { key: "super_pct", label: "超大单占比", unit: "percent", format: "float2" },
  { key: "big_net_yi", label: "大单(亿)", unit: "亿元", format: "float2" },
  { key: "big_pct", label: "大单占比", unit: "percent", format: "float2" },
  { key: "mid_net_yi", label: "中单(亿)", unit: "亿元", format: "float2" },
  { key: "mid_pct", label: "中单占比", unit: "percent", format: "float2" },
  { key: "small_net_yi", label: "小单(亿)", unit: "亿元", format: "float2" },
  { key: "small_pct", label: "小单占比", unit: "percent", format: "float2" },
];

export default function StockFundFlowHistPanel({
  data,
  rawMd = "",
  loading = false,
}: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  const total = (data?.total as number | undefined) ?? items.length;

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#FF6D00]" />
          资金流历史（东财 push2his，主力=大单+超大单，金额亿元）
          {total > 0 ? (
            <span className="text-[10px] text-text-muted font-normal">共 {total} 日</span>
          ) : null}
        </div>
      </div>
      <div className="flex-1 min-h-0">
        <FeatureDataTable
          columns={COLUMNS}
          data={data ?? undefined}
          kind={items.length ? "table" : "raw"}
          rawMd={rawMd}
          loading={loading}
          emptyText="暂无资金流历史数据"
        />
      </div>
    </div>
  );
}
