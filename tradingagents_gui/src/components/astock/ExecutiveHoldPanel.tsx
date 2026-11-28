/**
 * ExecutiveHoldPanel — 高管持股变动面板（Phase 15.02）。
 *
 * 数据来自东财 RPT_EXECUTIVE_HOLD_DETAILS（董监高及亲属持股变动，按变动日降序）；
 * 股数为万股、金额为万元、变动比例为百分数。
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
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "change_date", label: "变动日期", unit: "date", format: "date" },
  { key: "person_name", label: "姓名", unit: "text", format: "text" },
  { key: "position_name", label: "职务", unit: "text", format: "text" },
  { key: "relation", label: "关系", unit: "text", format: "text" },
  { key: "change_shares_wan", label: "变动股数(万股)", unit: "万股", format: "float2" },
  { key: "avg_price", label: "均价(元)", unit: "元", format: "float2" },
  { key: "change_amount_wan", label: "变动金额(万元)", unit: "万元", format: "float2" },
  { key: "change_ratio_pct", label: "变动比例", unit: "percent", format: "float2" },
  { key: "hold_after_wan", label: "变动后持股(万股)", unit: "万股", format: "float2" },
  { key: "change_reason", label: "变动原因", unit: "text", format: "text" },
];

export default function ExecutiveHoldPanel({ data, rawMd = "", loading = false, ticker }: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#FFA726]" />
        高管持股
        {items.length ? (
          <span className="text-[10px] text-text-muted font-normal">共 {items.length} 条</span>
        ) : null}
        {ticker ? <span className="text-[10px] text-text-muted font-normal">{ticker}</span> : null}
      </div>
      <FeatureDataTable
        columns={COLUMNS}
        data={data ?? undefined}
        kind={items.length ? "table" : "raw"}
        rawMd={rawMd}
        loading={loading}
        emptyText="暂无高管持股变动记录"
      />
    </div>
  );
}
