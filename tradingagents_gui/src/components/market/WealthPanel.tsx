/**
 * WealthPanel — 委托理财/预约披露面板（Phase 16.02 / 17.01）。
 *
 * 三个子页签，数据来自东财数据中心（均实测核实）：
 *   - 明细（wealth_mgmt）：RPTA_WEB_WTLCMX，公告级（按披露日降序，金额万元）
 *   - 统计（wealth_mgmt_stat）：RPTA_WEB_WTLCTJ，年度榜（本地按理财金额降序）
 *   - 预约披露（disclosure_appoint）：定期报告预约披露时间表
 *
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { useState } from "react";
import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  mgmt?: Record<string, unknown> | null;
  stat?: Record<string, unknown> | null;
  disclosure?: Record<string, unknown> | null;
  mgmtRawMd?: string;
  statRawMd?: string;
  disclosureRawMd?: string;
  loading?: boolean;
}

const DETAIL_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "client", label: "委托方", unit: "text", format: "text" },
  { key: "product", label: "产品类型", unit: "text", format: "text" },
  { key: "amount_wan", label: "投入金额(万元)", unit: "万元", format: "float2" },
  { key: "progress", label: "进度", unit: "text", format: "text" },
  { key: "source_funds", label: "资金来源", unit: "text", format: "text" },
  { key: "relation", label: "关联关系", unit: "text", format: "text" },
  { key: "notice_date", label: "披露日期", unit: "date", format: "date" },
];

const STAT_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "year", label: "年度", unit: "text", format: "text" },
  { key: "amount_wan", label: "理财金额(万)", unit: "万元", format: "float2" },
  { key: "income_wan", label: "理财收益(万)", unit: "万元", format: "float2" },
  { key: "count", label: "理财次数", unit: "count", format: "int" },
  { key: "net_profit_wan", label: "净利润(万)", unit: "万元", format: "float2" },
  { key: "net_assets_wan", label: "净资产(万)", unit: "万元", format: "float2" },
  { key: "amount_ratio_pct", label: "理财占净资产比", unit: "percent", format: "float2" },
  { key: "income_ratio_pct", label: "收益占净利润比", unit: "percent", format: "float2" },
  { key: "industry", label: "行业", unit: "text", format: "text" },
];

const DISCLOSURE_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "report_date", label: "报告期", unit: "text", format: "text" },
  { key: "report_type", label: "报告类型", unit: "text", format: "text" },
  { key: "appoint_date", label: "预约披露日", unit: "date", format: "date" },
  { key: "first_appoint_date", label: "首次预约日", unit: "date", format: "date" },
  { key: "actual_date", label: "实际披露日", unit: "date", format: "date" },
  { key: "state", label: "状态", unit: "text", format: "text" },
  { key: "residual_days", label: "剩余天数", unit: "count", format: "int" },
];

type SubTab = "mgmt" | "stat" | "disclosure";

export default function WealthPanel({
  mgmt,
  stat,
  disclosure,
  mgmtRawMd = "",
  statRawMd = "",
  disclosureRawMd = "",
  loading = false,
}: Props) {
  const [subTab, setSubTab] = useState<SubTab>("mgmt");

  const conf: Record<
    SubTab,
    { data?: Record<string, unknown> | null; rawMd: string; cols: FeatureColumn[]; empty: string }
  > = {
    mgmt: { data: mgmt, rawMd: mgmtRawMd, cols: DETAIL_COLUMNS, empty: "暂无委托理财明细" },
    stat: { data: stat, rawMd: statRawMd, cols: STAT_COLUMNS, empty: "暂无委托理财统计" },
    disclosure: { data: disclosure, rawMd: disclosureRawMd, cols: DISCLOSURE_COLUMNS, empty: "暂无预约披露数据" },
  };
  const c = conf[subTab];
  const items = (c.data?.items as unknown[] | undefined) ?? [];

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#8D6E63]" />
          委托理财
        </div>
        <div className="flex gap-1">
          {(
            [
              ["mgmt", "明细"],
              ["stat", "年度统计"],
              ["disclosure", "预约披露"],
            ] as [SubTab, string][]
          ).map(([key, label]) => (
            <button
              key={key}
              onClick={() => setSubTab(key)}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                subTab === key
                  ? "bg-bg-hover text-text-primary"
                  : "text-text-secondary hover:text-text-primary"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <div className="flex-1 min-h-0">
        <FeatureDataTable
          columns={c.cols}
          data={c.data ?? undefined}
          kind={items.length ? "table" : "raw"}
          rawMd={c.rawMd}
          loading={loading}
          emptyText={c.empty}
        />
      </div>
    </div>
  );
}
