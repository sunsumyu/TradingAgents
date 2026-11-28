/**
 * StockInvestmentPanel — 公司证券投资面板（Phase 17.01）。
 *
 * 数据来自东财 RPTA_WEB_ZQTZTJ（公司证券投资统计，每股每报告期一行；
 * 市场模式为最新报告期按期末市值合计降序的「炒股榜」）；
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
  { key: "report_date", label: "报告期", unit: "date", format: "date" },
  { key: "security_count", label: "证券个数", unit: "count", format: "int" },
  { key: "income_yi", label: "收益合计(亿)", unit: "亿元", format: "float2" },
  { key: "market_value_yi", label: "期末市值合计(亿)", unit: "亿元", format: "float2" },
  { key: "net_profit_yi", label: "净利润(亿)", unit: "亿元", format: "float2" },
  { key: "profit_yoy_pct", label: "净利润同比", unit: "percent", format: "float2" },
  { key: "ratio_pct", label: "证券投资占净资产比", unit: "percent", format: "float2" },
];

export default function StockInvestmentPanel({ data, rawMd = "", loading = false }: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#8E24AA]" />
        公司证券投资（炒股榜）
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
        emptyText="暂无证券投资数据"
      />
    </div>
  );
}
