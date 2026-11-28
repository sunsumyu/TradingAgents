/**
 * IndexConstituentsPanel — 指数成分股面板（Phase 17.08）。
 *
 * 数据来自东财数据中心 RPT_INDEX_TS_COMPONENT（13 个宽基指数成分股快照）：
 * 代码/简称/最新价/涨跌幅/权重/所属行业/地区/每股收益/每股净资产/净资产收益率/
 * 总股本(亿股)/流通股本(亿股)/流通市值(亿元)。
 *
 * 指数选择器由本面板渲染（受控），数据与选择状态由市场页持有。
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

export interface IndexOption {
  type: number;
  name: string;
}

export const INDEX_OPTIONS: IndexOption[] = [
  { type: 1, name: "沪深300" },
  { type: 2, name: "上证50" },
  { type: 3, name: "中证500" },
  { type: 4, name: "科创50" },
  { type: 5, name: "中证A50" },
  { type: 6, name: "中证A500" },
  { type: 7, name: "中证1000" },
  { type: 8, name: "深证50" },
  { type: 9, name: "中小100" },
  { type: 10, name: "北证50" },
  { type: 11, name: "上证180" },
  { type: 12, name: "中证A100" },
  { type: 13, name: "中证2000" },
];

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  indexType: number;
  onIndexChange: (t: number) => void;
  loading?: boolean;
}

const COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "close", label: "最新价", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅", unit: "percent", format: "float2" },
  { key: "weight", label: "权重", unit: "percent", format: "float2" },
  { key: "industry", label: "所属行业", unit: "text", format: "text" },
  { key: "region", label: "地区", unit: "text", format: "text" },
  { key: "eps", label: "每股收益", unit: "元", format: "float2" },
  { key: "bps", label: "每股净资产", unit: "元", format: "float2" },
  { key: "roe", label: "净资产收益率", unit: "percent", format: "float2" },
  { key: "total_shares", label: "总股本(亿股)", unit: "亿股", format: "float2" },
  { key: "free_shares", label: "流通股本(亿股)", unit: "亿股", format: "float2" },
  { key: "free_cap", label: "流通市值(亿元)", unit: "亿元", format: "float2" },
];

export default function IndexConstituentsPanel({
  data,
  rawMd = "",
  indexType,
  onIndexChange,
  loading = false,
}: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  const tradeDate = (data?.trade_date as string | undefined) ?? "";
  const indexName = (data?.index_name as string | undefined) ?? "";

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2 flex-wrap">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#FF6D00]" />
          指数成分股
          {indexName ? (
            <span className="text-[10px] text-text-muted font-normal">
              {indexName}
              {tradeDate ? ` · ${tradeDate}` : ""}
            </span>
          ) : null}
        </div>
        <div className="flex gap-1 flex-wrap">
          {INDEX_OPTIONS.map((opt) => (
            <button
              key={opt.type}
              onClick={() => onIndexChange(opt.type)}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                indexType === opt.type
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
          emptyText="暂无成分股数据"
        />
      </div>
    </div>
  );
}
