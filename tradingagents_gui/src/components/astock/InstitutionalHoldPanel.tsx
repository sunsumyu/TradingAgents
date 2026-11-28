/**
 * InstitutionalHoldPanel — 机构持股面板.
 *
 * Sample consumer of GenericDataTable (ticket 05): the backend
 * `institutional_hold` parser (ticket 06) returns `{ items, total }`, so this
 * panel only declares its columns and hands the rows over — no bespoke table
 * code. `kind: "raw"` / missing items degrade to markdown via the shared
 * component (with the "未结构化" badge).
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  data?: Record<string, unknown>;
  rawMd: string;
}

const COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "名称", unit: "text", format: "text" },
  { key: "holder", label: "股东名称", unit: "text", format: "text" },
  { key: "holder_type", label: "股东类型", unit: "text", format: "text" },
  { key: "shares", label: "持股数量", unit: "股", format: "int" },
  { key: "shares_change", label: "数量变化", unit: "股", format: "signed" },
  { key: "change_pct", label: "变化比例", unit: "percent", format: "float2" },
  { key: "change_dir", label: "变动", unit: "text", format: "text" },
  { key: "float_value", label: "流通市值", unit: "元", format: "int" },
];

export default function InstitutionalHoldPanel({ data, rawMd }: Props) {
  if (!rawMd && !data) {
    return (
      <div className="flex items-center justify-center h-full text-text-muted text-xs">
        暂无机构持股数据
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#E040FB]" />
        机构持股
      </div>
      <FeatureDataTable
        columns={COLUMNS}
        data={data}
        rawMd={rawMd}
        emptyText="暂无机构持股数据"
      />
    </div>
  );
}
