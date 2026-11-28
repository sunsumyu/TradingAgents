/**
 * SuspendResumePanel — 停复牌信息面板（Phase 17.01）。
 *
 * 数据来自东财 RPT_CUSTOM_SUSPEND_DATA_INTERFACE（指定交易日的沪深北停复牌明细，
 * 含当日新停牌与该日复牌记录；市场-日期型，不支持个股过滤）；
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
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "market", label: "市场", unit: "text", format: "text" },
  { key: "suspend_date", label: "停牌日", unit: "date", format: "date" },
  { key: "suspend_start", label: "停牌开始", unit: "text", format: "text" },
  { key: "resume_time", label: "复牌时间", unit: "text", format: "text" },
  { key: "expire", label: "停牌期限", unit: "text", format: "text" },
  { key: "reason", label: "停牌原因", unit: "text", format: "text" },
  { key: "predict_resume_date", label: "预计复牌日", unit: "date", format: "date" },
];

export default function SuspendResumePanel({ data, rawMd = "", loading = false }: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  const reportDate = (data?.report_date as string | undefined) ?? "";
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#EF6C00]" />
        停复牌信息
        {reportDate ? (
          <span className="text-[10px] text-text-muted font-normal">{reportDate}</span>
        ) : null}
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
        emptyText="该交易日无停复牌记录"
      />
    </div>
  );
}
