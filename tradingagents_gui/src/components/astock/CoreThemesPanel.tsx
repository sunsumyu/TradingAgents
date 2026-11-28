/**
 * CoreThemesPanel — 核心题材面板（Phase 17.05）。
 *
 * 数据来自东财 F10 CoreConception（个股级，双节）：
 *   - 所属板块（boards）：板块名 / 精准匹配 / 板块排名
 *   - 核心题材（themes）：题材名 / 分类 / 要点内容（后端已截断至 120 字符）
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

const BOARD_COLUMNS: FeatureColumn[] = [
  { key: "board_name", label: "板块", unit: "text", format: "text" },
  { key: "is_precise", label: "精准匹配", unit: "text", format: "text" },
  { key: "board_rank", label: "板块排名", unit: "count", format: "int" },
];

const THEME_COLUMNS: FeatureColumn[] = [
  { key: "keyword", label: "题材", unit: "text", format: "text" },
  { key: "classification", label: "分类", unit: "text", format: "text" },
  { key: "content", label: "要点内容", unit: "text", format: "text" },
];

export default function CoreThemesPanel({ data, rawMd = "", loading = false, ticker }: Props) {
  const boards = (data?.boards as { items?: unknown[] } | undefined)?.items ?? [];
  const themes = (data?.themes as { items?: unknown[] } | undefined)?.items ?? [];
  const boardsTotal = themes.length + boards.length;

  if (boardsTotal === 0) {
    // 全空时降级 raw markdown（避免两张空表）
    return (
      <div className="h-full flex flex-col min-h-0">
        <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#00BFA5]" />
          核心题材
          {ticker ? <span className="text-[10px] text-text-muted font-normal">{ticker}</span> : null}
        </div>
        <FeatureDataTable
          columns={BOARD_COLUMNS}
          data={undefined}
          kind="raw"
          rawMd={rawMd}
          loading={loading}
          emptyText="暂无核心题材数据"
        />
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto" data-testid="core-themes-panel">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#00BFA5]" />
        核心题材
        {ticker ? <span className="text-[10px] text-text-muted font-normal">{ticker}</span> : null}
      </div>
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#4DB6AC]" />
        所属板块
        {boards.length ? (
          <span className="text-[10px] text-text-muted font-normal">共 {boards.length} 个</span>
        ) : null}
      </div>
      <FeatureDataTable
        columns={BOARD_COLUMNS}
        data={{ items: boards }}
        className="p-3 pt-1"
        emptyText="暂无板块数据"
      />
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#26A69A]" />
        核心题材
        {themes.length ? (
          <span className="text-[10px] text-text-muted font-normal">共 {themes.length} 条</span>
        ) : null}
      </div>
      <FeatureDataTable
        columns={THEME_COLUMNS}
        data={{ items: themes }}
        className="p-3 pt-1 pb-4"
        emptyText="暂无题材数据"
      />
    </div>
  );
}
