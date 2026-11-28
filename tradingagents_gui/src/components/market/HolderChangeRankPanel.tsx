/**
 * HolderChangeRankPanel — 股东/高管增减持排名面板（Phase 17.10）。
 *
 * 数据来自东财数据中心 gdggcg 域：
 *   - 股东增减持排名 RPTA_WEB_GDGGLB（kind=shareholder）
 *   - 高管持股变动排名 RPTA_WEB_GGGGLB（kind=executive）
 * 方向（净增持/净减持）× 区间（近一月/近一季/近半年/近一年）由本面板渲染（受控），
 * 数据与选择状态由市场页持有。
 *
 * 后端已把 GFSL 归一为**股**（股东口径源为万股 ×1e4）、占比 ×100 为百分数。
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

export type RankKind = "shareholder" | "executive";
export type RankDirection = "increase" | "decrease";

export const RANK_KIND_OPTIONS: { kind: RankKind; name: string }[] = [
  { kind: "shareholder", name: "股东增减持" },
  { kind: "executive", name: "高管持股变动" },
];

export const RANK_DIRECTION_OPTIONS: { direction: RankDirection; name: string }[] = [
  { direction: "increase", name: "净增持" },
  { direction: "decrease", name: "净减持" },
];

export const RANK_PERIOD_OPTIONS: { period: string; name: string }[] = [
  { period: "1", name: "近一月" },
  { period: "2", name: "近一季" },
  { period: "3", name: "近半年" },
  { period: "4", name: "近一年" },
];

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  kind: RankKind;
  direction: RankDirection;
  period: string;
  onKindChange: (k: RankKind) => void;
  onDirectionChange: (d: RankDirection) => void;
  onPeriodChange: (p: string) => void;
  loading?: boolean;
}

const COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "amount", label: "增减持金额(元)", unit: "元", format: "signed" },
  { key: "free_cap_pct", label: "占流通市值比", unit: "percent", format: "float2" },
  { key: "shares", label: "增减持股数(股)", unit: "股", format: "signed" },
  { key: "avg_price", label: "增减持均价(元)", unit: "元", format: "float2" },
  { key: "trades", label: "交易次数", unit: "count", format: "int" },
];

export default function HolderChangeRankPanel({
  data,
  rawMd = "",
  kind,
  direction,
  period,
  onKindChange,
  onDirectionChange,
  onPeriodChange,
  loading = false,
}: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  const kindName = (data?.kind_name as string | undefined) ?? "";
  const directionName = (data?.direction as string | undefined) ?? "";
  const periodName = (data?.period as string | undefined) ?? "";
  const tradeDate = (data?.trade_date as string | undefined) ?? "";
  const total = (data?.total as number | undefined) ?? items.length;

  const metaBits = [
    kindName || (RANK_KIND_OPTIONS.find((o) => o.kind === kind)?.name ?? ""),
    directionName || (RANK_DIRECTION_OPTIONS.find((o) => o.direction === direction)?.name ?? ""),
    periodName || (RANK_PERIOD_OPTIONS.find((o) => o.period === period)?.name ?? ""),
    tradeDate,
  ].filter(Boolean);

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2 flex-wrap">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#FF6D00]" />
          增减持排名
          {metaBits.length ? (
            <span className="text-[10px] text-text-muted font-normal">
              {metaBits.join(" · ")}
              {total > 0 ? ` · 共 ${total} 只` : ""}
            </span>
          ) : null}
        </div>
        <div className="flex gap-1 flex-wrap">
          {RANK_KIND_OPTIONS.map((opt) => (
            <button
              key={opt.kind}
              onClick={() => onKindChange(opt.kind)}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                kind === opt.kind
                  ? "bg-bg-hover text-text-primary"
                  : "text-text-secondary hover:text-text-primary"
              }`}
            >
              {opt.name}
            </button>
          ))}
          <span className="w-px self-stretch bg-[#2A2E39] mx-1" />
          {RANK_DIRECTION_OPTIONS.map((opt) => (
            <button
              key={opt.direction}
              onClick={() => onDirectionChange(opt.direction)}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                direction === opt.direction
                  ? "bg-bg-hover text-text-primary"
                  : "text-text-secondary hover:text-text-primary"
              }`}
            >
              {opt.name}
            </button>
          ))}
          <span className="w-px self-stretch bg-[#2A2E39] mx-1" />
          {RANK_PERIOD_OPTIONS.map((opt) => (
            <button
              key={opt.period}
              onClick={() => onPeriodChange(opt.period)}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                period === opt.period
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
          emptyText="暂无增减持排名数据"
        />
      </div>
    </div>
  );
}
