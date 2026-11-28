/**
 * StockCommentPanel — 千股千评面板（Phase 17.07）。
 *
 * 数据来自东财数据中心 RPT_DMSK_TS_STOCKNEW（每日全市场一只一行）。
 * 市场页 Tab 以最新交易日 **RANK 升序**（评分最优在前）取前 N 名；
 * 个股模式（个股页 Tab）则展示该股逐日评测。
 *
 * 后端已把机构参与度小数换算为百分数、价格单位元。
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
  { key: "close_price", label: "最新价", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅", unit: "percent", format: "float2" },
  { key: "turnover_pct", label: "换手率", unit: "percent", format: "float2" },
  { key: "pe_dynamic", label: "市盈率", unit: "ratio", format: "float2" },
  { key: "prime_cost", label: "主力成本", unit: "元", format: "float2" },
  { key: "org_participate_pct", label: "机构参与度", unit: "percent", format: "float2" },
  { key: "total_score", label: "综合得分", unit: "ratio", format: "float2" },
  { key: "rank", label: "目前排名", unit: "count", format: "int" },
  { key: "rank_up", label: "上升", unit: "count", format: "int" },
  { key: "focus", label: "关注指数", unit: "ratio", format: "float2" },
];

export default function StockCommentPanel({ data, rawMd = "", loading = false }: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  const total = (data?.total as number | undefined) ?? items.length;

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#FF6D00]" />
          千股千评
          {total > 1 ? (
            <span className="text-[10px] text-text-muted font-normal">共 {total} 只</span>
          ) : null}
        </div>
      </div>
      <div className="flex-1 min-h-0">
        <FeatureDataTable
          columns={COLUMNS}
          data={data ?? undefined}
          kind={items.length ? "table" : "raw"}
          rawMd={rawMd}
          loading={loading}
          emptyText="暂无千股千评数据"
        />
      </div>
    </div>
  );
}
