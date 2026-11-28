/**
 * MacroOverviewPanel — 宏观总览面板（Phase 15.03 收口）。
 *
 * 数据来自 `macro_overview`（GDP 累计/同比 + CPI 最新读数 + 企业景气指数，
 * 每项取最新报告期），作为宏观 Tab 顶部的速览条；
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
  { key: "metric", label: "指标", unit: "text", format: "text" },
  { key: "value", label: "最新值", unit: "ratio", format: "float2" },
  { key: "period", label: "期间", unit: "text", format: "text" },
];

export default function MacroOverviewPanel({ data, rawMd = "", loading = false }: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#42A5F5]" />
        宏观速览
        {items.length ? (
          <span className="text-[10px] text-text-muted font-normal">共 {items.length} 项</span>
        ) : null}
      </div>
      <div className="flex-1 min-h-0">
        <FeatureDataTable
          columns={COLUMNS}
          data={data ?? undefined}
          kind={items.length ? "table" : "raw"}
          rawMd={rawMd}
          loading={loading}
          emptyText="暂无宏观数据"
        />
      </div>
    </div>
  );
}
