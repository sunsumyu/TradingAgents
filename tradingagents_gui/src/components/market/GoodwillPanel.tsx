/**
 * GoodwillPanel — 商誉面板（Phase 15.01）。
 *
 * 四个子页签，数据来自东财数据中心·特色数据·商誉（全部实测核实）：
 *   - 市场（goodwill_market）：A股商誉市场概况（报告期时序，按报告期降序）
 *   - 行业（goodwill_industry）：行业商誉（按商誉占净资产比例降序）
 *   - 个股（goodwill_stock）：个股商誉明细（按商誉规模降序）
 *   - 减值（goodwill_predict）：商誉减值预期明细（业绩预告含减值迹象，按公告日降序）
 *
 * 金额字段后端已换算为亿元，比例字段为百分数。
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { useState } from "react";
import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  market?: Record<string, unknown> | null;
  industry?: Record<string, unknown> | null;
  stock?: Record<string, unknown> | null;
  predict?: Record<string, unknown> | null;
  /** Phase 15.01 股东大会（与商誉同属市场页「商誉/股东大会」Tab） */
  meeting?: Record<string, unknown> | null;
  marketRawMd?: string;
  industryRawMd?: string;
  stockRawMd?: string;
  predictRawMd?: string;
  meetingRawMd?: string;
  loading?: boolean;
}

const MARKET_COLUMNS: FeatureColumn[] = [
  { key: "report_date", label: "报告期", unit: "date", format: "date" },
  { key: "goodwill_yi", label: "商誉(亿)", unit: "亿元", format: "float2" },
  { key: "goodwill_change_yi", label: "商誉减值(亿)", unit: "亿元", format: "float2" },
  { key: "net_assets_yi", label: "净资产(亿)", unit: "亿元", format: "float2" },
  { key: "goodwill_ratio_pct", label: "商誉占净资产比例", unit: "percent", format: "float2" },
  { key: "impairment_ratio_pct", label: "减值占净资产比例", unit: "percent", format: "float2" },
  { key: "net_profit_yi", label: "净利润规模(亿)", unit: "亿元", format: "float2" },
  { key: "impairment_profit_ratio_pct", label: "减值占净利润比例", unit: "percent", format: "float2" },
];

const INDUSTRY_COLUMNS: FeatureColumn[] = [
  { key: "industry", label: "行业", unit: "text", format: "text" },
  { key: "company_count", label: "公司家数", unit: "count", format: "int" },
  { key: "goodwill_yi", label: "商誉(亿)", unit: "亿元", format: "float2" },
  { key: "net_assets_yi", label: "净资产(亿)", unit: "亿元", format: "float2" },
  { key: "goodwill_ratio_pct", label: "商誉占净资产比例", unit: "percent", format: "float2" },
  { key: "net_profit_yi", label: "净利润(亿)", unit: "亿元", format: "float2" },
];

const STOCK_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "market", label: "市场", unit: "text", format: "text" },
  { key: "goodwill_yi", label: "商誉(亿)", unit: "亿元", format: "float2" },
  { key: "goodwill_prev_yi", label: "上年商誉(亿)", unit: "亿元", format: "float2" },
  { key: "goodwill_ratio_pct", label: "商誉占净资产比例", unit: "percent", format: "float2" },
  { key: "net_profit_yi", label: "净利润(亿)", unit: "亿元", format: "float2" },
  { key: "net_profit_yoy_pct", label: "净利润同比", unit: "percent", format: "float2" },
  { key: "notice_date", label: "公告日期", unit: "date", format: "date" },
];

const PREDICT_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "industry", label: "行业", unit: "text", format: "text" },
  { key: "predict_type", label: "预告类型", unit: "text", format: "text" },
  { key: "netprofit_lower_yi", label: "预计净利润下限(亿)", unit: "亿元", format: "float2" },
  { key: "netprofit_upper_yi", label: "预计净利润上限(亿)", unit: "亿元", format: "float2" },
  { key: "change_lower_pct", label: "业绩变动下限", unit: "percent", format: "float2" },
  { key: "change_upper_pct", label: "业绩变动上限", unit: "percent", format: "float2" },
  { key: "newest_goodwill_yi", label: "最新商誉(亿)", unit: "亿元", format: "float2" },
  { key: "notice_date", label: "公告日期", unit: "date", format: "date" },
];

const MEETING_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "meeting_title", label: "会议名称", unit: "text", format: "text" },
  { key: "meeting_type", label: "会议类型", unit: "text", format: "text" },
  { key: "notice_date", label: "公告日期", unit: "date", format: "date" },
  { key: "equity_record_date", label: "股权登记日", unit: "date", format: "date" },
  { key: "onsite_date", label: "现场会议日期", unit: "date", format: "date" },
  { key: "web_start_date", label: "网络投票起", unit: "date", format: "date" },
  { key: "web_end_date", label: "网络投票止", unit: "date", format: "date" },
  { key: "state", label: "状态", unit: "text", format: "text" },
];

type SubTab = "market" | "industry" | "stock" | "predict" | "meeting";

export default function GoodwillPanel({
  market,
  industry,
  stock,
  predict,
  meeting,
  marketRawMd = "",
  industryRawMd = "",
  stockRawMd = "",
  predictRawMd = "",
  meetingRawMd = "",
  loading = false,
}: Props) {
  const [subTab, setSubTab] = useState<SubTab>("market");

  const conf: Record<
    SubTab,
    { data?: Record<string, unknown> | null; rawMd: string; cols: FeatureColumn[]; empty: string }
  > = {
    market: { data: market, rawMd: marketRawMd, cols: MARKET_COLUMNS, empty: "暂无商誉市场数据" },
    industry: { data: industry, rawMd: industryRawMd, cols: INDUSTRY_COLUMNS, empty: "暂无行业商誉数据" },
    stock: { data: stock, rawMd: stockRawMd, cols: STOCK_COLUMNS, empty: "暂无个股商誉数据" },
    predict: { data: predict, rawMd: predictRawMd, cols: PREDICT_COLUMNS, empty: "暂无减值预期数据" },
    meeting: { data: meeting, rawMd: meetingRawMd, cols: MEETING_COLUMNS, empty: "暂无股东大会数据" },
  };
  const c = conf[subTab];
  const items = (c.data?.items as unknown[] | undefined) ?? [];

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#26A69A]" />
          商誉
        </div>
        <div className="flex gap-1">
          {(
            [
              ["market", "市场"],
              ["industry", "行业"],
              ["stock", "个股"],
              ["predict", "减值预期"],
              ["meeting", "股东大会"],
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
