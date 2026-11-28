/**
 * ValuationPanel — 估值分析面板（Phase 15.02）。
 *
 * 数据来自东财 RPT_VALUEANALYSIS_DET（个股估值时序，按交易日降序）；
 * 市值为亿元、股本为亿股、涨跌幅为百分数、估值比率为原值。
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

export default function ValuationPanel({ data, rawMd = "", loading = false, ticker }: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#7C4DFF]" />
        估值分析
        {items.length ? (
          <span className="text-[10px] text-text-muted font-normal">共 {items.length} 条</span>
        ) : null}
        {ticker ? <span className="text-[10px] text-text-muted font-normal">{ticker}</span> : null}
      </div>
      <FeatureDataTable
        columns={COLUMNS}
        data={data ?? undefined}
        kind={items.length ? "table" : "raw"}
        rawMd={rawMd}
        loading={loading}
        emptyText="暂无估值数据"
      />
    </div>
  );
}
