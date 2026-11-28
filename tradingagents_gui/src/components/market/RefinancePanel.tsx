/**
 * RefinancePanel — 再融资/估值/高管持股面板（Phase 15.02 / 15.03）。
 *
 * 四个子页签，数据来自东财数据中心（均实测核实）：
 *   - 增发（seo_detail）：RPT_SEO_DETAIL，公开/定向增发明细（按发行日降序）
 *   - 配股（rights_issue）：RPT_IPO_ALLOTMENT，配股明细（按股权登记日降序）
 *   - 估值分析（valuation_analysis）：每日估值快照（PE/PB/PS/PCF/PEG 全套）
 *   - 高管持股（executive_hold）：高管增减持明细
 *
 * 金额字段后端已换算为亿元，股数为万股。
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { useState } from "react";
import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  seo?: Record<string, unknown> | null;
  rights?: Record<string, unknown> | null;
  valuation?: Record<string, unknown> | null;
  executive?: Record<string, unknown> | null;
  seoRawMd?: string;
  rightsRawMd?: string;
  valuationRawMd?: string;
  executiveRawMd?: string;
  loading?: boolean;
}

const SEO_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "seo_type", label: "类型", unit: "text", format: "text" },
  { key: "issue_num_wan", label: "发行数量(万股)", unit: "万股", format: "float2" },
  { key: "issue_price", label: "发行价(元)", unit: "元", format: "float2" },
  { key: "total_raise_yi", label: "募资总额(亿)", unit: "亿元", format: "float2" },
  { key: "net_raise_yi", label: "募资净额(亿)", unit: "亿元", format: "float2" },
  { key: "issue_way", label: "发行方式", unit: "text", format: "text" },
  { key: "issue_date", label: "发行日期", unit: "date", format: "date" },
  { key: "listing_date", label: "上市日期", unit: "date", format: "date" },
];

const RIGHTS_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "correcode", label: "配股代码", unit: "text", format: "text" },
  { key: "placing_ratio", label: "配股比例(每10股)", unit: "ratio", format: "float2" },
  { key: "issue_price", label: "配股价(元)", unit: "元", format: "float2" },
  { key: "issue_num_wan", label: "配股数量(万股)", unit: "万股", format: "float2" },
  { key: "total_raise_yi", label: "募资总额(亿)", unit: "亿元", format: "float2" },
  { key: "net_raise_yi", label: "募资净额(亿)", unit: "亿元", format: "float2" },
  { key: "equity_record_date", label: "股权登记日", unit: "date", format: "date" },
  { key: "pay_start_date", label: "缴款起", unit: "date", format: "date" },
  { key: "pay_end_date", label: "缴款止", unit: "date", format: "date" },
  { key: "listing_date", label: "上市日", unit: "date", format: "date" },
  { key: "ex_dividend_date", label: "除权日", unit: "date", format: "date" },
];

const VALUATION_COLUMNS: FeatureColumn[] = [
  { key: "trade_date", label: "日期", unit: "date", format: "date" },
  { key: "close_price", label: "收盘价", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅", unit: "percent", format: "float2" },
  { key: "total_mktcap_yi", label: "总市值(亿)", unit: "亿元", format: "float2" },
  { key: "float_mktcap_yi", label: "流通市值(亿)", unit: "亿元", format: "float2" },
  { key: "total_shares_yi", label: "总股本(亿股)", unit: "亿股", format: "float2" },
  { key: "float_shares_yi", label: "流通股本(亿股)", unit: "亿股", format: "float2" },
  { key: "pe_ttm", label: "PE(TTM)", unit: "ratio", format: "float2" },
  { key: "pe_lar", label: "PE(静)", unit: "ratio", format: "float2" },
  { key: "pb_mrq", label: "PB(MRQ)", unit: "ratio", format: "float2" },
  { key: "pcf_ttm", label: "PCF(TTM)", unit: "ratio", format: "float2" },
  { key: "ps_ttm", label: "PS(TTM)", unit: "ratio", format: "float2" },
  { key: "peg", label: "PEG", unit: "ratio", format: "float2" },
];

const EXECUTIVE_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "change_date", label: "变动日期", unit: "date", format: "date" },
  { key: "person_name", label: "姓名", unit: "text", format: "text" },
  { key: "position_name", label: "职务", unit: "text", format: "text" },
  { key: "relation", label: "关系", unit: "text", format: "text" },
  { key: "change_shares_wan", label: "变动股数(万股)", unit: "万股", format: "float2" },
  { key: "change_ratio_pct", label: "占总股本比", unit: "percent", format: "float2" },
  { key: "avg_price", label: "均价(元)", unit: "元", format: "float2" },
  { key: "hold_after_wan", label: "变动后持股(万股)", unit: "万股", format: "float2" },
  { key: "change_reason", label: "变动原因", unit: "text", format: "text" },
];

type SubTab = "seo" | "rights" | "valuation" | "executive";

export default function RefinancePanel({
  seo,
  rights,
  valuation,
  executive,
  seoRawMd = "",
  rightsRawMd = "",
  valuationRawMd = "",
  executiveRawMd = "",
  loading = false,
}: Props) {
  const [subTab, setSubTab] = useState<SubTab>("seo");

  const conf: Record<
    SubTab,
    { data?: Record<string, unknown> | null; rawMd: string; cols: FeatureColumn[]; empty: string }
  > = {
    seo: { data: seo, rawMd: seoRawMd, cols: SEO_COLUMNS, empty: "暂无增发数据" },
    rights: { data: rights, rawMd: rightsRawMd, cols: RIGHTS_COLUMNS, empty: "暂无配股数据" },
    valuation: { data: valuation, rawMd: valuationRawMd, cols: VALUATION_COLUMNS, empty: "暂无估值分析数据" },
    executive: { data: executive, rawMd: executiveRawMd, cols: EXECUTIVE_COLUMNS, empty: "暂无高管持股数据" },
  };
  const c = conf[subTab];
  const items = (c.data?.items as unknown[] | undefined) ?? [];

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#FF7043]" />
          再融资
        </div>
        <div className="flex gap-1">
          {(
            [
              ["seo", "增发"],
              ["rights", "配股"],
              ["valuation", "估值分析"],
              ["executive", "高管持股"],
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
