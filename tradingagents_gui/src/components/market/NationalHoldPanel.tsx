/**
 * NationalHoldPanel — 国家队 / 重要机构持股面板（Phase 17.12）。
 *
 * 数据来自东财数据中心 gjdcg 域（四视图，受控选择）：
 *   - 概览 RPT_NATIONAL_LATESTSTATS（合计 + 5 类机构市值/占比）
 *   - 个股明细 RPT_NATIONAL_STATISTICS（报告期，按持股比例降序）
 *   - 行业分布 RPT_NATIONAL_INDUSTRY_STATISTICS（按平均持股比例降序）
 *   - 机构统计 RPT_NATIONAL_ORGHOLD_STATISTICS（按市值变动降序）
 *
 * 后端已把持股数/市值归一为**亿股/亿元**；持股比例/占比**已是百分数**
 * （概览占比源为小数已 ×100）。经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

export type NationalHoldView = "summary" | "stocks" | "industry" | "orgs";

export const NATIONAL_HOLD_VIEW_OPTIONS: { view: NationalHoldView; name: string }[] = [
  { view: "summary", name: "概览" },
  { view: "stocks", name: "个股明细" },
  { view: "industry", name: "行业分布" },
  { view: "orgs", name: "机构统计" },
];

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  view: NationalHoldView;
  onViewChange: (v: NationalHoldView) => void;
  loading?: boolean;
}

const SUMMARY_COLUMNS: FeatureColumn[] = [
  { key: "subject", label: "主体", unit: "text", format: "text" },
  { key: "hold_cap", label: "持股市值(亿元)", unit: "亿元", format: "float2" },
  { key: "cap_ratio_pct", label: "占总市值比例", unit: "percent", format: "float2" },
];

const STOCKS_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "org_num", label: "机构数", unit: "count", format: "int" },
  { key: "shares", label: "持股数(亿股)", unit: "亿股", format: "float2" },
  { key: "hold_cap", label: "持股市值(亿元)", unit: "亿元", format: "float2" },
  { key: "shares_ratio_pct", label: "持股比例", unit: "percent", format: "float2" },
  { key: "shares_change", label: "持股变动(亿股)", unit: "亿股", format: "float2" },
  { key: "cap_change", label: "市值变动(亿元)", unit: "亿元", format: "float2" },
  { key: "ratio_change", label: "比例变动(pp)", unit: "percent", format: "float2" },
];

const INDUSTRY_COLUMNS: FeatureColumn[] = [
  { key: "industry", label: "行业", unit: "text", format: "text" },
  { key: "avg_shares_ratio_pct", label: "平均持股比例", unit: "percent", format: "float2" },
  { key: "hold_count", label: "机构数", unit: "count", format: "int" },
  { key: "industry_count", label: "行业公司数", unit: "count", format: "int" },
  { key: "shares", label: "持股数(亿股)", unit: "亿股", format: "float2" },
  { key: "hold_cap", label: "持股市值(亿元)", unit: "亿元", format: "float2" },
  { key: "industry_cap", label: "行业总市值(亿元)", unit: "亿元", format: "float2" },
];

const ORGS_COLUMNS: FeatureColumn[] = [
  { key: "holder", label: "机构名称", unit: "text", format: "text" },
  { key: "hold_count", label: "持仓股票数", unit: "count", format: "int" },
  { key: "shares", label: "持股数(亿股)", unit: "亿股", format: "float2" },
  { key: "hold_cap", label: "持股市值(亿元)", unit: "亿元", format: "float2" },
  { key: "shares_ratio_pct", label: "持股比例合计", unit: "percent", format: "float2" },
  { key: "shares_change", label: "持股变动(亿股)", unit: "亿股", format: "float2" },
  { key: "cap_change", label: "市值变动(亿元)", unit: "亿元", format: "float2" },
  { key: "avg_shares_ratio_pct", label: "平均持股比例", unit: "percent", format: "float2" },
];

export default function NationalHoldPanel({
  data,
  rawMd = "",
  view,
  onViewChange,
  loading = false,
}: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  const tradeDate = (data?.trade_date as string | undefined) ?? "";
  const total = (data?.total as number | undefined) ?? items.length;

  const columns =
    view === "summary"
      ? SUMMARY_COLUMNS
      : view === "industry"
        ? INDUSTRY_COLUMNS
        : view === "orgs"
          ? ORGS_COLUMNS
          : STOCKS_COLUMNS;

  const metaBits = [tradeDate].filter(Boolean);

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2 flex-wrap">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#FF6D00]" />
          国家队持股
          {metaBits.length ? (
            <span className="text-[10px] text-text-muted font-normal">
              {metaBits.join(" · ")}
              {total > 0 ? ` · 共 ${total} 条` : ""}
            </span>
          ) : null}
        </div>
        <div className="flex gap-1 flex-wrap">
          {NATIONAL_HOLD_VIEW_OPTIONS.map((opt) => (
            <button
              key={opt.view}
              onClick={() => onViewChange(opt.view)}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                view === opt.view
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
          columns={columns}
          data={data ?? undefined}
          kind={items.length ? "table" : "raw"}
          rawMd={rawMd}
          loading={loading}
          emptyText="暂无国家队持股数据"
        />
      </div>
    </div>
  );
}
