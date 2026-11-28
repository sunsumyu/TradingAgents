/**
 * DisclosurePanel — 财报预约披露面板（Phase 16.02）。
 *
 * 数据来自东财 RPT_PUBLIC_BS_APPOIN（个股全部报告期的预约/实际披露史，
 * 按报告期降序，含未来预约期与准点率所需字段）；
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
  { key: "report_type", label: "报告类型", unit: "text", format: "text" },
  { key: "report_date", label: "报告期", unit: "date", format: "date" },
  { key: "first_appoint_date", label: "首次预约", unit: "date", format: "date" },
  { key: "appoint_date", label: "最新预约", unit: "date", format: "date" },
  { key: "actual_date", label: "实际披露日", unit: "date", format: "date" },
  { key: "residual_days", label: "剩余天数", unit: "count", format: "int" },
  { key: "state", label: "状态", unit: "text", format: "text" },
];

export default function DisclosurePanel({ data, rawMd = "", loading = false, ticker }: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#26C6DA]" />
        财报预约披露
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
        emptyText="暂无预约披露记录"
      />
    </div>
  );
}
