/**
 * ConcertedActionPanel — 一致行动人面板（Phase 17.09）。
 *
 * 数据来自东财数据中心 RPTA_WEB_YZXDRINDEX：
 *   - 报告期模式（市场页 Tab）：最新报告期全市场一致行动人动作组，按公告日期降序
 *   - 个股模式（个股页 Tab）：该股一致行动人逐期历史
 *
 * 后端已把股东排名「2,3,5」格式化为「第2,第3,第5」，持股比例已是百分数。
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
  { key: "shareholders", label: "一致行动人", unit: "text", format: "text" },
  { key: "rank", label: "股东排名", unit: "text", format: "text" },
  { key: "hold_shares", label: "持股数量(股)", unit: "股", format: "int" },
  { key: "hold_pct", label: "持股比例", unit: "percent", format: "float2" },
  { key: "share_change", label: "持股数量变动(股)", unit: "股", format: "signed" },
  { key: "industry", label: "行业", unit: "text", format: "text" },
  { key: "notice_date", label: "公告日期", unit: "date", format: "date" },
  { key: "end_date", label: "数据日期", unit: "date", format: "date" },
];

export default function ConcertedActionPanel({ data, rawMd = "", loading = false }: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  const total = (data?.total as number | undefined) ?? items.length;

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#FF6D00]" />
          一致行动人
          {total > 0 ? (
            <span className="text-[10px] text-text-muted font-normal">共 {total} 条</span>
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
          emptyText="暂无一致行动人数据"
        />
      </div>
    </div>
  );
}
