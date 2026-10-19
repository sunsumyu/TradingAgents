/**
 * MarketOverviewPage — 市场全局数据页面（对标通达信「市场」菜单）。
 *
 * 二级 Tab 架构：
 * ┌──────────────────────────────────────────────────────┐
 * │ [全景图] [新股中心] [融资融券] [投资日历] [龙虎汇总]    │
 * ├──────────────────────────────────────────────────────┤
 * │  各 Tab 独立内容区域                                    │
 * ──────────────────────────────────────────────────────┘
 *
 * 全景图: 指数分时 + 涨跌幅排行 + 板块排行 + 资讯 + 市场宽度
 * 新股中心: 发行预告 + 上市预告
 * 融资融券: 个股明细 + 市场统计 + 行业分布
 * 投资日历: 新股/停复牌/解禁聚合
 * 龙虎汇总: 席位活跃度 + 股票活跃度
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { Loader2, RefreshCw } from "lucide-react";
import type {
  MarketOverviewData,
  IndexTrend,
  IpoDeclarationData,
  IpoListingData,
  InvestmentCalendarData,
  AstockFeatureEnvelope,
  FundPurchaseData,
  IndustryChainData,
  IndustryDataOverview,
  MacroAnalysisData,
} from "../../lib/types";
import { api } from "../../lib/api";
import { useMarketDataStore } from "../../stores/useMarketDataStore";
import { useAnalysisStore } from "../../stores/useAnalysisStore";
import IndexChartsRow from "./IndexChartsRow";
import StockListPanel from "./StockListPanel";
import StockRankingPanel from "./StockRankingPanel";
import BoardRankingTable from "./BoardRankingTable";
import NewsFeed from "./NewsFeed";
import MiniChart from "./MiniChart";
import MarketStatusBar from "./MarketStatusBar";
import IpoCenterPanel from "../astock/IpoCenterPanel";
import MarginTradingPanel from "../astock/MarginTradingPanel";
import InvestmentCalendarPanel from "../astock/InvestmentCalendarPanel";
import MarkdownRenderer from "../shared/Markdown";
import DataSourceNotice from "./DataSourceNotice";
import BlockTradePanel from "../astock/BlockTradePanel";
import DividendBonusPanel from "../astock/DividendBonusPanel";
import EarningsForecastPanel from "../astock/EarningsForecastPanel";
import AnalystRatingPanel from "../astock/AnalystRatingPanel";
import ConsensusEstimatePanel from "../astock/ConsensusEstimatePanel";
import InstitutionalHoldPanel from "../astock/InstitutionalHoldPanel";
import FundFlowPanel from "../astock/FundFlowPanel";
import PledgePanel from "../astock/PledgePanel";
import BuybackPanel from "../astock/BuybackPanel";
import ConvertBondPanel from "../astock/ConvertBondPanel";
import FundDataPanel from "./FundDataPanel";
import IndustryChainPanel from "./IndustryChainPanel";
import IndustryDataPanel from "./IndustryDataPanel";
import MacroAnalysisPanel from "./MacroAnalysisPanel";
import { SeatActivityPanel, StockActivityPanel } from "./DragonActivityPanel";
import LhbStatPanel, { type LhbCycle } from "./LhbStatPanel";
import MarketTablePanel from "./MarketTablePanel";
import FuturesPositionPanel from "./FuturesPositionPanel";
import ReferenceChangesPanel from "./ReferenceChangesPanel";
import HkIpoPanel from "./HkIpoPanel";
import GoodwillPanel from "./GoodwillPanel";
import RefinancePanel from "./RefinancePanel";
import InsiderChangePanel from "./InsiderChangePanel";
import MacroOverviewPanel from "./MacroOverviewPanel";
import EventsPanel from "./EventsPanel";
import WealthPanel from "./WealthPanel";
import OptionBillboardPanel from "./OptionBillboardPanel";
import LendingPanel from "./LendingPanel";
import SuspendResumePanel from "./SuspendResumePanel";
import StockInvestmentPanel from "./StockInvestmentPanel";
import LimitPoolPanel from "./LimitPoolPanel";
import StockCommentPanel from "./StockCommentPanel";
import IndexConstituentsPanel from "./IndexConstituentsPanel";
import ConcertedActionPanel from "./ConcertedActionPanel";
import HolderChangeRankPanel, {
  type RankKind,
  type RankDirection,
} from "./HolderChangeRankPanel";
import HsgtFlowPanel, { type HsgtView } from "./HsgtFlowPanel";
import HsgtHoldPanel, { type HsgtHoldView } from "./HsgtHoldPanel";
import InstHoldRankPanel, { type InstHoldOrgType } from "./InstHoldRankPanel";
import ShareLiftPanel, {
  type ShareLiftView,
  type ShareLiftPeriod,
  type ShareLiftMarket,
  type ShareLiftCycle,
} from "./ShareLiftPanel";
import HolderNumRankPanel, { type HolderNumOrder } from "./HolderNumRankPanel";
import IpoYieldPanel, { type IpoYieldOrder } from "./IpoYieldPanel";
import NationalHoldPanel, { type NationalHoldView } from "./NationalHoldPanel";
import type { FeatureColumn } from "../../lib/types";

const REFRESH_INTERVAL = 30_000; // 30 seconds

type MarketTab = "stocklist" | "overview" | "ipo" | "margin" | "calendar" | "dragon" | "lhbstats" | "block_trade" | "dividend" | "earnings" | "analyst" | "institutional" | "fundflow" | "pledge" | "buyback" | "insider" | "convert" | "survey" | "reference" | "neeq" | "futures" | "hk" | "us" | "stats" | "fund" | "chain" | "industry" | "macro" | "goodwill" | "refinance" | "events" | "wealth" | "options" | "lending" | "suspend" | "invest" | "limitpool" | "stockcomment" | "indexconst" | "concerted" | "changerank" | "hsgt" | "nationalhold" | "hsghold" | "insthold" | "sharelift" | "holdernum" | "ipoyield";

const MARKET_TABS: { key: MarketTab; label: string }[] = [
  { key: "stocklist", label: "行情" },
  { key: "overview", label: "全景" },
  { key: "ipo", label: "新股" },
  { key: "margin", label: "融资" },
  { key: "calendar", label: "日历" },
  { key: "dragon", label: "龙虎" },
  { key: "lhbstats", label: "龙虎统计" },
  { key: "block_trade", label: "大宗" },
  { key: "dividend", label: "增发" },
  { key: "earnings", label: "财报" },
  { key: "analyst", label: "价值" },
  { key: "institutional", label: "机构" },
  { key: "fundflow", label: "资金" },
  { key: "pledge", label: "质押" },
  { key: "buyback", label: "回购" },
  { key: "insider", label: "增减持" },
  { key: "convert", label: "转债" },
  { key: "goodwill", label: "商誉" },
  { key: "refinance", label: "再融资" },
  { key: "events", label: "大事" },
  { key: "wealth", label: "理财" },
  { key: "options", label: "期权" },
  { key: "lending", label: "转融通" },
  { key: "suspend", label: "停复牌" },
  { key: "invest", label: "公司投资" },
  { key: "limitpool", label: "涨停板" },
  { key: "stockcomment", label: "千股千评" },
  { key: "indexconst", label: "指数成分" },
  { key: "concerted", label: "一致行动" },
  { key: "changerank", label: "增减持榜" },
  { key: "hsgt", label: "沪深港通" },
  { key: "nationalhold", label: "国家队" },
  { key: "hsghold", label: "港通持股" },
  { key: "insthold", label: "机构持仓股" },
  { key: "sharelift", label: "限售解禁" },
  { key: "holdernum", label: "股东户数" },
  { key: "ipoyield", label: "打新收益" },
  { key: "stats", label: "统计" },
  // TongDaXin reference data
  { key: "survey", label: "调研" },
  { key: "reference", label: "备查" },
  { key: "neeq", label: "三板" },
  { key: "futures", label: "股指" },
  { key: "hk", label: "港股" },
  { key: "us", label: "美股" },
  // Phase 10: TongDaXin 数据菜单
  { key: "fund", label: "基金" },
  { key: "chain", label: "产业" },
  { key: "industry", label: "行业" },
  { key: "macro", label: "宏观" },
];

// 备查 Tab：公司更名 / ST 变更结构化列定义（Phase 13 批次 8 parser 输出）。
const NAME_CHANGE_COLUMNS: FeatureColumn[] = [
  { key: "change_date", label: "变更日期", unit: "date", format: "date" },
  { key: "code", label: "证券代码", unit: "text", format: "text" },
  { key: "name", label: "证券简称", unit: "text", format: "text" },
  { key: "before", label: "变更前", unit: "text", format: "text" },
  { key: "after", label: "变更后", unit: "text", format: "text" },
];

const ST_CHANGE_COLUMNS: FeatureColumn[] = [
  { key: "change_date", label: "变更日期", unit: "date", format: "date" },
  { key: "code", label: "证券代码", unit: "text", format: "text" },
  { key: "name", label: "证券简称", unit: "text", format: "text" },
  { key: "before", label: "变更前", unit: "text", format: "text" },
  { key: "after", label: "变更后", unit: "text", format: "text" },
  { key: "direction", label: "方向", unit: "text", format: "text" },
];

export default function MarketOverviewPage() {
  const [activeTab, setActiveTab] = useState<MarketTab>("overview");
  const [data, setData] = useState<MarketOverviewData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedStock, setSelectedStock] = useState<{ code: string; name: string } | null>(null);
  const [stockTrends, setStockTrends] = useState<IndexTrend[]>([]);
  const [indexType, setIndexType] = useState(1); // 指数成分股：当前选中指数 TYPE
  const [changeKind, setChangeKind] = useState<RankKind>("shareholder"); // 增减持排名：股东/高管口径
  const [changeDir, setChangeDir] = useState<RankDirection>("increase"); // 增减持排名：净增持/净减持
  const [changePeriod, setChangePeriod] = useState("1"); // 增减持排名：统计区间
  const [hsgtView, setHsgtView] = useState<HsgtView>("history"); // 沪深港通：视图
  const [hsgtChannel, setHsgtChannel] = useState("north"); // 沪深港通：通道
  const [hsgtPeriod, setHsgtPeriod] = useState("d"); // 沪深港通：净买额周期
  const [nhView, setNhView] = useState<NationalHoldView>("summary"); // 国家队持股：视图
  const [hsgHoldView, setHsgHoldView] = useState<HsgtHoldView>("board"); // 沪深港通持股：视图
  const [hsgBoardType, setHsgBoardType] = useState("industry"); // 沪深港通持股：板块类型
  const [hsgNorthChannel, setHsgNorthChannel] = useState("hgt"); // 沪深港通持股：北向个股通道
  const [hsgOrgChannel, setHsgOrgChannel] = useState("north"); // 沪深港通持股：北向机构通道
  const [hsgSouthChannel, setHsgSouthChannel] = useState("002"); // 沪深港通持股：南向通道
  const [instOrgType, setInstOrgType] = useState<InstHoldOrgType>("fund"); // 机构持仓股：机构类型
  const [liftView, setLiftView] = useState<ShareLiftView>("detail"); // 限售解禁：视图
  const [liftPeriod, setLiftPeriod] = useState<ShareLiftPeriod>("day"); // 限售解禁：日历周期
  const [liftMarket, setLiftMarket] = useState<ShareLiftMarket>("all"); // 限售解禁：日历市场
  const [liftCycle, setLiftCycle] = useState<ShareLiftCycle>("month"); // 限售解禁：统计周期
  const [lhbCycle, setLhbCycle] = useState<LhbCycle>("04"); // 龙虎统计：统计周期
  const [hnOrder, setHnOrder] = useState<HolderNumOrder>("concentrate"); // 股东户数：排序口径
  const [iyOrder, setIyOrder] = useState<IpoYieldOrder>("date"); // 打新收益率：排序口径
  const abortRef = useRef<AbortController | null>(null);

  const fetchMarketData = useMarketDataStore((s) => s.fetchMarketData);
  const navigateTo = useAnalysisStore((s) => s.navigateTo);

  // Cache for global features (lazy loaded per tab)
  const [globalCache, setGlobalCache] = useState<Map<string, AstockFeatureEnvelope>>(new Map());

  const fetchData = useCallback(async () => {
    abortRef.current?.abort();
    const ctrl = new AbortController();
    abortRef.current = ctrl;

    try {
      const resp = await api.getMarketOverview(ctrl.signal);
      setData(resp);
      setError(null);
    } catch (err: any) {
      if (err?.name === "AbortError") return;
      setError(err?.message ?? String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  // Fetch global feature on demand
  const fetchGlobalFeature = useCallback(async (feature: string) => {
    if (globalCache.has(feature)) return;
    try {
      const resp = await api.getAstockFeature(feature, "000000", new Date().toISOString().slice(0, 10));
      setGlobalCache((prev) => new Map(prev).set(feature, resp));
    } catch (err) {
      // Silently fail — panel will show raw_md fallback
    }
  }, [globalCache]);

  // Fetch a global feature with params, always refreshing the cache entry
  // (used by parameterized panels, e.g. index constituents' index selector).
  const fetchGlobalFeatureParams = useCallback(
    async (feature: string, params: Record<string, unknown>) => {
      try {
        const resp = await api.getAstockFeature(
          feature,
          "000000",
          new Date().toISOString().slice(0, 10),
          undefined,
          params,
        );
        setGlobalCache((prev) => new Map(prev).set(feature, resp));
      } catch (err) {
        // Silently fail — panel will show raw_md fallback
      }
    },
    [],
  );

  // Fetch overview on mount
  useEffect(() => {
    fetchData();
    const timer = setInterval(fetchData, REFRESH_INTERVAL);
    return () => {
      clearInterval(timer);
      abortRef.current?.abort();
    };
  }, [fetchData]);

  // Lazy-load global feature when tab is activated
  useEffect(() => {
    if (activeTab === "ipo") {
      fetchGlobalFeature("ipo_declaration");
      fetchGlobalFeature("ipo_listing");
    } else if (activeTab === "margin") {
      fetchGlobalFeature("margin_detail");
      fetchGlobalFeature("margin_market_stat");
      fetchGlobalFeature("margin_industry");
    } else if (activeTab === "calendar") {
      fetchGlobalFeature("investment_calendar");
    } else if (activeTab === "dragon") {
      fetchGlobalFeature("seat_activity");
      fetchGlobalFeature("stock_activity");
    } else if (activeTab === "block_trade") {
      fetchGlobalFeature("block_trade_detail");
      fetchGlobalFeature("block_trade_industry");
      fetchGlobalFeature("block_trade_market_stat");
    } else if (activeTab === "dividend") {
      fetchGlobalFeature("dividend_bonus");
    } else if (activeTab === "earnings") {
      fetchGlobalFeature("earnings_forecast");
      fetchGlobalFeature("earnings_express");
    } else if (activeTab === "analyst") {
      fetchGlobalFeature("analyst_rating");
      fetchGlobalFeature("consensus_estimate");
    } else if (activeTab === "institutional") {
      fetchGlobalFeature("institutional_hold");
    } else if (activeTab === "fundflow") {
      fetchGlobalFeature("industry_fund_flow");
      fetchGlobalFeature("concept_fund_flow");
      fetchGlobalFeature("market_fund_flow_hist");
    } else if (activeTab === "pledge") {
      fetchGlobalFeature("pledge_market");
      fetchGlobalFeature("pledge_industry");
      fetchGlobalFeature("pledge_stock");
    } else if (activeTab === "buyback") {
      fetchGlobalFeature("buyback");
    } else if (activeTab === "insider") {
      fetchGlobalFeature("insider_change_chart");
    } else if (activeTab === "convert") {
      fetchGlobalFeature("convert_bond_list");
    } else if (activeTab === "goodwill") {
      fetchGlobalFeature("goodwill_market");
      fetchGlobalFeature("goodwill_industry");
      fetchGlobalFeature("goodwill_stock");
      fetchGlobalFeature("goodwill_predict");
    } else if (activeTab === "refinance") {
      fetchGlobalFeature("seo_detail");
      fetchGlobalFeature("rights_issue");
    } else if (activeTab === "events") {
      fetchGlobalFeature("major_contract");
      fetchGlobalFeature("mna_activity");
    } else if (activeTab === "wealth") {
      fetchGlobalFeature("wealth_mgmt");
      fetchGlobalFeature("wealth_mgmt_stat");
    } else if (activeTab === "options") {
      fetchGlobalFeature("option_billboard");
    } else if (activeTab === "lending") {
      fetchGlobalFeature("lending_monthly");
      fetchGlobalFeature("lending_rate");
    } else if (activeTab === "suspend") {
      fetchGlobalFeature("suspend_resume");
    } else if (activeTab === "invest") {
      fetchGlobalFeature("stock_investment");
    } else if (activeTab === "limitpool") {
      fetchGlobalFeature("zt_pool");
      fetchGlobalFeature("dt_pool");
      fetchGlobalFeature("zb_pool");
      fetchGlobalFeature("qs_pool");
      fetchGlobalFeature("cx_pool");
    } else if (activeTab === "stockcomment") {
      fetchGlobalFeature("stock_comment");
    } else if (activeTab === "concerted") {
      fetchGlobalFeature("concerted_action");
    } else if (activeTab === "survey") {
      fetchGlobalFeature("survey_interaction");
      fetchGlobalFeature("org_survey");
    } else if (activeTab === "reference") {
      fetchGlobalFeature("company_name_changes");
      fetchGlobalFeature("st_changes");
    } else if (activeTab === "neeq") {
      fetchGlobalFeature("neeq_abnormal_trade");
    } else if (activeTab === "futures") {
      fetchGlobalFeature("futures_position");
    } else if (activeTab === "hk") {
      fetchGlobalFeature("hk_ipo");
    } else if (activeTab === "us") {
      fetchGlobalFeature("us_ipo");
    } else if (activeTab === "stats") {
      fetchGlobalFeature("market_statistics");
    } else if (activeTab === "fund") {
      fetchGlobalFeature("fund_purchase");
      fetchGlobalFeature("fund_announcement");
      fetchGlobalFeature("fund_scale");
      fetchGlobalFeature("fund_open_info");
    } else if (activeTab === "chain") {
      fetchGlobalFeature("industry_chain_categories");
      fetchGlobalFeature("industry_chain_chains");
    } else if (activeTab === "industry") {
      fetchGlobalFeature("industry_list");
      fetchGlobalFeature("industry_commodity");
    } else if (activeTab === "macro") {
      fetchGlobalFeature("macro_overview");
      fetchGlobalFeature("macro_gdp");
      fetchGlobalFeature("macro_cpi");
      fetchGlobalFeature("macro_pmi");
      fetchGlobalFeature("macro_rrr");
      fetchGlobalFeature("macro_credit");
      fetchGlobalFeature("macro_supply");
      fetchGlobalFeature("macro_retail");
      fetchGlobalFeature("macro_industrial");
      fetchGlobalFeature("macro_investment");
      fetchGlobalFeature("macro_customs");
      fetchGlobalFeature("macro_reserves");
      fetchGlobalFeature("macro_fiscal_income");
      fetchGlobalFeature("macro_tax");
      fetchGlobalFeature("macro_boom_index");
      fetchGlobalFeature("macro_consumer_confidence");
      fetchGlobalFeature("macro_goods_index");
      fetchGlobalFeature("macro_forex_deposit");
      fetchGlobalFeature("macro_forex_loan");
      fetchGlobalFeature("macro_fdi");
      fetchGlobalFeature("macro_house_price");
      fetchGlobalFeature("macro_lpr");
      fetchGlobalFeature("macro_treasury_yield");
      fetchGlobalFeature("macro_oil_price");
      fetchGlobalFeature("macro_oil_adjust");
    }
  }, [activeTab, fetchGlobalFeature]);

  // 指数成分股：Tab 激活或切换指数时拉取（参数化）
  useEffect(() => {
    if (activeTab !== "indexconst") return;
    fetchGlobalFeatureParams("index_constituents", { index: indexType, page_size: 2000 });
  }, [activeTab, indexType, fetchGlobalFeatureParams]);

  // 增减持排名：Tab 激活或切换口径/方向/区间时拉取（参数化）
  useEffect(() => {
    if (activeTab !== "changerank") return;
    fetchGlobalFeatureParams("holder_change_rank", {
      kind: changeKind,
      direction: changeDir,
      period: changePeriod,
      page_size: 100,
    });
  }, [activeTab, changeKind, changeDir, changePeriod, fetchGlobalFeatureParams]);

  // 沪深港通：Tab 激活或切换视图/通道/周期时拉取（参数化）
  useEffect(() => {
    if (activeTab !== "hsgt") return;
    if (hsgtView === "netbuy") {
      fetchGlobalFeatureParams("hsgt_flow", {
        view: "netbuy",
        period: hsgtPeriod,
        page_size: 60,
      });
    } else if (hsgtView === "top10") {
      const ch = hsgtChannel === "north" || hsgtChannel === "south" ? "hgt" : hsgtChannel;
      fetchGlobalFeatureParams("hsgt_flow", {
        view: "top10",
        channel: ch,
        page_size: 10,
      });
    } else {
      fetchGlobalFeatureParams("hsgt_flow", {
        view: "history",
        channel: hsgtChannel,
        page_size: 60,
      });
    }
  }, [activeTab, hsgtView, hsgtChannel, hsgtPeriod, fetchGlobalFeatureParams]);

  // 国家队持股：Tab 激活或切换视图时拉取（参数化）
  useEffect(() => {
    if (activeTab !== "nationalhold") return;
    fetchGlobalFeatureParams("national_hold", {
      view: nhView,
      page_size: 200,
    });
  }, [activeTab, nhView, fetchGlobalFeatureParams]);

  // 沪深港通持股：Tab 激活或切换视图/板块类型/通道时拉取（参数化）
  useEffect(() => {
    if (activeTab !== "hsghold") return;
    if (hsgHoldView === "south") {
      fetchGlobalFeatureParams("hsgt_hold", {
        view: "south",
        channel: hsgSouthChannel,
        page_size: 200,
      });
    } else if (hsgHoldView === "north") {
      fetchGlobalFeatureParams("hsgt_hold", {
        view: "north",
        channel: hsgNorthChannel,
        page_size: 200,
      });
    } else if (hsgHoldView === "org") {
      fetchGlobalFeatureParams("hsgt_hold", {
        view: "org",
        channel: hsgOrgChannel,
        page_size: 200,
      });
    } else {
      fetchGlobalFeatureParams("hsgt_hold", {
        view: "board",
        board_type: hsgBoardType,
        page_size: 200,
      });
    }
  }, [
    activeTab,
    hsgHoldView,
    hsgBoardType,
    hsgNorthChannel,
    hsgOrgChannel,
    hsgSouthChannel,
    fetchGlobalFeatureParams,
  ]);

  // 机构持仓股：Tab 激活或切换机构类型时拉取（参数化）
  useEffect(() => {
    if (activeTab !== "insthold") return;
    fetchGlobalFeatureParams("inst_hold_rank", {
      org_type: instOrgType,
      page_size: 200,
    });
  }, [activeTab, instOrgType, fetchGlobalFeatureParams]);

  // 限售解禁：Tab 激活或切换视图/周期/市场时拉取（参数化）
  useEffect(() => {
    if (activeTab !== "sharelift") return;
    const params: Record<string, unknown> = { view: liftView };
    if (liftView === "calendar") {
      params.period = liftPeriod;
      params.market = liftMarket;
      params.page_size = 60;
    } else if (liftView === "summary") {
      params.cycle = liftCycle;
    } else {
      params.page_size = 200;
    }
    fetchGlobalFeatureParams("share_lift", params);
  }, [activeTab, liftView, liftPeriod, liftMarket, liftCycle, fetchGlobalFeatureParams]);

  // 股东户数排行：Tab 激活或切换排序口径时拉取（参数化）
  useEffect(() => {
    if (activeTab !== "holdernum") return;
    fetchGlobalFeatureParams("holder_num_rank", {
      order: hnOrder,
      page_size: 200,
    });
  }, [activeTab, hnOrder, fetchGlobalFeatureParams]);

  // 打新收益率：Tab 激活或切换排序口径时拉取（参数化）
  useEffect(() => {
    if (activeTab !== "ipoyield") return;
    fetchGlobalFeatureParams("ipo_yield", {
      order: iyOrder,
      page_size: 200,
    });
  }, [activeTab, iyOrder, fetchGlobalFeatureParams]);

  // 龙虎统计：Tab 激活或切换统计周期时拉取（参数化）
  useEffect(() => {
    if (activeTab !== "lhbstats") return;
    fetchGlobalFeature("lhb_org_daily");
    fetchGlobalFeatureParams("lhb_org_seat", { cycle: lhbCycle });
    fetchGlobalFeatureParams("lhb_stock_statistic", { cycle: lhbCycle });
  }, [activeTab, lhbCycle, fetchGlobalFeature, fetchGlobalFeatureParams]);

  // Load stock trends when a stock is selected
  useEffect(() => {
    if (!selectedStock) return;
    let cancelled = false;
    api.getStockTrends(selectedStock.code).then((trends) => {
      if (!cancelled) setStockTrends(trends);
    }).catch(() => {
      if (!cancelled) setStockTrends([]);
    });
    return () => { cancelled = true; };
  }, [selectedStock]);

  const handleStockClick = useCallback((code: string) => {
    let name = code;
    const allRankings = [
      ...(data?.sh_gainers ?? []),
      ...(data?.sh_losers ?? []),
      ...(data?.sz_gainers ?? []),
      ...(data?.sz_losers ?? []),
    ];
    const found = allRankings.find((s) => s.code === code);
    if (found) name = found.name;
    setSelectedStock({ code, name });
    // Navigate to stock detail page
    const today = new Date().toISOString().split("T")[0];
    fetchMarketData(code, today).then(() => {
      navigateTo("market_data");
    });
  }, [data, fetchMarketData, navigateTo]);

  const declEnv = globalCache.get("ipo_declaration");
  const listEnv = globalCache.get("ipo_listing");
  const marginDetailEnv = globalCache.get("margin_detail");
  const marginStatEnv = globalCache.get("margin_market_stat");
  const marginIndustryEnv = globalCache.get("margin_industry");
  const calendarEnv = globalCache.get("investment_calendar");
  const seatEnv = globalCache.get("seat_activity");
  const stockActEnv = globalCache.get("stock_activity");
  const dividendEnv = globalCache.get("dividend_bonus");
  const analystEnv = globalCache.get("analyst_rating");
  const consensusEnv = globalCache.get("consensus_estimate");
  const instHoldEnv = globalCache.get("institutional_hold");
  const fundPurchaseEnv = globalCache.get("fund_purchase");
  const chainCatsEnv = globalCache.get("industry_chain_categories");
  const chainChainsEnv = globalCache.get("industry_chain_chains");
  const industryListEnv = globalCache.get("industry_list");
  const industryCommodityEnv = globalCache.get("industry_commodity");
  const macroGdpEnv = globalCache.get("macro_gdp");
  const macroCpiEnv = globalCache.get("macro_cpi");
  const macroPmiEnv = globalCache.get("macro_pmi");
  const macroRrrEnv = globalCache.get("macro_rrr");
  const macroCreditEnv = globalCache.get("macro_credit");
  const macroSupplyEnv = globalCache.get("macro_supply");
  const macroRetailEnv = globalCache.get("macro_retail");
  const macroIndustrialEnv = globalCache.get("macro_industrial");
  const macroInvestmentEnv = globalCache.get("macro_investment");
  const macroCustomsEnv = globalCache.get("macro_customs");
  const macroReservesEnv = globalCache.get("macro_reserves");
  const macroFiscalIncomeEnv = globalCache.get("macro_fiscal_income");
  const macroTaxEnv = globalCache.get("macro_tax");
  const macroBoomIndexEnv = globalCache.get("macro_boom_index");
  const macroConfidenceEnv = globalCache.get("macro_consumer_confidence");
  const macroGoodsIndexEnv = globalCache.get("macro_goods_index");
  const macroForexDepositEnv = globalCache.get("macro_forex_deposit");
  const macroForexLoanEnv = globalCache.get("macro_forex_loan");
  const macroFdiEnv = globalCache.get("macro_fdi");
  const macroHousePriceEnv = globalCache.get("macro_house_price");
  const macroLprEnv = globalCache.get("macro_lpr");
  const macroTreasuryYieldEnv = globalCache.get("macro_treasury_yield");
  const macroOilPriceEnv = globalCache.get("macro_oil_price");
  const macroOilAdjustEnv = globalCache.get("macro_oil_adjust");

  // 「行情」Tab 自带数据源，不被市场全景的 loading/error 阻塞。
  const bypassOverviewGate = activeTab === "stocklist";

  if (loading && !data && !bypassOverviewGate) {
    return (
      <div className="flex items-center justify-center h-full gap-2 text-[#787B86] text-sm">
        <Loader2 size={16} className="animate-spin" />
        加载市场数据…
      </div>
    );
  }

  if (error && !data && !bypassOverviewGate) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-3">
        <span className="text-sm text-[#F23645]">✕ {error}</span>
        <button onClick={fetchData} className="text-xs text-[#2962FF] hover:underline flex items-center gap-1">
          <RefreshCw size={12} /> 重试
        </button>
      </div>
    );
  }

  if (!data && !bypassOverviewGate) return null;

  return (
    <div className="h-full flex flex-col bg-[#0D1117]">
      {/* Secondary Tab Bar */}
      <div className="flex items-center gap-0 border-b border-[#1E222D] px-2 bg-[#131722] overflow-x-auto whitespace-nowrap scrollbar-thin scrollbar-thumb-[#2A2E39]">
        {MARKET_TABS.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`px-4 py-2 text-[12px] transition-colors ${
              activeTab === tab.key
                ? "text-[#2962FF] border-b-2 border-[#2962FF] font-medium"
                : "text-[#787B86] hover:text-[#D1D4DC]"
            }`}
          >
            {tab.label}
          </button>
        ))}
        <span className="ml-auto text-[10px] text-[#4C525E] pr-2">{data?.timestamp ?? ""}</span>
      </div>

      {/* Tab Content */}
      {activeTab === "stocklist" && (
        <div className="flex-1 min-h-0">
          <StockListPanel onStockClick={handleStockClick} />
        </div>
      )}

      {activeTab === "overview" && data && (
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
                  onStockClick={handleStockClick}
                />
              </div>
              <div className="flex-1 min-h-0">
                <StockRankingPanel
                  title="深证A股"
                  gainers={data.sz_gainers}
                  losers={data.sz_losers}
                  onStockClick={handleStockClick}
                />
              </div>
            </div>
            <div className="flex-1 min-w-0">
              <BoardRankingTable
                boards={data.boards}
                onBoardClick={(code) => handleStockClick(code)}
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
      )}

      {activeTab === "ipo" && (
        <IpoCenterPanel
          declarationData={declEnv?.data as unknown as IpoDeclarationData}
          listingData={listEnv?.data as unknown as IpoListingData}
          declarationMd={declEnv?.raw_md ?? ""}
          listingMd={listEnv?.raw_md ?? ""}
        />
      )}

      {activeTab === "margin" && (
        <div className="h-full flex flex-col">
          <div className="flex-1 min-h-0">
            <MarginTradingPanel
              data={marginDetailEnv?.data}
              rawMd={marginDetailEnv?.raw_md ?? ""}
              feature="margin_detail"
            />
          </div>
          <div className="h-[200px] border-t border-[#1E222D]">
            <MarginTradingPanel
              data={marginStatEnv?.data}
              rawMd={marginStatEnv?.raw_md ?? ""}
              feature="margin_market_stat"
            />
          </div>
          <div className="flex-1 min-h-0 border-t border-[#1E222D]">
            <MarginTradingPanel
              data={marginIndustryEnv?.data}
              rawMd={marginIndustryEnv?.raw_md ?? ""}
              feature="margin_industry"
            />
          </div>
        </div>
      )}

      {activeTab === "calendar" && (
        calendarEnv ? (
          <InvestmentCalendarPanel
            data={calendarEnv.data as unknown as InvestmentCalendarData}
            rawMd={calendarEnv.raw_md ?? ""}
          />
        ) : (
          <div className="flex items-center justify-center h-full text-[#787B86] text-xs">加载中…</div>
        )
      )}

      {activeTab === "dragon" && (
        <div className="h-full flex flex-col">
          <div className="flex-1 min-h-0 border-b border-[#1E222D]">
            <SeatActivityPanel
              data={seatEnv?.data as Record<string, unknown> | undefined}
              rawMd={seatEnv?.raw_md ?? ""}
            />
          </div>
          <div className="flex-1 min-h-0">
            <StockActivityPanel
              data={stockActEnv?.data as Record<string, unknown> | undefined}
              rawMd={stockActEnv?.raw_md ?? ""}
            />
          </div>
        </div>
      )}

      {activeTab === "lhbstats" && (
        <div className="h-full min-h-0">
          <LhbStatPanel
            daily={globalCache.get("lhb_org_daily")?.data}
            dailyRawMd={globalCache.get("lhb_org_daily")?.raw_md ?? ""}
            seat={globalCache.get("lhb_org_seat")?.data}
            seatRawMd={globalCache.get("lhb_org_seat")?.raw_md ?? ""}
            stockStat={globalCache.get("lhb_stock_statistic")?.data}
            stockStatRawMd={globalCache.get("lhb_stock_statistic")?.raw_md ?? ""}
            cycle={lhbCycle}
            onCycleChange={setLhbCycle}
          />
        </div>
      )}

      {activeTab === "block_trade" && (
        <div className="h-full flex flex-col">
          <div className="flex-1 min-h-0 border-b border-[#1E222D]">
            <BlockTradePanel
              data={globalCache.get("block_trade_detail")?.data}
              rawMd={globalCache.get("block_trade_detail")?.raw_md ?? ""}
            />
          </div>
          <div className="flex-1 min-h-0 border-b border-[#1E222D]">
            <BlockTradePanel
              data={globalCache.get("block_trade_industry")?.data}
              rawMd={globalCache.get("block_trade_industry")?.raw_md ?? ""}
            />
          </div>
          <div className="flex-1 min-h-0">
            <BlockTradePanel
              data={globalCache.get("block_trade_market_stat")?.data}
              rawMd={globalCache.get("block_trade_market_stat")?.raw_md ?? ""}
            />
          </div>
        </div>
      )}

      {activeTab === "dividend" && (
        <div className="h-full min-h-0">
          <DividendBonusPanel data={dividendEnv?.data} rawMd={dividendEnv?.raw_md ?? ""} />
        </div>
      )}

      {activeTab === "earnings" && (
        <div className="h-full flex flex-col">
          <div className="flex-1 min-h-0 border-b border-[#1E222D]">
            <EarningsForecastPanel
              data={globalCache.get("earnings_forecast")?.data}
              rawMd={globalCache.get("earnings_forecast")?.raw_md ?? ""}
            />
          </div>
          <div className="flex-1 min-h-0">
            <EarningsForecastPanel
              data={globalCache.get("earnings_express")?.data}
              rawMd={globalCache.get("earnings_express")?.raw_md ?? ""}
            />
          </div>
        </div>
      )}

      {activeTab === "analyst" && (
        <div className="h-full flex flex-col">
          <div className="flex-1 min-h-0 border-b border-[#1E222D]">
            <AnalystRatingPanel data={analystEnv?.data} rawMd={analystEnv?.raw_md ?? ""} />
          </div>
          <div className="flex-1 min-h-0">
            <ConsensusEstimatePanel
              data={consensusEnv?.data}
              rawMd={consensusEnv?.raw_md ?? ""}
              ticker="000000"
            />
          </div>
        </div>
      )}

      {activeTab === "institutional" && (
        <div className="h-full min-h-0">
          <InstitutionalHoldPanel data={instHoldEnv?.data} rawMd={instHoldEnv?.raw_md ?? ""} />
        </div>
      )}

      {activeTab === "fundflow" && (
        <div className="h-full min-h-0">
          <FundFlowPanel
            industry={globalCache.get("industry_fund_flow")?.data}
            concept={globalCache.get("concept_fund_flow")?.data}
            industryRawMd={globalCache.get("industry_fund_flow")?.raw_md ?? ""}
            conceptRawMd={globalCache.get("concept_fund_flow")?.raw_md ?? ""}
            market={globalCache.get("market_fund_flow_hist")?.data}
            marketRawMd={globalCache.get("market_fund_flow_hist")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "pledge" && (
        <div className="h-full min-h-0">
          <PledgePanel
            market={globalCache.get("pledge_market")?.data}
            industry={globalCache.get("pledge_industry")?.data}
            stock={globalCache.get("pledge_stock")?.data}
            marketRawMd={globalCache.get("pledge_market")?.raw_md ?? ""}
            industryRawMd={globalCache.get("pledge_industry")?.raw_md ?? ""}
            stockRawMd={globalCache.get("pledge_stock")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "buyback" && (
        <div className="h-full min-h-0">
          <BuybackPanel
            data={globalCache.get("buyback")?.data}
            rawMd={globalCache.get("buyback")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "insider" && (
        <div className="h-full min-h-0">
          <InsiderChangePanel
            data={globalCache.get("insider_change_chart")?.data}
            rawMd={globalCache.get("insider_change_chart")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "convert" && (
        <div className="h-full min-h-0">
          <ConvertBondPanel
            data={globalCache.get("convert_bond_list")?.data}
            rawMd={globalCache.get("convert_bond_list")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "goodwill" && (
        <div className="h-full min-h-0">
          <GoodwillPanel
            market={globalCache.get("goodwill_market")?.data}
            industry={globalCache.get("goodwill_industry")?.data}
            stock={globalCache.get("goodwill_stock")?.data}
            predict={globalCache.get("goodwill_predict")?.data}
            marketRawMd={globalCache.get("goodwill_market")?.raw_md ?? ""}
            industryRawMd={globalCache.get("goodwill_industry")?.raw_md ?? ""}
            stockRawMd={globalCache.get("goodwill_stock")?.raw_md ?? ""}
            predictRawMd={globalCache.get("goodwill_predict")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "refinance" && (
        <div className="h-full min-h-0">
          <RefinancePanel
            seo={globalCache.get("seo_detail")?.data}
            rights={globalCache.get("rights_issue")?.data}
            seoRawMd={globalCache.get("seo_detail")?.raw_md ?? ""}
            rightsRawMd={globalCache.get("rights_issue")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "suspend" && (
        <div className="h-full min-h-0">
          <SuspendResumePanel
            data={globalCache.get("suspend_resume")?.data}
            rawMd={globalCache.get("suspend_resume")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "invest" && (
        <div className="h-full min-h-0">
          <StockInvestmentPanel
            data={globalCache.get("stock_investment")?.data}
            rawMd={globalCache.get("stock_investment")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "limitpool" && (
        <div className="h-full min-h-0">
          <LimitPoolPanel
            zt={globalCache.get("zt_pool")?.data}
            dt={globalCache.get("dt_pool")?.data}
            zb={globalCache.get("zb_pool")?.data}
            qs={globalCache.get("qs_pool")?.data}
            cx={globalCache.get("cx_pool")?.data}
            ztRawMd={globalCache.get("zt_pool")?.raw_md ?? ""}
            dtRawMd={globalCache.get("dt_pool")?.raw_md ?? ""}
            zbRawMd={globalCache.get("zb_pool")?.raw_md ?? ""}
            qsRawMd={globalCache.get("qs_pool")?.raw_md ?? ""}
            cxRawMd={globalCache.get("cx_pool")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "stockcomment" && (
        <div className="h-full min-h-0">
          <StockCommentPanel
            data={globalCache.get("stock_comment")?.data}
            rawMd={globalCache.get("stock_comment")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "indexconst" && (
        <div className="h-full min-h-0">
          <IndexConstituentsPanel
            data={globalCache.get("index_constituents")?.data}
            rawMd={globalCache.get("index_constituents")?.raw_md ?? ""}
            indexType={indexType}
            onIndexChange={setIndexType}
          />
        </div>
      )}

      {activeTab === "concerted" && (
        <div className="h-full min-h-0">
          <ConcertedActionPanel
            data={globalCache.get("concerted_action")?.data}
            rawMd={globalCache.get("concerted_action")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "changerank" && (
        <div className="h-full min-h-0">
          <HolderChangeRankPanel
            data={globalCache.get("holder_change_rank")?.data}
            rawMd={globalCache.get("holder_change_rank")?.raw_md ?? ""}
            kind={changeKind}
            direction={changeDir}
            period={changePeriod}
            onKindChange={setChangeKind}
            onDirectionChange={setChangeDir}
            onPeriodChange={setChangePeriod}
          />
        </div>
      )}

      {activeTab === "hsgt" && (
        <div className="h-full min-h-0">
          <HsgtFlowPanel
            data={globalCache.get("hsgt_flow")?.data}
            rawMd={globalCache.get("hsgt_flow")?.raw_md ?? ""}
            view={hsgtView}
            channel={hsgtChannel}
            period={hsgtPeriod}
            onViewChange={setHsgtView}
            onChannelChange={setHsgtChannel}
            onPeriodChange={setHsgtPeriod}
          />
        </div>
      )}

      {activeTab === "nationalhold" && (
        <div className="h-full min-h-0">
          <NationalHoldPanel
            data={globalCache.get("national_hold")?.data}
            rawMd={globalCache.get("national_hold")?.raw_md ?? ""}
            view={nhView}
            onViewChange={setNhView}
          />
        </div>
      )}

      {activeTab === "hsghold" && (
        <div className="h-full min-h-0">
          <HsgtHoldPanel
            data={globalCache.get("hsgt_hold")?.data}
            rawMd={globalCache.get("hsgt_hold")?.raw_md ?? ""}
            view={hsgHoldView}
            boardType={hsgBoardType}
            channel={
              hsgHoldView === "north"
                ? hsgNorthChannel
                : hsgHoldView === "org"
                  ? hsgOrgChannel
                  : hsgSouthChannel
            }
            onViewChange={setHsgHoldView}
            onBoardTypeChange={setHsgBoardType}
            onChannelChange={(c) => {
              if (hsgHoldView === "north") setHsgNorthChannel(c);
              else if (hsgHoldView === "org") setHsgOrgChannel(c);
              else setHsgSouthChannel(c);
            }}
          />
        </div>
      )}

      {activeTab === "insthold" && (
        <div className="h-full min-h-0">
          <InstHoldRankPanel
            data={globalCache.get("inst_hold_rank")?.data}
            rawMd={globalCache.get("inst_hold_rank")?.raw_md ?? ""}
            orgType={instOrgType}
            onOrgTypeChange={setInstOrgType}
          />
        </div>
      )}

      {activeTab === "sharelift" && (
        <div className="h-full min-h-0">
          <ShareLiftPanel
            data={globalCache.get("share_lift")?.data}
            rawMd={globalCache.get("share_lift")?.raw_md ?? ""}
            view={liftView}
            onViewChange={setLiftView}
            period={liftPeriod}
            onPeriodChange={setLiftPeriod}
            market={liftMarket}
            onMarketChange={setLiftMarket}
            cycle={liftCycle}
            onCycleChange={setLiftCycle}
          />
        </div>
      )}

      {activeTab === "holdernum" && (
        <div className="h-full min-h-0">
          <HolderNumRankPanel
            data={globalCache.get("holder_num_rank")?.data}
            rawMd={globalCache.get("holder_num_rank")?.raw_md ?? ""}
            order={hnOrder}
            onOrderChange={setHnOrder}
          />
        </div>
      )}

      {activeTab === "ipoyield" && (
        <div className="h-full min-h-0">
          <IpoYieldPanel
            data={globalCache.get("ipo_yield")?.data}
            rawMd={globalCache.get("ipo_yield")?.raw_md ?? ""}
            order={iyOrder}
            onOrderChange={setIyOrder}
          />
        </div>
      )}

      {activeTab === "lending" && (
        <div className="h-full min-h-0">
          <LendingPanel
            monthly={globalCache.get("lending_monthly")?.data}
            rate={globalCache.get("lending_rate")?.data}
            monthlyRawMd={globalCache.get("lending_monthly")?.raw_md ?? ""}
            rateRawMd={globalCache.get("lending_rate")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "options" && (
        <div className="h-full min-h-0">
          <OptionBillboardPanel
            data={globalCache.get("option_billboard")?.data}
            rawMd={globalCache.get("option_billboard")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "wealth" && (
        <div className="h-full min-h-0">
          <WealthPanel
            detail={globalCache.get("wealth_mgmt")?.data}
            stat={globalCache.get("wealth_mgmt_stat")?.data}
            detailRawMd={globalCache.get("wealth_mgmt")?.raw_md ?? ""}
            statRawMd={globalCache.get("wealth_mgmt_stat")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "events" && (
        <div className="h-full min-h-0">
          <EventsPanel
            contract={globalCache.get("major_contract")?.data}
            mna={globalCache.get("mna_activity")?.data}
            contractRawMd={globalCache.get("major_contract")?.raw_md ?? ""}
            mnaRawMd={globalCache.get("mna_activity")?.raw_md ?? ""}
          />
        </div>
      )}

      {activeTab === "stats" && (
        <MarketTablePanel
          rawMd={globalCache.get("market_statistics")?.raw_md ?? ""}
          tables={[
            {
              title: "市场规模统计",
              accent: "#2962FF",
              items: (globalCache.get("market_statistics")?.data as any)?.scale?.items ?? [],
              columns: [
                { key: "exchange", label: "交易所", unit: "text", format: "text" },
                { key: "listed_stocks", label: "上市股票数", unit: "count", format: "int" },
                { key: "listed_companies", label: "上市公司数", unit: "count", format: "int" },
                { key: "market_cap_yi", label: "市价总值(亿)", unit: "亿元", format: "float2" },
                { key: "float_cap_yi", label: "流通市值(亿)", unit: "亿元", format: "float2" },
                { key: "float_shares_yi", label: "流通股本(亿股)", unit: "亿股", format: "float2" },
                { key: "pe_avg", label: "平均市盈率", unit: "ratio", format: "float2" },
                { key: "pe_star", label: "科创板市盈率", unit: "ratio", format: "float2" },
              ],
            },
            {
              title: "成交概况（品种分类）",
              accent: "#26A69A",
              items: (globalCache.get("market_statistics")?.data as any)?.turnover?.items ?? [],
              columns: [
                { key: "market", label: "市场", unit: "text", format: "text" },
                { key: "variety", label: "品种", unit: "text", format: "text" },
                { key: "count", label: "数量", unit: "count", format: "int" },
                { key: "amount_yi", label: "成交金额(亿)", unit: "亿元", format: "float2" },
              ],
            },
            {
              title: "投资者情况（中国结算月度）",
              accent: "#FF9800",
              items: (globalCache.get("market_statistics")?.data as any)?.investors?.items ?? [],
              columns: [
                { key: "month", label: "月份", unit: "text", format: "text" },
                { key: "new_investors_wan", label: "新增投资者(万)", unit: "count", format: "float2" },
                { key: "total_investors_wan", label: "期末总量(万)", unit: "count", format: "float2" },
                { key: "a_account_wan", label: "A股账户(万)", unit: "count", format: "float2" },
                { key: "total_cap_yi", label: "沪深总市值(亿)", unit: "亿元", format: "float2" },
                { key: "avg_cap_wan", label: "户均市值(万)", unit: "万元", format: "float2" },
              ],
            },
          ]}
        />
      )}

      {activeTab === "survey" && (
        <MarketTablePanel
          rawMd={globalCache.get("survey_interaction")?.raw_md ?? ""}
          tables={[
            {
              title: "调研互动（机构调研统计）",
              accent: "#E040FB",
              items: (globalCache.get("survey_interaction")?.data as any)?.items ?? [],
              columns: [
                { key: "code", label: "代码", unit: "text", format: "text" },
                { key: "name", label: "简称", unit: "text", format: "text" },
                { key: "industry", label: "所属行业", unit: "text", format: "text" },
                { key: "last_survey_date", label: "最新调研日", unit: "date", format: "date" },
                { key: "survey_1m", label: "近一月调研", unit: "count", format: "int" },
                { key: "survey_3m", label: "近三月调研", unit: "count", format: "int" },
                { key: "survey_6m", label: "近半年调研", unit: "count", format: "int" },
                { key: "inst_1m", label: "近一月机构", unit: "count", format: "int" },
                { key: "inst_3m", label: "近三月机构", unit: "count", format: "int" },
                { key: "inst_6m", label: "近半年机构", unit: "count", format: "int" },
                { key: "price", label: "最新价", unit: "元", format: "float2" },
                { key: "change_pct", label: "涨跌幅", unit: "percent", format: "float2" },
              ],
            },
            {
              title: "机构调研明细（东财 RPT_ORG_SURVEY）",
              accent: "#AB47BC",
              items: (globalCache.get("org_survey")?.data as any)?.items ?? [],
              columns: [
                { key: "code", label: "代码", unit: "text", format: "text" },
                { key: "name", label: "简称", unit: "text", format: "text" },
                { key: "org", label: "调研机构", unit: "text", format: "text" },
                { key: "org_type", label: "机构类型", unit: "text", format: "text" },
                { key: "survey_date", label: "调研日期", unit: "date", format: "date" },
                { key: "notice_date", label: "公告日期", unit: "date", format: "date" },
                { key: "receive_way", label: "接待方式", unit: "text", format: "text" },
                { key: "receive_place", label: "接待地点", unit: "text", format: "text" },
              ],
            },
          ]}
        />
      )}

      {activeTab === "reference" && (
        <div className="h-full flex flex-col">
          <div className="flex-1 min-h-0 border-b border-[#1E222D] flex flex-col">
            <DataSourceNotice kind="partial">
              数据源：深交所-名称变更（简称变更 7482 行 / 全称变更 1762 行，已实测）。仅覆盖深市证券，沪市更名不在该源中。
            </DataSourceNotice>
            <div className="flex-1 min-h-0">
              <ReferenceChangesPanel
                title="公司更名记录"
                accent="#2962FF"
                columns={NAME_CHANGE_COLUMNS}
                data={globalCache.get("company_name_changes")?.data}
                rawMd={globalCache.get("company_name_changes")?.raw_md ?? ""}
              />
            </div>
          </div>
          <div className="flex-1 min-h-0 flex flex-col">
            <DataSourceNotice kind="partial">
              ST 变更由深交所简称变更记录派生（变更后含 ST → 实施，变更前含 → 撤销）。仅覆盖深市证券；沪市 ST 变更不在该源中。
            </DataSourceNotice>
            <div className="flex-1 min-h-0">
              <ReferenceChangesPanel
                title="实施 / 撤销 ST"
                accent="#FF9800"
                columns={ST_CHANGE_COLUMNS}
                data={globalCache.get("st_changes")?.data}
                rawMd={globalCache.get("st_changes")?.raw_md ?? ""}
              />
            </div>
          </div>
        </div>
      )}

      {activeTab === "neeq" && (
        <div className="h-full overflow-y-auto">
          <DataSourceNotice kind="unavailable">
            三板异常交易暂无公开 API 数据源（东财 datacenter 已探测无对应 reportName）。
          </DataSourceNotice>
          {globalCache.get("neeq_abnormal_trade")?.raw_md ? (
            <MarkdownRenderer markdown={globalCache.get("neeq_abnormal_trade")!.raw_md} className="p-3" />
          ) : (
            <div className="flex items-center justify-center h-full text-[#787B86] text-xs">加载中…</div>
          )}
        </div>
      )}

      {activeTab === "futures" && (
        <FuturesPositionPanel
          data={globalCache.get("futures_position")?.data}
          rawMd={globalCache.get("futures_position")?.raw_md ?? ""}
        />
      )}

      {activeTab === "hk" && (
        <div className="h-full flex flex-col">
          <DataSourceNotice kind="partial">
            数据源：阿斯达克 aastocks 新股频道（2026-09-28 换源，已实测验证为港股代码）。覆盖招股中 + 近期已上市概览，非完整招股书数据；东财港股新股页已下线（404）。
          </DataSourceNotice>
          <div className="flex-1 min-h-0">
            <HkIpoPanel
              data={globalCache.get("hk_ipo")?.data}
              rawMd={globalCache.get("hk_ipo")?.raw_md ?? ""}
            />
          </div>
        </div>
      )}

      {activeTab === "us" && (
        <div className="h-full overflow-y-auto">
          <DataSourceNotice kind="unavailable">
            美股 IPO 暂无公开 API 数据源（东财 datacenter 已探测无对应 reportName）。
          </DataSourceNotice>
          {globalCache.get("us_ipo")?.raw_md ? (
            <MarkdownRenderer markdown={globalCache.get("us_ipo")!.raw_md} className="p-3" />
          ) : (
            <div className="flex items-center justify-center h-full text-[#787B86] text-xs">加载中…</div>
          )}
        </div>
      )}

      {/* 基金数据 */}
      {activeTab === "fund" && (
        <FundDataPanel
          data={fundPurchaseEnv?.data as unknown as FundPurchaseData}
          rawMd={fundPurchaseEnv?.raw_md ?? ""}
        />
      )}

      {/* 产业链 */}
      {activeTab === "chain" && (
        <IndustryChainPanel
          data={
            chainCatsEnv || chainChainsEnv
              ? ({
                  categories: chainCatsEnv?.data,
                  chains: chainChainsEnv?.data,
                } as unknown as IndustryChainData)
              : undefined
          }
          rawMd={chainCatsEnv?.raw_md ?? chainChainsEnv?.raw_md ?? ""}
        />
      )}

      {/* 行业数据 */}
      {activeTab === "industry" && (
        <IndustryDataPanel
          data={
            industryListEnv || industryCommodityEnv
              ? ({
                  list: industryListEnv?.data,
                  commodity: industryCommodityEnv?.data,
                } as unknown as IndustryDataOverview)
              : undefined
          }
          rawMd={industryListEnv?.raw_md ?? industryCommodityEnv?.raw_md ?? ""}
        />
      )}

      {/* 宏观分析 */}
      {activeTab === "macro" && (
        <>
          <div className="h-[180px] flex-shrink-0 min-h-0">
            <MacroOverviewPanel
              data={globalCache.get("macro_overview")?.data}
              rawMd={globalCache.get("macro_overview")?.raw_md ?? ""}
            />
          </div>
          <div className="flex-1 min-h-0">
            <MacroAnalysisPanel
              data={macroGdpEnv?.data as unknown as MacroAnalysisData}
              rawMd={macroGdpEnv?.raw_md ?? ""}
              cpiData={macroCpiEnv?.data}
              pmiData={macroPmiEnv?.data}
              rrrData={macroRrrEnv?.data}
              creditData={macroCreditEnv?.data}
              supplyData={macroSupplyEnv?.data}
              retailData={macroRetailEnv?.data}
              industrialData={macroIndustrialEnv?.data}
              investmentData={macroInvestmentEnv?.data}
              customsData={macroCustomsEnv?.data}
              reservesData={macroReservesEnv?.data}
              fiscalIncomeData={macroFiscalIncomeEnv?.data}
              taxData={macroTaxEnv?.data}
              boomIndexData={macroBoomIndexEnv?.data}
              confidenceData={macroConfidenceEnv?.data}
              goodsIndexData={macroGoodsIndexEnv?.data}
              forexDepositData={macroForexDepositEnv?.data}
              forexLoanData={macroForexLoanEnv?.data}
              fdiData={macroFdiEnv?.data}
              housePriceData={macroHousePriceEnv?.data}
              lprData={macroLprEnv?.data}
              treasuryYieldData={macroTreasuryYieldEnv?.data}
              oilPriceData={macroOilPriceEnv?.data}
              oilAdjustData={macroOilAdjustEnv?.data}
            />
          </div>
        </>
      )}
    </div>
  );
}
