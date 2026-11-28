/**
 * EarningsReportPanel — 业绩报表面板（Phase 17.04）。
 *
 * 数据来自东财 RPT_LICO_FN_CPD（实际披露业绩，每报告期一行，按报告期降序；
 * 金额亿元、EPS/BPS 元、同比/ROE/毛利率为百分数）。
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  loading?: boolean;
  ticker?: string;
}

const COLUMNS: FeatureColumn[] = [
  { key: "report_date", label: "报告期", unit: "date", format: "date" },
  { key: "revenue_yi", label: "营收(亿)", unit: "亿元", format: "float2" },
  { key: "revenue_yoy_pct", label: "营收同比", unit: "percent", format: "float2" },
  { key: "net_profit_yi", label: "净利(亿)", unit: "亿元", format: "float2" },
  { key: "profit_yoy_pct", label: "净利同比", unit: "percent", format: "float2" },
  { key: "eps", label: "EPS", unit: "元", format: "float2" },
  { key: "bps", label: "BPS", unit: "元", format: "float2" },
  { key: "roe_pct", label: "ROE", unit: "percent", format: "float2" },
  { key: "gross_margin_pct", label: "毛利率", unit: "percent", format: "float2" },
  { key: "dividend_plan", label: "分配预案", unit: "text", format: "text" },
  { key: "notice_date", label: "公告日", unit: "date", format: "date" },
];

export default function EarningsReportPanel({ data, rawMd = "", loading = false, ticker }: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#F06292]" />
        业绩报表
        {items.length ? (
          <span className="text-[10px] text-text-muted font-normal">共 {items.length} 期</span>
        ) : null}
        {ticker ? <span className="text-[10px] text-text-muted font-normal">{ticker}</span> : null}
      </div>
      <FeatureDataTable
        columns={COLUMNS}
        data={data ?? undefined}
        kind={items.length ? "table" : "raw"}
        rawMd={rawMd}
        loading={loading}
        emptyText="暂无业绩报表数据"
      />
    </div>
  );
}
