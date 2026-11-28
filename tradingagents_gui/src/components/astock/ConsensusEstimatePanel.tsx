/**
 * ConsensusEstimatePanel — 机构一致预期面板（工单 17 余项，Phase 12.05）。
 *
 * 后端 `consensus_estimate`（东财 datacenter `RPT_WEB_RESPREDICT`）已结构化输出
 * 14 列：评级机构数 / 买入·增持·中性·减持·卖出分布 / 目标价区间 /
 * 未来两年 EPS 共识。个股模式为单票，市场模式为全市场 Top N。
 *
 * 面板只声明列定义，行渲染交给共享 `FeatureDataTable`
 * （排序 / 分页 / `kind=raw` markdown 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  loading?: boolean;
  /** 个股模式时展示单票标题；市场模式（ticker=000000）展示 Top 榜。 */
  ticker?: string;
}

const COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "rating_org_num", label: "评级机构数", unit: "count", format: "int" },
  { key: "rating_buy", label: "买入", unit: "count", format: "int" },
  { key: "rating_add", label: "增持", unit: "count", format: "int" },
  { key: "rating_neutral", label: "中性", unit: "count", format: "int" },
  { key: "rating_reduce", label: "减持", unit: "count", format: "int" },
  { key: "rating_sale", label: "卖出", unit: "count", format: "int" },
  { key: "aim_price_min", label: "目标价低(元)", unit: "元", format: "float2" },
  { key: "aim_price_max", label: "目标价高(元)", unit: "元", format: "float2" },
  { key: "year1", label: "年度1", unit: "text", format: "text" },
  { key: "eps1", label: "EPS1(元)", unit: "元", format: "float2" },
  { key: "year2", label: "年度2", unit: "text", format: "text" },
  { key: "eps2", label: "EPS2(元)", unit: "元", format: "float2" },
];

export default function ConsensusEstimatePanel({ data, rawMd = "", loading = false, ticker }: Props) {
  const isMarket = !ticker || ticker === "000000" || ticker === "";
  const items = (data?.items as unknown[] | undefined) ?? [];
  if (!rawMd && !data) {
    return (
      <div className="flex items-center justify-center h-full text-text-muted text-xs">
        暂无一致预期数据
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#FF9800]" />
        机构一致预期
        <span className="text-[10px] text-text-muted font-normal">
          {isMarket ? "（全市场 · 按评级机构数排序）" : "（个股 · 评级分布 + EPS 共识 + 目标价区间）"}
        </span>
      </div>
      <FeatureDataTable
        columns={COLUMNS}
        data={data ?? undefined}
        kind={items.length ? "table" : "raw"}
        rawMd={rawMd}
        loading={loading}
        emptyText="暂无一致预期数据"
      />
    </div>
  );
}
