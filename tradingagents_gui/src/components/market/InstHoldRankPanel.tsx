/**
 * InstHoldRankPanel — 机构持仓股面板（Phase 17.15）。
 *
 * 数据来自东财数据中心 zlsj 域（主力数据·机构持仓股，单视图 + 机构类型选择）：
 *   RPT_MAIN_ORGHOLD — 每股票 × 每机构类型 × 每报告期一行，
 *   机构类型：基金 / QFII / 社保 / 券商 / 保险 / 信托。
 *
 * 后端已把持股数归一为**万股**、市值归一为**亿元**；
 * 占流通股比 / 占总股本比 / 变动比例**已是百分数**。
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

export type InstHoldOrgType =
  | "fund"
  | "qfii"
  | "social"
  | "broker"
  | "insurance"
  | "trust";

export const INST_HOLD_ORG_TYPES: { type: InstHoldOrgType; name: string }[] = [
  { type: "fund", name: "基金" },
  { type: "qfii", name: "QFII" },
  { type: "social", name: "社保" },
  { type: "broker", name: "券商" },
  { type: "insurance", name: "保险" },
  { type: "trust", name: "信托" },
];

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  orgType: InstHoldOrgType;
  onOrgTypeChange: (t: InstHoldOrgType) => void;
  loading?: boolean;
}

const COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "org_count", label: "持仓机构数(家)", unit: "count", format: "int" },
  { key: "shares", label: "持股总数(万股)", unit: "万股", format: "float2" },
  { key: "hold_value", label: "持股市值(亿元)", unit: "亿元", format: "float2" },
  { key: "free_ratio_pct", label: "占流通股比", unit: "percent", format: "float2" },
  { key: "total_ratio_pct", label: "占总股本比", unit: "percent", format: "float2" },
  { key: "hold_change", label: "持股变化", unit: "text", format: "text" },
  { key: "change_shares", label: "变动数量(万股)", unit: "万股", format: "float2" },
  { key: "change_ratio_pct", label: "变动比例", unit: "percent", format: "float2" },
];

export default function InstHoldRankPanel({
  data,
  rawMd = "",
  orgType,
  onOrgTypeChange,
  loading = false,
}: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  const scope = (data?.scope as string | undefined) ?? "";
  const tradeDate = (data?.trade_date as string | undefined) ?? "";
  const total = (data?.total as number | undefined) ?? items.length;

  const metaBits = [scope, tradeDate].filter(Boolean);

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2 flex-wrap">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#FF6D00]" />
          机构持仓股
          {metaBits.length ? (
            <span className="text-[10px] text-text-muted font-normal">
              {metaBits.join(" · ")}
              {total > 0 ? ` · 共 ${total} 条` : ""}
            </span>
          ) : null}
        </div>
        <div className="flex gap-1 flex-wrap">
          {INST_HOLD_ORG_TYPES.map((opt) => (
            <button
              key={opt.type}
              onClick={() => onOrgTypeChange(opt.type)}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                orgType === opt.type
                  ? "bg-bg-hover text-text-primary"
                  : "text-text-secondary hover:text-text-primary"
              }`}
            >
              {opt.name}
            </button>
          ))}
        </div>
      </div>
      <div className="flex-1 min-h-0">
        <FeatureDataTable
          columns={COLUMNS}
          data={data ?? undefined}
          kind={items.length ? "table" : "raw"}
          rawMd={rawMd}
          loading={loading}
          emptyText="暂无机构持仓股数据"
        />
      </div>
    </div>
  );
}
