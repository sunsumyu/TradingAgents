/**
 * ReferenceChangesPanel — 备查资料结构化表（公司更名 / ST 变更，Phase 13 批次 8）。
 *
 * 后端 `company_name_changes`（深交所-简称变更真源）与 `st_changes`
 * （由简称变更派生）均已结构化输出 `{ items, total }`；此前仅按 raw markdown
 * 渲染。本面板声明列定义，交给共享 `FeatureDataTable`（排序 / 分页 /
 * `kind=raw` markdown 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  title: string;
  accent: string;
  columns: FeatureColumn[];
  data?: Record<string, unknown> | null;
  rawMd?: string;
  total?: number;
}

export default function ReferenceChangesPanel({
  title,
  accent,
  columns,
  data,
  rawMd = "",
  total,
}: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  const count = items.length || total || 0;
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full" style={{ backgroundColor: accent }} />
        {title}
        {count ? <span className="text-[10px] text-text-muted font-normal">共 {count} 条</span> : null}
      </div>
      <FeatureDataTable
        columns={columns}
        data={data ?? undefined}
        kind={items.length ? "table" : "raw"}
        rawMd={rawMd}
        emptyText="暂无记录"
      />
    </div>
  );
}
