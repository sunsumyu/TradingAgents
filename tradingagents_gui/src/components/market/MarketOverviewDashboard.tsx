/**
 * MarketOverviewDashboard — 市场「全景」Tab 聚合视图。
 *
 * 包含：指数分时走势图、涨跌幅排行面板、板块排行表、新闻流、个股简图与状态栏。
 */

import type { MarketOverviewData, IndexTrend } from "../../lib/types";
import IndexChartsRow from "./IndexChartsRow";
import StockRankingPanel from "./StockRankingPanel";
import BoardRankingTable from "./BoardRankingTable";
import NewsFeed from "./NewsFeed";
import MiniChart from "./MiniChart";
import MarketStatusBar from "./MarketStatusBar";

interface Props {
  data: MarketOverviewData;
  selectedStock: { code: string; name: string } | null;
  stockTrends: IndexTrend[];
  onStockClick: (code: string) => void;
}

export default function MarketOverviewDashboard({
  data,
  selectedStock,
  stockTrends,
  onStockClick,
}: Props) {
  return (
    <>
      {/* Index Charts Row */}
      <div className="h-[200px] flex-shrink-0 border-b border-[#1E222D]">
        <IndexChartsRow indices={data.indices} />
      </div>

      {/* Rankings + Boards */}
      <div className="flex-1 min-h-0 flex">
        <div className="w-[320px] flex-shrink-0 flex flex-col border-r border-[#1E222D]">
          <div className="flex-1 min-h-0 border-b border-[#1E222D]">
            <StockRankingPanel
              title="上证A股"
              gainers={data.sh_gainers}
              losers={data.sh_losers}
              onStockClick={onStockClick}
            />
          </div>
          <div className="flex-1 min-h-0">
            <StockRankingPanel
              title="深证A股"
              gainers={data.sz_gainers}
              losers={data.sz_losers}
              onStockClick={onStockClick}
            />
          </div>
        </div>
        <div className="flex-1 min-w-0">
          <BoardRankingTable
            boards={data.boards}
            onBoardClick={(code) => onStockClick(code)}
          />
        </div>
      </div>

      {/* News + MiniChart */}
      <div className="h-[220px] flex-shrink-0 flex border-t border-[#1E222D]">
        <div className="w-[400px] flex-shrink-0 border-r border-[#1E222D]">
          <NewsFeed news={data.news} />
        </div>
        <div className="flex-1 min-w-0">
          <MiniChart
            ticker={selectedStock?.code ?? null}
            name={selectedStock?.name}
            trends={stockTrends}
          />
        </div>
      </div>

      {/* Status Bar */}
      <MarketStatusBar breadth={data.breadth} timestamp={data.timestamp} />
    </>
  );
}
