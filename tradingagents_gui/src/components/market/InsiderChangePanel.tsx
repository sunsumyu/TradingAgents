/**
 * InsiderChangePanel — 重要股东增减持面板（Phase 15.03 收口）。
 *
 * 数据来自交易所 SSE/SZSE/BSE 汇总（akshare stock_share_hold_change_*，
 * 经 `get_insider_change_chart` 输出），按公告日期降序；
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
  { key: "notice_date", label: "公告日期", unit: "date", format: "date" },
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "person", label: "变动人", unit: "text", format: "text" },
  { key: "position", label: "职务", unit: "text", format: "text" },
  { key: "direction", label: "变动方向", unit: "text", format: "text" },
  { key: "change_shares", label: "变动股数(万股)", unit: "万股", format: "float2" },
  { key: "avg_price", label: "成交均价(元)", unit: "元", format: "float2" },
  { key: "hold_after", label: "变动后持股(万股)", unit: "万股", format: "float2" },
  { key: "reason", label: "变动原因", unit: "text", format: "text" },
];

export default function InsiderChangePanel({ data, rawMd = "", loading = false }: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#EF5350]" />
        重要股东增减持（沪深北交易所）
        {items.length ? (
          <span className="text-[10px] text-text-muted font-normal">共 {items.length} 条</span>
        ) : null}
      </div>
      <FeatureDataTable
        columns={COLUMNS}
        data={data ?? undefined}
        kind={items.length ? "table" : "raw"}
        rawMd={rawMd}
        loading={loading}
        emptyText="暂无增减持记录"
      />
    </div>
  );
}
