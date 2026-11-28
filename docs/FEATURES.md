# TradingAgents 功能文档（对标东方财富 + 通达信）

> **文档定位**：本手册从**使用者视角**完整描述平台功能。行情看盘/画线/选股等**交互层**对标通达信（TDX）；**A股数据侧**（§8 特色数据）对标东方财富数据中心口径（Phase 13–14 收敛后的 EM 对照表见 §8）。
> 架构与接口实现细节见设计文档 [`2026-08-29-tdx-style-platform-design.md`](specs/2026-08-29-tdx-style-platform-design.md)；数据侧建设方案见 [`2026-09-27-eastmoney-aligned-platform-plan.md`](specs/2026-09-27-eastmoney-aligned-platform-plan.md)。
>
> **状态标记**：✅ 完整可用 ｜ ⚠️ 部分实现 ｜ 📋 仅后端 API（无界面）｜ 📱 仅前端（无后端）

---

## 目录

1. [概述与功能地图](#1-概述与功能地图)
2. [行情看盘](#2-行情看盘)
3. [K线与技术分析](#3-k线与技术分析)
4. [智能选股](#4-智能选股)
5. [预警系统](#5-预警系统)
6. [模拟交易与组合管理](#6-模拟交易与组合管理)
7. [策略回测](#7-策略回测)
8. [A股特色数据](#8-a股特色数据)
9. [AI 多智能体分析](#9-ai-多智能体分析)
10. [数据源与缓存](#10-数据源与缓存)
11. [API 接口总览](#11-api-接口总览)
12. [通达信功能对照表](#12-通达信功能对照表)
13. [已知差距与后续路线](#13-已知差距与后续路线)

---

## 1. 概述与功能地图

TradingAgents 是一套**「AI 多智能体分析 + 通达信式看盘工具」**二合一的股票分析平台：

- **看盘侧**对标通达信：K线多周期、技术指标、画线工具、选股器、预警、模拟炒股、A股特色数据（筹码/龙虎榜/北向等）。
- **分析侧**是通达信没有的：多智能体（4 分析师 + 多轮辩论）AI 研究，产出结构化交易决策报告，并支持把 AI 决策直接送入回测。

### 功能目录树（对标通达信菜单）

```
TradingAgents
├── 市场全景图（Phase 8 规划）
│   ├── 三大指数分时图（上证/深证/创业板）
│   ├── 涨跌幅排行（上证A股/深证A股 Top10）
│   ├── 板块排行（行业/概念/风格/地区）
│   ├── 24小时滚动资讯
│   └── 市场宽度统计（涨跌家数/成交额）
├── 行情看盘
│   ├── 实时行情（A股批量 / 全球）
│   ├── 自选股分组管理
│   ├── 周期切换（1分钟 ~ 年线，共13种）
│   └── 多图布局（1×1 / 1×2 / 2×2）
├── 技术分析
│   ├── K线图（前复权，MA 叠加，十字光标）
│   ├── 技术指标（25 种，参数可调）
│   ├── 画线工具（15 种，撤销/重做）
│   ├── K线复盘（逐根回放）
│   └── 自动信号检测（MACD/RSI/KDJ）
├── 智能选股
│   ├── 条件选股（50 个字段 × 10 种运算符）
│   ├── 预设模板（10 套）
│   └── 自然语言选股
├── 预警系统
│   ├── 价格预警（桌面通知）
│   └── 信号引擎预警
├── 交易工具
│   ├── 模拟炒股（组合管理）
│   ├── 绩效分析（Sharpe/回撤/胜率）
│   └── 策略回测（akquant）
├── A股特色数据
│   ├── 筹码分布 ｜ 龙虎榜 ｜ 北向资金
│   ├── 概念板块 ｜ 盈利预测 ｜ 解禁日历
│   └── 人气榜 ｜ 行业对比 ｜ 三大报表
├── AI 智能分析（核心差异功能）
│   ├── 多智能体研究（市场/情绪/新闻/基本面）
│   ├── 多 LLM 平台配置
│   └── 报告可视化 + 决策回测
└── 数据管理
    ├── 6 大数据源路由
    ├── SQLite 本地缓存
    └── 断点续析
```

---

## 2. 行情看盘

### 2.1 实时行情 ✅

- **功能**：批量获取股票实时报价（价格、涨跌幅、成交量、买卖五档）。
- **数据源**：A股走腾讯批量行情接口；全球标的走 yfinance。
- **使用方式**：
  - GUI：主图表页自动刷新（`useRealtimePrices`），自选股面板同步显示。
  - API：`POST /api/realtime-prices`（批量）；`WS /ws/realtime`（推送）。
- **后端模块**：`tradingagents/data_center/center.py` → `DataCenter.get_realtime()`。

### 2.2 自选股分组 📱

- **功能**：右侧自选股侧栏，支持多分组管理，点击直接切换主图标的；分组存本地（localStorage），重启不丢。
- **使用方式**：GUI → 图表页右侧 `WatchlistPanel`，右键/按钮添加、移动、删除。
- **对标通达信**：自选股板块（06 视图）。
- **说明**：纯前端实现，未同步到后端。

### 2.3 周期切换 ✅

- **功能**：13 种K线周期，覆盖分钟线到长线：

| 分组 | 周期 |
|------|------|
| 分钟线 | 1m、2m、3m、5m、15m、30m、60m |
| 日线以上 | 日线、周线、月线、季线、年线 |
| 其他 | 全部历史（ALL） |

- **使用方式**：GUI → 图表上方 `TimeframeSelector` 一键切换；支持中文标签模糊匹配（如"日线"、"周线"）。
- **后端模块**：`chart_engine/timeframes.py` → `Timeframe` 枚举 + `TIMEFRAME_REGISTRY`。

### 2.4 多图布局 ✅

- **功能**：主图区支持 1×1（单图）、1×2（双图并排）、2×2（四图同屏）布局，每个窗格独立周期/指标/标的。
- **使用方式**：GUI → 图表页布局切换按钮（`MultiChartLayout`）。
- **对标通达信**：多窗口组合视图。

### 2.5 全市场行情列表 ✅

- **功能**：A 股约 5,225 只行情列表（服务端搜索/市场/板块筛选/13 列排序/分页，Phase 17.32）；
  **港股约 1.76 万只（主板/创业板/基金REITs/牛熊证/涡轮五板块，Phase 17.37/17.39 全量拉取复核）** 与
  **美股约 1.39 万只（NYSE/NASDAQ/AMEX 三所，Phase 17.37/17.69 全量拉取复核：NASDAQ 2940 + AMEX 4897）** 行情列表同契约接入；
  **全球指数概览条（Phase 17.39）**：A 股四指数（上证/深证成指/沪深300/科创50）+
  港股三指数（恒生/国企/恒生科技）+ 美股三大指数（道琼斯/纳斯达克/标普500）。
- **数据源**：A 股走腾讯批量行情；港美股 = push2 clist 代码全集（磁盘日缓存，CDN 拒连期
  空态自愈，`complete` 标记择优保留）+ 腾讯 `r_hk`/`us` 批量行情（与 A 股同字段布局，
  实测互证）；全球指数 = 腾讯指数代码（`sh000001`/`hkHSI`/`usDJI` 等 10 个，
  2026-11-17 美股盘中实测 ✓；日经/富时/DAX 等腾讯无对应代码 → 不暴露留档）。
- **使用方式**：GUI → 市场页「行情」Tab（A 股）/「港股」「美股」Tab（港美股，
  顶部全球指数概览条 60s 轮询）。
- **API**：`GET /api/stock-list`（A 股）；`GET /api/global-quotes?market=hk|us`（港美股）；
  `GET /api/global-indices`（全球指数）。
- **后端模块**：`tradingagents/dataflows/a_stock/market_quotes.py`；
  `tradingagents/dataflows/a_stock/global_quotes.py`（港美股 + 全球指数，IP 直连降级同款）。

### 2.6 板块资金流历史 ✅

- **功能**：行业/概念板块（东财体系 行业 496 + 概念 554）逐日主力/超大单/大单/中单/
  小单净流入与占比时序（与个股、大盘资金流历史同构 13 列，恒等式互证），板块名称
  模糊匹配 → BK 代码（clist 全集内存缓存 1h）。
- **数据源**：push2 clist 板块全集（`m:90+t:2`/`m:90+t:3`）+ push2his `fflow/daykline`
  （`secid=90.BKxxxx`，与个股/大盘同一 endpoint，IP 直连降级同款）。
- **使用方式**：GUI → 市场页「资金」Tab「板块历史」子页签（行业/概念切换 + 板块名称输入，
  回车/失焦确认；缺省「半导体」）。
- **API**：`POST /api/astock-features`，`feature=board_fund_flow_hist`，
  `params={kind: industry|concept, board: 板块名, days: 60}`。
- **后端模块**：`tradingagents/dataflows/a_stock/fund_flow_hist.py` → `get_board_fund_flow_hist`。

---

## 3. K线与技术分析

### 3.1 K线图 ✅

- **功能**：ECharts 蜡烛图，默认前复权（qfq），叠加 MA 均线、成交量副图；十字光标联动显示 OHLC 与指标数值；支持截图导出（PNG）。
- **使用方式**：GUI → 主图表区 `TradingViewChart`；头部 `ChartHeader` 显示代码/现价/涨跌幅。
- **对标通达信**：K线图（主图）。

### 3.2 技术指标（25 种）✅

所有指标集中在 `INDICATOR_LIBRARY`，分三类：

| 类别 | 指标 | 数量 |
|------|------|------|
| **主图叠加** | MA、EMA、BOLL（布林带）、SAR（抛物线）、ATR（真实波幅） | 5 |
| **副图摆动** | MACD、RSI、KDJ、WR（威廉）、CCI、DMI（+ADX）、TRIX、DMA、ROC、MTM、BIAS、ASI、EMV、ARBR、CR、DMIADX | 16 |
| **量能类** | VR（成交量比率）、OBV（能量潮）、VWAP（量价均线）、MV（均量） | 4 |

- **参数可调**：每个指标带默认参数与合法参数区间，GUI 中 `IndicatorParamDialog` 可视化调整（如 MA 的 5/10/20/60）。
- **副图插槽**：3 个副图槽位，可放 MACD / RSI / KDJ / WR / CCI / BOLL 任意组合，点击表头切换。
- **使用方式**：GUI → `IndicatorBar` 勾选指标；副图 `SubPanels` 切换。
- **API**：`POST /api/chart-data`（图表+指标数据）；`POST /api/indicators` 类计算走 chart_data 内部 `computors.py`。
- **后端模块**：`chart_engine/indicators.py` → `IndicatorComputer.compute()` / `compute_batch()`。

### 3.3 画线工具（15 种）✅

| 工具 | 用途 |
|------|------|
| 十字光标 crosshair | 定位参考 |
| 趋势线 trendline | 两点连线 |
| 水平线 horizontal_line | 支撑/压力位 |
| 垂直线 vertical_line | 时间标记 |
| 矩形 rectangle | 区域标注 |
| 斐波那契 fibonacci | 7 档回撤位（0 / 23.6 / 38.2 / 50 / 61.8 / 78.6 / 100%） |
| 平行通道 parallel_channel | 通道趋势 |
| 安德鲁音叉 pitchfork | 中值轨道 |
| 江恩扇形 gann_fan | 江恩角度线 |
| 圆弧 arc / 椭圆 ellipse | 曲线标注 |
| 文字 text / 箭头 arrow | 注释 |
| 速度阻力线 speed_line | 斜率参考 |
| 时间周期 time_zone | 竖排时间栅栏 |

- **样式系统**：颜色、线宽、线型（实线/点线/虚线/长虚线）、填充色、透明度、字号均可配。
- **编辑能力**：拖拽移动锚点、删除、清空、**撤销/重做**；图形随K线缩放联动（基于 time_index + price 坐标）。
- **使用方式**：GUI → `DrawingToolbar` 画线，`DrawingOverlay` 渲染，`DrawingManager` 管理历史。
- **对标通达信**：画线工具 F（TDX 的直线/甘氏线/斐波那契等）。

### 3.4 K线复盘 ✅

- **功能**：像播放器一样逐根回放历史K线（可调速），训练盘感；复盘状态下指标逐根重算。
- **使用方式**：GUI → 图表页 `ReplayControls` 时间滑块。
- **后端模块**：`chart_engine/renderer.py` → `ChartEngine.replay()`（生成 `ChartSnapshot` 流）。
- **对标通达信**：盘后复盘（训练模式）。

### 3.5 自动信号检测 ✅

- **功能**：指标计算时自动探测买卖信号，当前覆盖：
  - **MACD**：金叉（BUY）/ 死叉（SELL）
  - **RSI**：超买 >70（SELL）/ 超卖 <30（BUY）
  - **KDJ**：低位金叉（BUY）/ 高位死叉（SELL）
- **信号结构**：类型（BUY/SELL/HOLD）+ 强度（0-100，分 STRONG/MODERATE/WEAK/NEUTRAL 四档）+ 触发原因。
- **GUI**：`SignalDashboard` 汇总展示当前标的的信号面板。
- **后端模块**：`chart_engine/indicators.py` 信号探测器；`signal_engine/engine.py` 复合信号。

---

## 4. 智能选股

对标通达信「智能选股 / 条件选股」。

### 4.1 条件选股 ✅

- **50 个筛选字段**，分 5 大类：

| 分类 | 字段示例 | 数量 |
|------|----------|------|
| 技术面 | pe_ratio 之外的 ma5/10/20/60、rsi_14、macd、kdj_k/d、boll_width、atr_14 等 | 19 |
| 基本面 | roe、净利润率、营收增速、bps 等 | 11 |
| 资金面 | northbound_flow、主力净流入、量比、20日均量等 | 6 |
| A股特色 | hot_rank（人气榜）、dragon_tiger（龙虎榜）、concept_count、lockup_days（解禁）、盈利预测 EPS/PE | 6 |
| 市场特性 | beta、52周高低、ipo_date、list_years、industry、region | 8 |

- **10 种运算符**：`>`、`<`、`>=`、`<=`、`=`、`!=`、`in`、`not_in`、`contains`、`between`。
- **多条件 AND 组合**，支持排序字段与结果条数限制。
- **使用方式**：GUI → 主页「智能选股」按钮 → `ScreenerPanel`；每只结果带评分条（ScoreBar），可一键跳转分析（`onAnalyzeTicker`）。
- **API**：`POST /api/screener`。
- **后端模块**：`screener_engine/engine.py` → `ScreenerEngine.screen()`。

### 4.2 预设模板（10 套）✅

| 模板 ID | 名称 | 策略思路 |
|---------|------|----------|
| `value` | 价值股筛选 | 低估值 + 稳健盈利 |
| `growth` | 成长股筛选 | 高营收/利润增速 |
| `momentum` | 动量突破 | 价格动量 + 量能配合 |
| `oversold` | 超跌反弹 | RSI 超卖 + 短期深跌 |
| `large_cap` | 大盘蓝筹 | 大市值 + 高流动性 |
| `small_cap_growth` | 小盘成长 | 小市值 + 高增长 |
| `dividend` | 高股息策略 | 股息率门槛 |
| `low_pe` | 低估值 | 市盈率下限筛选 |
| `high_volatility` | 高波动 | ATR/振幅门槛 |
| `northbound` | 北向资金流入 | 北向增持标的 |

- **使用方式**：GUI 选股页模板列表一键运行；API `POST /api/screener`（带 template）。
- **后端接口**：`get_templates()` / `run_template(template_id)`。

### 4.3 自然语言选股 ✅

- **功能**：输入中文描述直接选股，例如：
  - "PE低于20且ROE大于15%的股票"
  - "市值大于500亿、股息率超过3%的消费股"
  - "市值 50-200亿 换手率超过8"
  - "北向资金流入 + 半导体行业"
  - "按涨幅排序"（排序意图）
- **当前实现**：HTTP 服务层为 **LLM 结构化解析**（quick 模型 + LLM 缓存，输出引擎 Filter 结构，失败回退）；**离线规则解析器已规则表驱动强化（Phase 17.42，`parse_nl_query`）**——中文比较词归一（大于/超过/高于/不低于/至少/小于/低于/不超过/至多 + 后置「以上/以下/以内」）、数值区间（`50-200亿`/`50亿到200亿之间`→BETWEEN）、市值单位换算（万亿/千亿/亿/千万/万）、13 字段别名表（PE/PB/ROE/涨幅/换手率/量比/股息率/净利润增长/营收增长/RSI/股价/市值/流通市值）、行业关键词 19 个、排序意图（按涨幅/市值/股息/PE 最低/换手最高）。
- **后端模块**：`screener_engine/engine.py` → `parse_nl_query()` + `ScreenerEngine.screen_natural()`。
- **路线**：LLM 主路径持续覆盖长尾句式；离线规则为确定性回退。

---

## 5. 预警系统

### 5.1 价格预警（GUI）📱

- **功能**：对任意自选标的设置价格上/下破触发线；触发时弹**桌面通知**（Tauri 通知通道）。
- **管理**：`AlertPanel` 添加 / 删除 / 启停开关；规则存本地 localStorage，随实时行情轮询检查。
- **对标通达信**：价格预警。
- **说明**：纯前端实现，无后端持久化，换设备不同步。

### 5.2 信号引擎预警 ⚠️

- **功能**：程序化预警规则引擎，支持 7 种条件定义：

| 条件 | 说明 | 状态 |
|------|------|------|
| `price_above` / `price_below` | 价格上破/下破 | ✅ 已实现 |
| `volume_above` | 放量超过阈值 | ✅ 已实现 |
| `indicator_above` / `indicator_below` | 指标值越界 | ⚠️ 已定义未求值 |
| `cross_above` / `cross_below` | 上穿/下穿 | ⚠️ 已定义未求值 |

- **使用方式**：Python API —— `SignalEngine.add_alert(ticker, condition, threshold, message)` → `check_alerts(ticker, price, volume)`；无 GUI、无 HTTP 端点。
- **后端模块**：`signal_engine/engine.py`。

---

## 6. 模拟交易与组合管理

### 6.1 模拟炒股 ✅

对标通达信「模拟炒股」。

- **功能**：虚拟资金账户，支持买入/卖出，自动计算佣金（默认万三，最低 5 元）、持仓成本（多次买入加权平均）、持仓市值、浮动盈亏、仓位权重。
- **交易校验**：资金不足、持仓不足直接拒绝并报错说明。
- **组合汇总**：总资产 / 现金 / 持仓市值 / 总盈亏（额、%）/ 当日盈亏 / 逐只持仓明细。
- **使用方式**：GUI → 主页「模拟交易」按钮 → `PortfolioPanel`（下单、查持仓、查历史、清空重置）。
- **API**：
  - `GET /api/portfolio` — 持仓汇总
  - `POST /api/portfolio/trade` — 下单
  - `GET /api/portfolio/history` — 成交记录
  - `GET /api/portfolio/nav` — 净值曲线
  - `POST /api/portfolio/reset` — 重置账户
- **后端模块**：`portfolio_engine/engine.py` → `PortfolioEngine`。

### 6.2 绩效分析 ✅

- **功能**：一键生成绩效报告，指标包括：
  - 收益类：总收益率、年化收益率、基准收益（默认沪深300）、**Alpha**
  - 风险类：**Sharpe 比率**（年化，√252）、**最大回撤**
  - 交易类：总交易次数、胜负笔数、**胜率**、平均盈利/亏损、最佳/最差单笔、**盈亏比（Profit Factor）**
- **交易配对**：买卖按标的先进先出配对计算每笔收益率。
- **使用方式**：Python API `PortfolioEngine.get_performance(benchmark_return=...)`；组合页展示核心指标。
- **后端模块**：`portfolio_engine/engine.py`。

---

## 7. 策略回测 📋

- **功能**：基于 **akquant**（Rust 内核）的回测引擎，两种用法：
  1. **通用回测** `run()`：自定义 akquant 策略类 + 日期区间（akshare 前复权数据）。
  2. **AI 决策回测** `run_from_decision()`：把多智能体分析产出的交易决策（买入/卖出/观望，自动识别中英文关键词）转成策略，在决策日之后持有 N 天模拟，验证 AI 判断。
- **输出指标**：总收益、年化收益、Sharpe、最大回撤、胜率、盈亏笔数、平均单笔收益、期末资产；支持生成 Markdown 回测报告（存 `results/backtest/`）。
- **状态**：📋 仅后端 —— `POST /api/backtest` 已就绪，GUI 尚无入口。
- **后端模块**：`tradingagents/backtesting/`（engine / strategy / report）。
- **依赖**：`pip install "tradingagents[backtest]"`（akquant 为可选依赖，未安装时功能优雅降级）。

---

## 8. A股特色数据

对标**东方财富数据中心**口径（交互参考通达信），统一入口：`POST /api/astock-features` 单端点分发，共 **145 个 feature key（143 结构化 / 2 passthrough，2026-11-28）**。

两个消费入口：

- **个股页** `AstockFeatureTabs`：仅当代码为 A 股时显示，34 个 Tab，面板懒加载。
- **市场页** `MarketOverviewPage`：46 个二级 Tab，市场级 feature 全集。

Envelope 契约：`AstockFeatureResponse { feature, ticker, date, data(结构化), raw_md(原文 markdown) }`；有专属面板的 feature 消费 `data` 结构化分支，无面板的回退 `raw_md` 文本渲染。结构化缓存带 `SCHEMA_VERSIONS` 版本号，parser 变更即失效旧缓存。

### 8.1 个股维度（Phase 5 基础 13 项 + Phase 12 持仓/公告/研报 6 项）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `chip_distribution` | 筹码分布：获利盘/成本分布/压力支撑 | 东财 | `ChipPanel` |
| `dragon_tiger` | 龙虎榜：上榜原因/席位明细/机构动向 | 东财 | `DragonTigerPanel` |
| `northbound_flow` | 北向资金：沪深股通净流入+历史 | 东财 | `NorthboundPanel` |
| `concept_blocks` | 所属概念/行业/地区板块 | 东财 | `ConceptPanel` |
| `profit_forecast` | 机构 EPS/PE 预测多年对比 | 东财 | `ProfitForecastPanel` |
| `lockup_expiry` | 限售解禁时间表 | 东财 | `LockupPanel` |
| `industry_comparison` | 行业内估值/涨幅对比 | 东财 | `IndustryComparisonPanel` |
| `hot_stocks` | 人气榜排名 | 东财 | `HotStockPanel` |
| `insider_transactions` | 股东增减持 | 东财 | `InsiderTransactionsPanel` |
| `balance_sheet` / `income_statement` / `cashflow` | 三大报表（CSV→结构化） | 新浪 | `FinancialStatementPanel` |
| `holder_num` | 股东户数（每期最新） | 东财 datacenter | `HolderPanel` |
| `free_holders` | 十大流通股东 | 东财 F10 | `HolderPanel` |
| `holder_increase` | 增减持明细 | 东财 datacenter | `HolderPanel` |
| `stock_notices` | 公司公告列表 | 东财 np-anotice | `StockNoticesPanel` |
| `research_reports` | 券商研报流 | 东财 reportapi | `ResearchReportsPanel` |

### 8.2 市场维度 — 全景/新股/融资/日历/龙虎（Phase 7+）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `ipo_declaration` / `ipo_listing` | 新股发行/上市预告 | 东财 datacenter | `IpoCenterPanel`（结构化） |
| `margin_detail` | 融资融券明细排行（元/股量纲） | 东财 datacenter | `MarginTradingPanel`（结构化） |
| `margin_market_stat` | 融资融券市场统计时序 | 东财 datacenter | `MarginTradingPanel`（ECharts） |
| `margin_industry` | 行业/概念板块两融分布（融资余额/占比/占流通市值比） | 东财 datacenter `RPTA_WEB_BKJYMXN` | `MarginTradingPanel`（结构化） |
| `investment_calendar` | 投资日历：新股/停复牌/特别处理/解禁 | 东财+akshare 聚合 | `InvestmentCalendarPanel`（结构化） |
| `seat_activity` | 龙虎榜席位活跃度排行 | 东财 datacenter | `DragonActivityPanel`（结构化） |
| `stock_activity` | 龙虎榜个股活跃度排行 | 东财 datacenter | `DragonActivityPanel`（结构化） |
| `market_statistics` | 市场总貌：规模/成交/投资者 | 沪深交易所+中国结算 | `MarketTablePanel`（结构化） |
| `futures_position` | 股指期货持仓龙虎榜（3 榜单×合约） | 中金所 ccpm | `FuturesPositionPanel`（结构化，逐合约三榜） |

### 8.3 市场维度 — 公司行动/财报/价值/资金流（Phase 9+12 引擎）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `block_trade_detail` / `_industry` / `_market_stat` | 大宗交易明细/行业分布/大盘统计 | 东财 datacenter | `BlockTradePanel` |
| `dividend_bonus` | 分红送转方案 | 东财 datacenter | `DividendBonusPanel` |
| `earnings_forecast` / `earnings_express` | 业绩预告/快报 | 东财 datacenter | `EarningsForecastPanel` |
| `analyst_rating` | 机构评级/目标价 | 东财 datacenter | `AnalystRatingPanel` |
| `consensus_estimate` | 一致预期：评级汇总+EPS 共识+目标价区间 | 东财 datacenter `RPT_WEB_RESPREDICT` | `ConsensusEstimatePanel`（个股 Tab「一致预期」+ 市场「价值」Tab） |
| `institutional_hold` | 机构持仓明细 | 东财 datacenter | `InstitutionalHoldPanel` |
| `industry_fund_flow` / `concept_fund_flow` | 行业/概念板块资金流排行 | 东财 datacenter | `FundFlowPanel` |
| `pledge_market` / `_industry` / `_stock` | 股权质押：市场/行业/个股 | 东财 datacenter | `PledgePanel` |
| `buyback` | 回购明细 | 东财 datacenter | `BuybackPanel` |
| `convert_bond_list` | 可转债列表 | 东财 datacenter | `ConvertBondPanel` |

### 8.4 通达信数据菜单（Phase 10+13）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `fund_purchase` / `fund_announcement` / `fund_scale` / `fund_open_info` | 基金发行/公告/规模/开放式 | 天天基金（akshare） | `FundDataPanel`（结构化；四子页签：发行列表三态过滤 / 公告三组（报告·分红·人事）/ 规模 / 开放式基金净值榜；公告/规模/开放式为 akshare 动态中文列透传（2026-11-12 补齐渲染，此前拉取不渲染） |
| `industry_chain_categories` / `_chains` / `_overview` | 产业链分类树/卡片/聚合 | 内置映射+东财概念 | `IndustryChainPanel`（结构化） |
| `industry_list` / `industry_detail` / `industry_commodity` / `industry_data_overview` | 行业板块/详情/商品价格/聚合 | 东财（akshare） | `IndustryDataPanel`（结构化） |
| `macro_gdp` / `macro_cpi` / `macro_pmi` | GDP/CPI/PMI 宏观三件套 | 东财（akshare） | `MacroAnalysisPanel`（结构化） |
| `survey_interaction` | 机构调研统计 | 东财 datacenter | `MarketTablePanel`（结构化） |
| `company_name_changes` | 公司更名记录（近90天窗口） | **深交所官网** | `ReferenceChangesPanel`（结构化） |
| `st_changes` | 实施/撤销ST（由更名记录派生） | 深交所官网（派生） | `ReferenceChangesPanel`（结构化） |
| `neeq_abnormal_trade` | 三板异常交易 | **无公开源** | 显式警示（工单 09） |
| `hk_ipo` | 港股新股：招股中 + 近期已上市 | **阿斯达克 aastocks**（东财页已 404 下线） | `HkIpoPanel`（结构化，双分区） |
| `us_ipo` | 美股 IPO | **无公开源** | 显式警示（工单 09） |
| `macro_overview` | 宏观总览（GDP 累计/同比 + CPI 最新读数 + 企业景气指数，各项取最新报告期） | akshare（同单项） | `MacroOverviewPanel`（宏观 Tab 顶部速览条，结构化） |
| `stock_info_panel` | 个股信息聚合面板（财务摘要/股东变动/基金持仓/分红 四节） | akshare（F10 摘要） | `MarketTablePanel` 四表复用（个股 Tab「个股资料」，结构化） |
| `insider_change_chart` | 重要股东增减持（沪深北交易所董监高持股变动，列名归一 + 万股统一） | **交易所官方**（SSE akshare / SZSE 直连分页 API / BSE akshare） | `InsiderChangePanel`（市场页「增减持」Tab，结构化） |

- **API**：`POST /api/astock-features`（body: `{ feature, ticker, date, params }`）；`params` 透传分页/周期/市场等参数。
- **后端模块**：`tradingagents_api/astock_features.py`（FEATURE_TABLE 分发 + 130 个结构化 parser，快照测试 `tests/test_astock_parsers.py` 315 用例）；数据源实现在 `tradingagents/dataflows/a_stock/*`。

### 8.5 商誉 / 股东大会（Phase 15.01，东财数据中心特色数据）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `goodwill_market` | A股商誉市场概况（报告期时序：商誉/减值/净资产/比例） | 东财 datacenter `RPT_GOODWILL_MARKETSTATISTICS` | `GoodwillPanel`（市场子页签） |
| `goodwill_industry` | 行业商誉（公司家数/商誉/占净资产比） | 东财 datacenter `RPT_GOODWILL_INDUSTATISTICS` | `GoodwillPanel`（行业子页签） |
| `goodwill_stock` | 个股商誉明细（商誉/上年/占比/净利润同比） | 东财 datacenter `RPT_GOODWILL_STOCKDETAILS` | `GoodwillPanel`（个股子页签） |
| `goodwill_predict` | 商誉减值预期明细（业绩预告含减值迹象） | 东财 datacenter `RPT_GOODWILL_STOCKPREDICT` | `GoodwillPanel`（减值预期子页签） |
| `shareholder_meeting` | 股东大会（会议/类型/股权登记日/网络投票窗口） | 东财 datacenter `RPT_GENERALMEETING_DETAIL` | `ShareholderMeetingPanel`（个股 Tab「股东大会」） |

> 金额字段后端统一换算为**亿元**（`/1e8`），比例字段为**百分数**；报告期缺省时自动取报表最新 `REPORT_DATE`。四张商誉表与股东大会均于 2026-09-29 实测 `code=0`（与 akshare `stock_sy_em` 同名报表互证）。市场「商誉」Tab（`GoodwillPanel` 四子页签）落在市场页，股东大会落在个股 Tab。

### 8.6 再融资 / 估值分析 / 高管持股（Phase 15.02，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `seo_detail` | 增发明细（定向/公开，发行数量/价/募资额/发行方式/上市日） | 东财 datacenter `RPT_SEO_DETAIL` | `RefinancePanel`（增发子页签） |
| `rights_issue` | 配股明细（配股比例/价/数量/募资额/股权登记日/缴款窗口/除权日） | 东财 datacenter `RPT_IPO_ALLOTMENT` | `RefinancePanel`（配股子页签） |
| `valuation_analysis` | 个股估值时序（收盘/涨跌幅/市值/股本/PE/PB/PCF/PS/PEG） | 东财 datacenter `RPT_VALUEANALYSIS_DET` | `ValuationPanel`（个股 Tab「估值分析」） |
| `executive_hold` | 高管持股变动（董监高及亲属，股数/均价/金额/比例/职务） | 东财 datacenter `RPT_EXECUTIVE_HOLD_DETAILS` | `ExecutiveHoldPanel`（个股 Tab「高管持股」） |

> 增发/配股金额换算为**亿元**、股数为**万股**；估值市值/股本为**亿元/亿股**，`CHANGE_RATE` 已是百分数；高管持股股数为**万股**、金额为**万元**，`CHANGE_RATIO` 已是百分数（实测 41.19 = 41.19%）。四张表均于 2026-09-29 实测 `code=0`。增发 `SEO_TYPE`：`1`=定向增发 / `2`=公开增发（与 akshare 映射一致）。市场「再融资」Tab（`RefinancePanel` 双子页签）落在市场页，估值分析/高管持股落在个股 Tab。估值分析 TTL 6h（日频），其余默认 TTL（发行/公告级）。

### 8.7 公司大事（Phase 16.01，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `major_contract` | 重大合同明细（类型/名称/对手方及关系/签约方及关系/金额） | 东财 datacenter `RPTA_WEB_ZDHT_LIST` | `EventsPanel`（重大合同子页签） |
| `mna_activity` | 并购重组明细（标的资产/标的方/受让方/金额/进度/转让方式） | 东财 datacenter `RPTA_WEB_BGCZMX` | `EventsPanel`（并购重组子页签） |

> 重大合同金额换算为**亿元**；并购重组金额为**万元**（东财页同口径）。两表含超大文本字段（合同全文/项目介绍），后端**显式选列**拉取。均支持个股过滤（`SECURITYCODE` / `SCODE`），市场页「大事」Tab（`EventsPanel` 双子页签）；报表名自 `/zdht/`、`/bgcz/` 页 JS（`newstatic/js/*/default.js`）提取。

### 8.8 委托理财 / 预约披露（Phase 16.02，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `wealth_mgmt` | 委托理财明细（委托方/产品/金额/进度/资金来源） | 东财 datacenter `RPTA_WEB_WTLCMX` | `WealthPanel`（明细子页签） |
| `wealth_mgmt_stat` | 委托理财年度统计（金额/收益/次数/占净资产比/行业） | 东财 datacenter `RPTA_WEB_WTLCTJ` | `WealthPanel`（年度统计子页签） |
| `disclosure_appoint` | 财报预约披露（报告类型/首次预约/最新预约/实际披露/剩余天数） | 东财 datacenter `RPT_PUBLIC_BS_APPOIN` | `DisclosurePanel`（个股 Tab「财报披露」） |

> 委托理财金额为**万元**（东财页同口径），占比**已是百分数**；统计表服务端排序无效，
> 后端按年度分页拉全量（500/页）后**本地按理财金额降序**，年度缺省取上一完整年度
> （`(YEAR=2025)` 数字过滤不带引号）。预约披露的关键 datacenter 语法：**日期值单引号、
> 字符串代码双引号**（`(REPORT_DATE='2026-09-30')(SECURITY_CODE="600519")`）。
> 个股模式含全部报告期（含未来预约）；市场模式 = 最近已结束报告期未披露名单（按当前预约日升序）。

### 8.10 转融通（Phase 16.04，中证金融数据）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `lending_detail` | 个股转融券出借明细（期初/期末出借、出借余额、收盘价） | 东财 datacenter `RPT_REFINANCE_TRAN_DEL` | `LendingDetailPanel`（个股 Tab「转融通」，**冻结历史**） |
| `lending_monthly` | 转融通月度市场统计（转融资成交/偿还/余额、保证金比例、上证指数） | 东财 datacenter `RPT_MONTHLY_STATISTICS` | `LendingPanel`（月度统计子页签） |
| `lending_rate` | 转融资费率曲线（3/7/14/28/182 天） | 东财 datacenter `RPT_REFINANCE_ANNUALIZED_RATE` | `LendingPanel`（费率子页签） |

> **转融券业务已于 2024-09-30 终止**（证监会 2024-07 暂停、9 月底了结）：出借明细表
> 最后一行为 2024-09-30，属冻结历史（面板头部常驻提示）；转融资仍在运行，月度统计
> 更新至 2026-08（余额 1522 亿）、费率日频更新（3 天 3.5% ~ 182 天 4.0%）。
> 量纲交叉验证：数量**万股**、余额**万元**（600519 6.2 万股 × 1399 元 = 8673.8 万元
> 与 `END_BALANCE` 完全吻合）；费率后端从小数换算为百分数；保证金比例已是百分数。
> 个股明细需指定代码（全市场视图无意义，市场哨兵返空）。

### 8.11 停复牌 / 公司证券投资（Phase 17.01，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `suspend_resume` | 指定交易日沪深北停复牌明细（期限/原因/复牌时间/预计复牌日） | 东财 datacenter `RPT_CUSTOM_SUSPEND_DATA_INTERFACE` | `SuspendResumePanel`（市场页「停复牌」Tab，缺省今天） |
| `stock_investment` | 公司证券投资统计（炒股榜：收益/期末市值/净利及同比/占净资产比） | 东财 datacenter `RPTA_WEB_ZQTZTJ` | `StockInvestmentPanel`（市场页「公司投资」Tab；个股模式含报告期史） |

> 停复牌 filter 语法特殊：**`(DATETIME='…')` 与 `(MARKET="全部")` 必须同给**（缺一 9501），
> `DATETIME` 语义为「该交易日视角下的停复牌记录」（含当日复牌者），不支持个股过滤。
> 公司证券投资：金额**元→亿元**，同比/占比已是百分数；服务端按 `QMJZHJ` 排序无效
> （WTLCTJ 同款），市场模式按最新报告期分页拉全量（1045 行）后**本地降序**；
> 明细表 `RPTA_WEB_ZQTZMX` 金额量纲异常（实测 4.9e16 失真）**弃用不动**。

### 8.12 业绩报表（Phase 17.04，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `earnings_report` | 业绩报表（实际披露业绩：营收/净利及同比、EPS/BPS/ROE/毛利率、分配预案） | 东财 datacenter `RPT_LICO_FN_CPD` | `EarningsReportPanel`（个股 Tab「业绩报表」） |

> 与 `earnings_forecast`（预告）/ `earnings_express`（快报）互补，为**实际披露业绩**
> （每股每报告期一行；600519 实测 103 期）。金额**元→亿元**，EPS/BPS 为**元**，
> 同比/ROE/毛利率**已是百分数**；个股模式报告期降序全历史，市场模式最新报告期按
> 归母净利润降序（标题携带报告期，parser 回退首行报告期）。北向持股明细
> `RPT_MUTUAL_STOCK_NORTHSTA` 探测期持续 9701（akshare 同样失败），留档待服务端恢复。

### 8.13 核心题材（Phase 17.05，东财 F10）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `core_themes` | 核心题材（**双节**：所属板块 板块名/精准匹配/板块排名 + 核心题材 题材名/分类/要点内容） | 东财 F10 `PC_HSF10/CoreConception/PageAjax` | `CoreThemesPanel`（个股 Tab「核心题材」，双节表） |

> 东财 **F10** 接口（与 datacenter 报表不同源；`code` 需交易所前缀：6→SH、0/3→SZ、
> 4/8/9→BJ）。返回 JSON 双数组 `ssbk`（所属板块）/`hxtc`（核心题材）；`IS_PRECISE`
> "1"→「是」否则「否」；要点内容可数百字，后端**截断至 120 字符**（完整以 F10 原文为准）。
> 纯个股数据（市场哨兵返空）；低频变化 TTL 24h。实测 600519：所属板块 28 / 核心题材 8。

### 8.14 涨停板行情（Phase 17.06，东财行情中心 push2ex）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `zt_pool` | 涨停股池（最新价/涨跌幅/成交额/市值/换手/封板资金/封板时间/炸板/连板/涨停统计/行业） | 东财 `push2ex getTopicZTPool` | `LimitPoolPanel`（市场页「涨停板」Tab，五子页签） |
| `dt_pool` | 跌停股池（…/动态市盈率/封单资金/板上成交额/连续跌停/开板次数） | 东财 `push2ex getTopicDTPool` | 同上 |
| `zb_pool` | 炸板股池（…/涨停价/首次封板/炸板次数/振幅/涨速/涨停统计） | 东财 `push2ex getTopicZBPool` | 同上 |
| `qs_pool` | 强势股池（…/量比/涨速/是否新高/涨停统计） | 东财 `push2ex getTopicQSPool` | 同上 |
| `cx_pool` | 次新股池（…/开板几日/开板日期/上市日期/是否新高/涨停统计） | 东财 `push2ex getTopicCXPooll` | 同上 |

> 东财**行情中心·涨停板行情**（`quote.eastmoney.com/ztb/` 数据源，非 datacenter 报表）：
> 公共参数 `ut`/`dpt=wz.ztzt`/`date`；返回 `{data:{qdate,tc,pool}}`，`date` 传当日由服务端
> 归一到最近交易日。**量纲经行情快照 `push2 stock/get` 与 akshare `stock_zt_pool_em` 双重
> 互证**：价格 `p`/`ztp` **×1000**（厘）→ 元（002058 p=20200 → 20.20），成交额/市值/资金
> 为**元→亿元**，`zdp`/`hs`/`zf`/`zs`/`lb` 已是百分数/倍数，`fbt`/`lbt`/`yfbt` 为 HHMMSS
> 整数 → `HH:MM:SS`，`zttj` `{days,ct}` → 「N 天 M 板」；次新池无涨停价标的 `ztp` 为哨兵
> 大数 → 归一「-」。市场-日期型（个股过滤无意义），日频 → 默认 TTL。

### 8.15 千股千评（Phase 17.07，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `stock_comment` | 千股千评（代码/简称/最新价/涨跌幅/换手率/市盈率/主力成本/机构参与度/综合得分/目前排名/上升/关注指数） | 东财 datacenter `RPT_DMSK_TS_STOCKNEW` | `StockCommentPanel`（市场页「千股千评」Tab 按 RANK 升序；个股页「千股千评」Tab 逐日） |

> 东财**数据中心·特色数据·千股千评**（`data.eastmoney.com/xg/comment/`）：单交易日全市场
> 5199 只一行。**个股模式**（6 位代码）按 `TRADE_DATE` 降序取该股逐日评测；**市场模式**
> （哨兵）按 `RANK` 升序（评分最优在前）取前 `page_size`（默认 100）。列标签以 akshare
> `stock_comment_em` 同名映射为准；`ORG_PARTICIPATE` 为**小数→×100** 百分数，`CHANGE_RATE`/
> `TURNOVERRATE` 已是百分数；`SUPERDEAL_*`/`BUY_*_RATIO`/`RATIO*` 等主力资金字段未在 akshare
> 输出出现、语义未核实 → **不暴露**。实测 600519：综合得分 78.00 / 排名 22 / 关注指数 94.8。

### 8.16 指数成分股（Phase 17.08，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `index_constituents` | 指数成分股（13 个宽基指数：代码/简称/最新价/涨跌幅/权重/所属行业/地区/每股收益/每股净资产/净资产收益率/总股本/流通股本/流通市值） | 东财 datacenter `RPT_INDEX_TS_COMPONENT` | `IndexConstituentsPanel`（市场页「指数成分」Tab，13 指数选择器） |

> 东财**数据中心·成分股数据**（`data.eastmoney.com/other/index/`）：`TYPE` 指数编码取自页 JS
> `TypeMap`——1 沪深300 / 2 上证50 / 3 中证500 / 4 科创50 / 5 中证A50 / 6 中证A500 /
> 7 中证1000 / 8 深证50 / 9 中小100 / 10 北证50 / 11 上证180 / 12 中证A100 / 13 中证2000。
> `WEIGHT` **仅 TYPE 1–4 有值**（其余为 `None` → 归一「-」），无权重指数默认按 `FREE_CAP` 降序、
> 有权重指数按 `WEIGHT` 降序；`CHANGE_RATE` 为**小数→×100** 百分数，`WEIGHT`/`ROE` 已是百分数；
> 股本为**亿股**、流通市值为**亿元**。实测 2026-09-30 沪深300 Top 中际旭创权重 3.67 / 茅台 3.13。

### 8.17 一致行动人（Phase 17.09，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `concerted_action` | 一致行动人（代码/简称/一致行动人/股东排名/持股数量/持股比例/持股数量变动/行业/公告日期/数据日期） | 东财 datacenter `RPTA_WEB_YZXDRINDEX` | `ConcertedActionPanel`（市场页「一致行动」Tab 按公告日期降序；个股页「一致行动人」Tab 逐期） |

> 东财**数据中心·特色数据·一致行动人**（`data.eastmoney.com/yzxdr/`）：`RPTA_WEB_YZXDRDATE`
> 给出各报告期（最新 2026-06-30，全市场 4708 行）。**报告期模式**（市场页）过滤
> `(enddate='YYYY-MM-DD')` 按 `NOTICEDATE` 降序；**个股模式**（6 位代码）过滤 `(DIM_SCODE="t")`。
> `RANK` 原始为「2,3,5」→ 后端格式化为「第2,第3,第5」；`SL` 持股数量（股）、`BL` 持股比例
> （已是百分数）、`BD` 持股数量变动（股，减持为负）；列标签以 akshare `stock_yzxdr_em` 与页面
> 表头互证。字段 `CGBLBD` 语义未核实（不在页面、不在 akshare 输出）→ **不暴露**。实测 600679
> 上海凤凰：金山区国资委等「第1,第4」持股 25.39%。

### 8.18 股东/高管增减持排名（Phase 17.10，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `holder_change_rank` | 股东/高管增减持排名（代码/简称/增减持金额/占流通市值比/增减持股数/增减持均价/交易次数，口径 × 方向 × 区间参数化） | 东财 datacenter `RPTA_WEB_GDGGLB`（股东）/ `RPTA_WEB_GGGGLB`（高管） | `HolderChangeRankPanel`（市场页「增减持榜」Tab，口径/方向/区间三组选择器） |

> 东财**数据中心·股东高管持股**（`data.eastmoney.com/gdggcg/`）两份**同构**排名报表：
> `GFJE` 增减持金额（**元**，带符号）、`ZB` 占最新流通市值比例（**小数→×100**）、
> `ZJCJJ` 增减持均价（元/股，= GFJE÷股数，数值自洽互证）、`JYCS` 交易次数。
> **`GFSL` 两报表量纲不同**——股东口径为**万股**（页 JS `numFormat(v.GFSL * 10000)`，
> 南京银行 34997.8797 万股×1e4 = 3.5 亿股与 GFJE÷股数=11.0967 互证）、高管口径已是**股**
> （克来机电 4550000 股，GFJE÷股数=14.7046 互证）→ 后端统一归一为**股**输出。
> 过滤：方向 `(GFSL>0)` 净增持 / `(GFSL<0)` 净减持；区间 `(TYPE="1".."4")` 近一月/近一季/
> 近半年/近一年；**方向/区间不可与 `(SCODE=…)` 同给**（9201），个股模式只给代码（固定返回
> 近一年 TYPE=4 汇总行）。排序 `GFJE`：净增持降序、净减持**升序**（页面固定降序会把最小
> 减持排在首位，按「榜首=最大」语义修正并留档）。`AGSZBHXS` 语义未核实 → **不暴露**。
> 明细报表 `RPTA_WEB_GDMX`/`GGMX` 与既有 `holder_increase`/`executive_hold`（`RPT_SHARE_HOLDER_INCREASE`/
> `RPT_EXECUTIVE_HOLD_DETAILS`）同域，**不重复接入**；市场概况 `GDSCTJ`/`GGSCTJ`（指数级
> 日度/月度增减持统计）语义待核，留档。实测近一月净增持榜 Top 东阳光 6.00 亿元 / 0.66% /
> 1916.43 万股；近一年净减持榜 Top 中微公司 -170.29 亿元。

### 8.19 沪深港通（Phase 17.11，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `hsgt_flow` | 沪深港通三视图：**成交历史**（日期/当日成交净买额/买入/卖出/历史累计净买额/成交金额/领涨股/指数收盘/持股市值）、**十大成交股**（排名/代码/简称/收盘价/涨跌幅/净买额/买入/卖出/成交金额/占成交比/换手率）、**北向资金净买额**（日/周/月/季/年 × 净买额/沪股通/深股通/沪深300） | 东财 datacenter `RPT_MUTUAL_DEAL_HISTORY` / `RPT_MUTUAL_TOP10DEAL` / `RPT_NORTH_NETBUY` | `HsgtFlowPanel`（市场页「沪深港通」Tab，视图 + 通道/周期选择器） |

> 东财**数据中心·沪深港通**（`data.eastmoney.com/hsgt/`）三报表。通道编码 `MUTUAL_TYPE`
> （页 JS mapping + akshare `stock_hsgt_hist_em` 双证）：001 沪股通 / 003 深股通 / 002 港股通(沪) /
> 004 港股通(深) / 005 北向资金（001+003 汇总，仅成交历史）/ 006 南向资金（002+004 汇总，仅成交历史）；
> 净买额 `DATE_TYPE_CODE`：001 日 / 002 周 / 003 月 / 004 季 / 005 年。
> **量纲三重互证**：成交历史金额字段单位为**百万元**（页 JS `{zoom:6, fix:'元'}`）→ 后端 ÷100 输出**亿元**
> （2024-08-16 沪股通 `NET_DEAL_AMT=-2568.22` ÷100 = **-25.68 亿元** = `RPT_NORTH_NETBUY.HNETBUY` 同日
> -25.68；深股通 -42.07 同理，合计 -67.75 = `NETBUY`；累计 10081.21+7534.02 = 17615.23 亿 =
> `RPT_NORTH_ACCUM_NETBUY.ACCUM_NETBUY_AMT`）；`HOLD_MARKET_CAP` 单位**元**（÷1e8 → 亿元，汇总口径 0 → 「-」）；
> 十大成交金额字段单位**元**（÷1e8 → 亿元）。**涨跌幅/占比/换手率已是百分数**（页 JS `{fix:'%'}`，
> 药明康德 +4.16% 与千股千评同日同值互证）——**注意与本仓 `RPT_INDEX_TS_COMPONENT`（小数）不同**。
> 北向净买额 `NETBUY`/`HNETBUY`/`SNETBUY` **已是亿元**（无需换算）。实测：2026-09-30 沪股通十大成交
> Top 药明康德 167.34 元 / +4.16% / 成交 23.72 亿元 / 占成交比 31.87%；港股通(深) Top 中芯国际
> 净买额 -8.09 亿元。`RPT_MUTUAL_STOCK_NORTHSTA` 持续 9701 繁忙（akshare 同样），留档待恢复。

### 8.20 国家队 / 重要机构持股（Phase 17.12，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `national_hold` | 国家队 / 重要机构持股四视图：**概览**（主体/持股市值/占总市值比例）、**个股明细**（代码/简称/机构数/持股数/持股市值/持股比例/持股变动/市值变动/比例变动）、**行业分布**（行业/平均持股比例/机构数/行业公司数/持股数/持股市值/行业总市值）、**机构统计**（机构名称/持仓股票数/持股数/持股市值/持股比例合计/持股变动/市值变动/平均持股比例） | 东财 datacenter `RPT_NATIONAL_LATESTSTATS` / `RPT_NATIONAL_STATISTICS` / `RPT_NATIONAL_INDUSTRY_STATISTICS` / `RPT_NATIONAL_ORGHOLD_STATISTICS` | `NationalHoldPanel`（市场页「国家队」Tab，四视图选择器） |

> 东财**数据中心·国家队持股**（`data.eastmoney.com/gjdcg/`，页 JS `default.js` + HTML `pagedata` 实测核实）。
> **机构分项下标映射**（页 JS chart2 明确）：`_0` 证金持股 / `_1` 汇金持股 / `_2` 证金资管持股 /
> `_3` 外汇局持股 / `_4` 证金定制基金持股。**量纲三重互证**：持股数（`TOTAL_SHARES*`）单位**股**、
> 持股市值（`MARKET_CAP*`）单位**元**（中国银行 2026-06-30 `TOTAL_SHARES_SUM=198543095918` 股 ×
> 收盘 ≈ `MARKET_CAP_SUM=1135666508650.96` 元，`SHARES_RATIO_SUM=61.61869891` 与总股本吻合）；
> `SHARES_RATIO*`/`AVG_SHARES_RATIO` **已是百分数**（页 JS `emfield.bfb` = `{num:5521, omit:false}`，
> 无 `fix:'%'`）；概览 `MARKETCAPRATIO_SUM_*` 为**小数**（×100，汇金 3108853460705.09 / 3332048836118.33
> = 0.933015574984 = 93.30% 与源值一致）。后端统一归一为**亿股/亿元 + 百分数**。
> `NATIONAL_HOLD_TYPE` 分类码语义未在页 JS / HTML 中核实（`default.js` 不含该标识）→ **不暴露**（严守「不确定不擅自改」）。
> 实测：2026-06-30 合计持股市值 3.33 万亿元（汇金 3.11 万亿 / 93.30%，证金 1897.90 亿 / 5.70%）；
> 个股 Top 中国银行 61.62%；行业 Top 银行Ⅱ 平均 18.51%；机构 Top（按市值变动）全国社保基金一一五组合 +60.19 亿元。

### 8.21 沪深港通持股（Phase 17.13/17.14，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `hsgt_hold` | 沪深港通持股四视图：**北向板块排行**（板块/持股只数/持股数/持股市值/增持市值/增持幅度/持股数变动/占板块比/重仓股/重仓股市值/板块总市值，行业·概念·地域三口径）、**北向个股排行**（代码/简称/收盘价/涨跌幅/持股数/机构家数/持股市值/占流通股比/占总股本比/所属板块，沪股通·深股通两通道）、**北向机构排行**（机构名称/持股只数/持股数/持股市值/持股数变动/持股只数变动/增持幅度，北向合计·沪股通·深股通三通道）、**南向个股统计**（代码/简称/收盘价/涨跌幅/持股数/持股市值/占总股本比/持股数变动/增持市值/增持幅度/行业，港股通沪·深两通道） | 东财 datacenter `RPT_MUTUAL_BOARD_HOLDRANK_NEW` / `RPT_MUTUAL_HOLDRANK_NEW` / `RPT_NORTH_ORG_HOLDRANK_NEW` / `RPT_MUTUAL_STOCK_HOLDRANKS` | `HsgtHoldPanel`（市场页「港通持股」Tab，视图 + 板块类型/通道选择器） |

> 东财**数据中心·沪深港通持股**（`data.eastmoney.com/hsgtcg/`，页 JS `hsgt/defaultV2.js` 实测核实）。
> **量纲数值互证**：持股数单位**股**、市值单位**元**（北向口径）/ **港元**（南向口径——腾讯控股
> 2026-09-30 `HOLD_SHARES=1079451366` × `CLOSE_PRICE=431` = `HOLD_MARKET_CAP=465243538746`
> 逐位一致，`CLOSE_PRICE` 为港元股价）；`ADD_SHARES_AMP`/`HOLD_SHARES_RATIO`/
> `COMPOSITION_QUANTITY_RATIO`/`HOLD_BOARD_RATIO` **已是百分数**（半导体 2026-06-30
> `ADD_SHARES_AMP=129.296028633051` = 增持市值÷上期市值×100、`HOLD_BOARD_RATIO=3.336188939984`
> = 持股市值÷板块总市值×100）。板块报表**跨多报告期**（后端自动锚定最新 `HOLD_DATE`）；
> 南向报表每通道每交易日一股一行（663 只无重复，`RN` 为行号非去重键，**不加 RN 过滤**）。
> **Phase 17.14 北向个股/机构排行**（页 `load_ggph_table`/`load_jgph_table`）：北向个股
> `HOLD_MARKET_CAP = CLOSE_PRICE × HOLD_SHARES`（中际旭创 2026-06-30 `1270 × 73326563
> = 93124735010.00` 逐位一致）→ 元；`HOLD_SHARES_RATIO`/`ADD_SHARES_AMP`/`FREECAP_RATIO_CHG`
> 已是百分数。北向机构 `MUTUAL_TYPE="005"` 为**北向合计**（香港上海汇丰银行 2026-06-30
> `HOLD_SHARES=47330195448` = 001 的 30055378331 + 003 的 17274817117 ✓，
> `HOLD_MARKET_CAP=1504446656447.76` = 695415463771.35 + 809031192676.41 ✓）。
> **不暴露**：`TOTAL_SHARES_RATIO`（分母口径未核实）、`PARTICIPANT_NUM`（腾讯仅 2，语义存疑）、
> `CHANGE_RATE`（板块指数涨跌口径未核实）、北向机构 `INDEX_CHANGE_RATE`/`REGION_CHANGE_RATE`
> 等（严守「不确定不擅自改」）。
> `RPT_MUTUAL_STOCK_NORTHSTA`（北向每日个股统计）持续 9701 繁忙（akshare 同样）留档，其口径已由
> `RPT_MUTUAL_HOLDRANK_NEW`（季频）部分覆盖；`RPT_MUTUAL_BOARD_HOLDRANK_WEB` 源止于 2024-08-16
> 已停更；`RPT_MUTUAL_QUOTA` 额度（001/003 百万元、002/004 元，量纲不一致且仅单日快照）留档；
> `RPT_MUTUAL_HOLD`（持股明细，115 万行）与上表口径重叠且港股侧 `FREE_SHARES_RATIO` 异常留档。
> 实测：2026-06-30 北向行业 Top 半导体 4524.76 亿元 / 增持 +2551.43 亿元 / 占板块比 3.34%；
> 北向个股（沪股通）Top 贵州茅台 636.75 亿元 / 机构家数 90；北向机构（合计）Top 香港上海汇丰
> 银行 15044.47 亿元 / 3036 只；2026-09-30 港股通(沪) Top 腾讯控股 10.79 亿股 / 4652.44 亿港元 / 占总股本比 11.86%。

### 8.22 机构持仓股（Phase 17.15，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `inst_hold_rank` | 机构持仓股排行（六机构类型：基金/QFII/社保/券商/保险/信托）：代码/简称/持仓机构数/持股总数(万股)/持股市值(亿元)/占流通股比/占总股本比/持股变化/变动数量(万股)/变动比例 | 东财 datacenter `RPT_MAIN_ORGHOLD`（`ORG_TYPE` 01-06，报告期 `RPT_MAIN_REPORTDATE`） | `InstHoldRankPanel`（市场页「机构持仓股」Tab，机构类型选择器） |

> 东财**数据中心·主力数据/机构持仓股**（`data.eastmoney.com/zlsj/`，页 JS `zlsj/default.js` 实测核实）。
> 页面六张「机构持仓股」表由专用端点 `/dataapi/zlsj/list`（`stat` 1 基金 / 2 QFII / 3 社保 /
> 4 券商 / 5 保险 / 6 信托）提供，其底层 datacenter 报表为 `RPT_MAIN_ORGHOLD`（975851 行，
> 字段与端点完全一致）→ 后端走标准 datacenter 端点。
> **量纲数值互证**：`TOTAL_SHARES`/`FREE_SHARES`/`HOLDCHA_NUM` 单位**股**、`HOLD_VALUE`/
> `FREE_MARKET_CAP`/`HOLDCHA_VALUE` 单位**元**——`HOLD_VALUE ÷ TOTAL_SHARES = 收盘价`
> （中际旭创 2026-06-30 `272710423590 ÷ 214732617 = 1270.0` ✓，新易盛 `607.0` ✓，
> 寒武纪 `1595.55` ✓）；`FREESHARES_RATIO`/`TOTALSHARES_RATIO`/`HOLDCHA_RATIO` **已是百分数**
> （页 JS `toFixed2(v.TOTALSHARES_RATIO)`、`toFixed2(v.HOLDCHA_RATIO)`，无 ÷100）；`HOULD_NUM`
> 为**持有机构家数**；`HOLDCHA` 为**持仓变动文字**（增仓/减仓/不变/新进）。后端统一归一为
> **万股/亿元 + 百分数**。
> **不暴露**：`QCHANGE_RATE`（区间涨跌幅口径未核实）、`FREESHARES_RATIO_CHANGE`（仅 ±1 标记）、
> `ORG_TYPE="00"`（机构汇总）/`"07"`（其他）（页面未展示、语义未核实）（严守「不确定不擅自改」）。
> 实测：2026-06-30 基金 Top 中际旭创 3578 家 / 21473.26 万股 / 2727.10 亿元 / 占流通股比 19.35%；
> 保险 Top 中国人寿 6830.87 亿元 / 92.80%；社保 Top 中国巨石 75.24 亿元。

### 8.23 限售解禁（Phase 17.16，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `share_lift` | 限售解禁三视图：① 明细（代码/简称/解禁时间/限售股类型/解禁数量(万股)/实际解禁数量(万股)/实际解禁市值(万元)/占解禁前流通市值比例/最新收盘价/解禁前20日涨跌幅/解禁后20日涨跌幅/占总股本比/批次股东数）；② 日历（时间/解禁股票家数/解禁数量(万股)/实际解禁市值(万元)/对照指数/指数涨跌幅）；③ 统计（周期/解禁股票家数/解禁数量(万股)/解禁市值(万元)） | 东财 datacenter `RPT_LIFT_STAGE`（明细）、`RPT_LIFTDAY_STA`/`RPT_CUSTOM_LIFT_STA_WEEK`/`_MONTH`（日/周/月日历）、`RPT_LIFT_STA`（月/季/年汇总） | `ShareLiftPanel`（市场页「限售解禁」Tab，视图 + 日历周期/市场 + 统计周期选择器） |

> 东财**数据中心·限售解禁**（`data.eastmoney.com/dxf/` 与 `/dxf/detail.html`，页 JS
> `xsjj/default.js`、`xsjj/detail.js` 实测核实）。
> **量纲核验**：页 JS 通用 formatter `fieldfmt({zoom:4,num:2})` 的 `zoom` 语义为**放大 10 倍**
> （源码注释「缩放倍数（指数幂）… 举例 【1就是放大10倍】」）→ `zoom:4` = **×1e4**，即原始值单位
> 为**万股 / 万元**：明细 `CURRENT_FREE_SHARES`（解禁数量）/`ABLE_FREE_SHARES`（实际解禁数量）
> 单位**万股**、`LIFT_MARKET_CAP`（实际解禁市值）单位**万元**（逐位互证：中国能建
> `254901.9607 × 2.39 = 609215.686073` ✓，中国神华 `45766.5903 × 47.8 = 2187643.01634` ✓）；
> `FREE_RATIO`/`TOTAL_RATIO` formatter 为 `zoom:2` = **×100** → 原始值为**比值**（陕西能源
> `TOTAL_RATIO = 0.64` → 0.64%）；`B20_ADJCHRATE`/`A20_ADJCHRATE` 仅 `showcolor` → **已是百分数**；
> `NEW` 为最新收盘价单位**元**。日历/汇总 `LIFT_NUM` 单位**万股**、`MARKET_CAP` 单位**万元**、
> `LIFT_ORG_NUM` 为解禁股票**家数**，`INDEX_PRICE`/`CHANGE_RATE` 为对照指数点位/涨跌幅
> （**已是百分数**）。跨表一致：`RPT_LIFT_STA` 月汇总 `LIFT_NUM=1264843.437` 与
> `RPT_CUSTOM_LIFT_STA_MONTH`（000300，2026-10）逐位一致 ✓。后端统一归一为**万股/万元 + 百分数**。
> 市场映射（页 JS `mktDic`）：all→000300 / sha→000001 / sza→399001 / kcb→000688 / cyb→399006 /
> bja→999999；汇总周期（`STA`）01 月 / 02 季 / 03 年。
> **不暴露**：`PLAN_LIFT_NUM`/`PLAN_MARKET_CAP`（计划解禁口径，语义待核）、
> `CLOSE_PRICE_BEFORE`/`IS_NEW`/`LIFT_MON_SP`（页内辅助，语义未核实）、
> `EUTIME`/`SECUCODE`/`TRADE_MARKET_CODE`/`SECURITY_TYPE_CODE`/`LISTING_STATE`（技术/冗余）（严守
> 「不确定不擅自改」）。
> 实测：2026-10 明细 142 批次；中国能建 2026-10-08 解禁 254901.96 万股 / 市值 609215.69 万元 /
> 占解禁前流通 7.86%；2026-10-13 全部股票日历 7 家 / 663.70 万股 / 37951.41 万元；月汇总 146 家 /
> 1264843.44 万股 / 31348044.44 万元。

### 8.24 股东户数排行（Phase 17.17，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `holder_num_rank` | 股东户数排行 / 筹码集中度（代码/简称/股东户数(户)/上期户数(户)/户数增减(户)/增减比例/区间涨跌幅/户均持股市值(万元)/户均持股数量(万股)/总市值(亿元)/总股本(亿股)/统计截止日/公告日期）；排序口径：筹码集中（户数降幅最大）/ 筹码分散 / 户数最多 | 东财 datacenter `RPT_HOLDERNUMLATEST`（市场级最新快照，每股一行；报告期过滤 `END_DATE`） | `HolderNumRankPanel`（市场页「股东户数」Tab，排序口径选择器） |

> 东财**数据中心·股东户数**（`data.eastmoney.com/gdhs/`，页 JS `gdhs/default.js` 实测核实）。
> **与个股侧分工**：本表为**横截面最新快照**（排行用）；个股历史各期仍走 `RPT_HOLDERNUM_DET`
> （`holder_num`，§8.4）。`RPT_HOLDERNUMLATEST` 按报告期过滤只返回「最新披露期=该期」的股票
> （2026-06-30 → 4072，2026-03-31 → 8），**不是历史横截面**。
> **量纲数值互证（逐位一致）**：`AVG_MARKET_CAP × HOLDER_NUM = TOTAL_MARKET_CAP`（贵州茅台
> `4999794.99996454 × 296404 = 1481959237169.49` ✓，平安银行/宁德时代 ✓）→ 户均持股市值/总市值
> 单位**元**（页表头「万/亿」= ÷1e4/÷1e8）；`AVG_HOLD_NUM × HOLDER_NUM = TOTAL_A_SHARES`
> （`4217.49234490762 × 296404 = 1250081601` ✓）→ 户均持股数量/总股本单位**股**；
> `HOLDER_NUM_RATIO`（增减比例）/`INTERVAL_CHRATE`（区间涨跌幅）**已是百分数**（茅台
> `(296404−243159)÷243159×100 = 21.897` ✓）。后端统一归一为**万元/万股/亿元/亿股 + 百分数**。
> **排序口径**：`concentrate` 缺省 = `(HOLDER_NUM_RATIO<0)` 过滤 + 升序（户数降幅最大；
> 不带过滤时升序会把 `RATIO=NULL` 无上期数据股票排最前）；`disperse` = 降序；`most` =
> `HOLDER_NUM` 降序。
> **不暴露**：`CHANGE_SHARES`/`CHANGE_REASON`（股本变动，语义未核实）、`PRE_E_DATE`/
> `HOLD_N_DATE`（展示辅助）、`SECUCODE`/`TRADE_MARKET_CODE`/`ORG_CODE`/`SECURITY_TYPE_CODE`
> （技术/冗余）（严守「不确定不擅自改」）。
> 实测：筹码集中 Top 美凯龙 54071 户（上期 261197，-79.30%）；筹码分散 Top 长鑫科技
> 3456664 户（+5761006.67%，新上市）；户数最多 Top 京东方A 1897586 户。

### 8.25 打新收益率（Phase 17.18，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `ipo_yield` | 打新收益率排行（代码/简称/发行价(元)/最新价(元)/网上中签率(%)/网下中签率(%)/总发行数量(万股)/开盘溢价(%)/首日涨幅(%)/打新收益率(%)/上市日期）；排序口径：按上市日 / 收益率排行 | 东财 datacenter `RPTA_APP_IPOAPPLY`（已上市子集，`LISTING_DATE` 区间过滤，缺省近 365 天） | `IpoYieldPanel`（市场页「打新收益」Tab，排序口径选择器） |

> 东财**新股/打新收益率**（`data.eastmoney.com/xg/xg/dxsyl.html`，页 JS `xg/dxsyl.js` 实测核实；
> 报表 `RPTA_APP_IPOAPPLY` 为新股申购全量表 5639 行 170+ 字段，后端**显式选列**只取 11 列）。
> **与既有 IPO feature 分工**：`ipo_declaration`/`ipo_listing` 源为 akshare 同花顺/巨潮（发行/
> 上市预告）；本 feature 源为东财 datacenter（已上市打新收益率排行），口径互补不重叠。
> **量纲数值互证**：`LD_OPEN_PREMIUM`（开盘溢价）= `(OPEN_PRICE ÷ ISSUE_PRICE − 1) × 100`
> 逐位一致 6/6（力勤 `65 ÷ 21.23 = 206.1705` ✓）；`LD_CLOSE_CHANGE`（首日涨幅）=
> `(CLOSE_PRICE ÷ ISSUE_PRICE − 1) × 100` 逐位一致 6/6（`CLOSE_PRICE` 为**首日收盘价**）；
> `IPO_YIELD`（打新收益率）= `(AVERAGE_PRICE ÷ ISSUE_PRICE − 1) × 100`（`AVERAGE_PRICE` 为
> **最新成交均价**：中塑 `175.4929 ÷ 55.28 = 217.4618` ✓）——三者**已是百分数**；
> `ONLINE_ISSUE_LWR`/`OFFLINE_VAP_RATIO`（中签率）**已是百分数**；`TOTAL_ISSUE_NUM` 单位**万股**；
> 「最新价」实为 `LATELY_PRICE`（`NEWEST_PRICE` 恒空）。
> **不暴露**：`ONLINE_ISSUE_RATIO`（与网上中签率逐位重复）、`PER_SHARES_INCOME`/`PROFIT`/
> `NETFLOWIN`/`FREEZE_FUND`（口径未核实）、`PREDICT_*`（上市后无意义）、其余 150+ 未核实字段
> （严守「不确定不擅自改」）。
> 实测：收益率排行 Top 臻宝科技 1553.86%（发行 44.56 → 最新 241.60）/ 长进光子 1536.41% /
> 联讯仪器 1130.28%。

### 8.26 宏观·银行货币（Phase 17.19，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `macro_rrr` | 存款准备金率历次调整（公布日期/生效日期/大型-调整前(%)/大型-调整后(%)/大型-调整幅度(%)/中小-调整前(%)/中小-调整后(%)/中小-调整幅度(%)） | 东财 datacenter `RPT_ECONOMY_DEPOSIT_RESERVE`（58 次） | `MacroAnalysisPanel`「银行货币」section（宏观 Tab，无新 Tab） |
| `macro_credit` | 新增人民币贷款月度（月份/新增(亿元)/同比(%)/环比(%)/累计(亿元)/累计同比(%)） | 东财 datacenter `RPT_ECONOMY_RMB_LOAN`（224 月） | 同上 |
| `macro_supply` | 货币供应量月度 M2/M1/M0（月份/M2(亿元)/M2同比·环比/M1(亿元)/M1同比·环比/M0(亿元)/M0同比·环比） | 东财 datacenter `RPT_ECONOMY_CURRENCY_SUPPLY`（224 月） | 同上（Phase 17.21） |

> 东财**经济数据/银行货币**（页 JS `cjsj/cn/ckzbj.js`、`cjsj/cn/xzxd.js` 实测核实）。
> **与既有宏观 feature 分工**：`macro_gdp`/`macro_cpi`/`macro_pmi` 源为 akshare 国家统计局；
> 本组源为东财 datacenter（**央行口径**），补齐「银行货币」分类——既有宏观 feature 无任何
> 货币/信贷指标。口径互补不重叠。
> **量纲核验**：RRR 各利率/幅度列**已是百分数**（2025-05-07 大型 9.5→9.0、中小 6.5→6.0、
> 幅度 -0.5 与央行公告一致 ✓）；`REPORT_DATE` 为公布日（ISO），`TRADE_DATE` 为中文文本生效日
> （`2025年05月15日`，后端正则归一）；信贷 `RMB_LOAN`/`RMB_LOAN_ACCUMULATE` 单位**亿元**
> （2026-06 月 17650 亿季末冲量 ✓，2026-01~08 累计 102261 亿 ≈ 10.2 万亿 ✓），
> 同比/环比/累计同比**已是百分数**（2026-08 同比 -91.17% → 上年同月 552÷(1−0.9117)=6283 亿 ✓）。
> **不暴露**：`NEXT_SH_RATE`/`NEXT_SZ_RATE`（语义未核实，页面未展示）、`REMARK`（央行公告全文
> 数千字，与 `TRADE_PROFILE` 同理排除）、`MONTH_DATE`/`TIME`/`PUBLISH_DATE`（展示辅助文本）
> （严守「不确定不擅自改」）。
> 实测：RRR 最近一次 2025-05-07 公布 / 2025-05-15 生效（大型 9.50→9.00）；新增信贷 2026-08 月
> 552 亿元（同比 -91.17%）/ 累计 102261 亿元。
> **Phase 17.21 补货币供应量**（页 JS `cjsj/cn/hbgyl.js` 实测核实）：`RPT_ECONOMY_CURRENCY_SUPPLY`
> （224 月）M2/M1/M0 数量单位**亿元**（2026-08 M2 3568083.6 亿 ≈ 356.8 万亿、M1 1157741.43 亿、
> M0 148311.98 亿，量级 ✓），同比/环比**已是百分数**（`fieldfmt({showcolor:true,fix:'%'})` 无 zoom；
> M2 环比 0.36585309 = 3568083.6÷3555077.24−1 = 0.3659% ✓）；同页「利率调整」
> `RPT_ECONOMY_DEPOSIT_RATE`（27 行）**源止于 2015-10-24**（现行利率走 LPR 月度报价，页面未更新）
> → 留档不接入。

### 8.27 机构调研明细（Phase 17.20，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `org_survey` | 机构调研明细（代码/简称/调研机构/机构类型/调研日期/公告日期/接待方式/接待地点） | 东财 datacenter `RPT_ORG_SURVEY`（266.7 万行） | 市场页「调研」Tab 增第二张表（与 `survey_interaction` 并列，无新 Tab） |

> 东财**数据中心 → 机构调研明细**（页 JS `data.eastmoney.com/jgdy/` 域，实测核实 code=0）。
> **与既有 `survey_interaction` 分工**：后者为通达信口径的**按股票汇总**（近 1/3/6 月调研
> 次数与机构家数），本 feature 为东财口径的**逐条明细**（每次调研 × 每机构一行），二者互补。
> **量纲核验**：8 列均**文本/日期**，无数值量纲；`RECEIVE_OBJECT_TYPE` 001=机构调研 /
> 003=业绩说明会（两态同表，页面并展示）。
> **字段语义**：`RECEIVE_OBJECT`=调研机构/对象名；`ORG_NAME`=被调研公司**全称**
> （与 `SECURITY_NAME_ABBR` 简称冗余 → **不暴露**）；`ORG_TYPE`=调研机构类型文本；
> `RECEIVE_WAY_EXPLAIN`=接待方式；`RECEIVE_PLACE`=接待地点。
> **不暴露**：`ORG_NAME`（全称冗余）、`IS_SOURCE`/`RECEIVE_OBJECT_TYPE`（筛选标记）等
> （严守「不确定不擅自改」）。
> 缺省窗口近 90 日、按公告日降序、24h 缓存。实测：601208 东材科技「投资者」2026-09-30 调研 /
> 2026-10-01 公告（业绩说明会）；300124 汇川技术「高观投资」（投资公司）2026-09-28 现场调研。

### 8.28 宏观·增长与需求（Phase 17.22，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `macro_retail` | 社会消费品零售总额月度（月份/当月(亿元)/同比(%)/环比(%)/累计(亿元)/累计同比(%)） | 东财 datacenter `RPT_ECONOMY_TOTAL_RETAIL`（209 月） | `MacroAnalysisPanel`「消费」section（宏观 Tab，无新 Tab） |
| `macro_industrial` | 规模以上工业增加值增长月度（月份/同比增长(%)/累计增长(%)） | 东财 datacenter `RPT_ECONOMY_INDUS_GROW`（205 月） | 同上「工业经济」section |
| `macro_investment` | 城镇固定资产投资月度（月份/当月(亿元)/同比(%)/环比(%)/自年初累计(亿元)） | 东财 datacenter `RPT_ECONOMY_ASSET_INVEST`（161 月） | 同上「投资」section |

> 东财**经济数据**（页 JS `cjsj/cn/xfp.js`、`gyzjz.js`、`gdzctz.js` 实测核实 code=0）。
> **与既有宏观 feature 分工**：`macro_gdp`/`macro_cpi`/`macro_pmi`（akshare 国家统计局）为总量/
> 物价/景气；`macro_rrr`/`macro_credit`/`macro_supply`（东财 cjsj）为货币/信贷/流动性；本组补齐
> **实体需求与产出**（消费 / 工业 / 投资），口径互补不重叠。
> **量纲核验**：社零 `RETAIL_TOTAL`/`RETAIL_TOTAL_ACCUMULATE` 单位**亿元**（2026-08 当月 39824.4 亿、
> 累计 327568.8 亿 ≈ 32.8 万亿 ✓），同比/环比/累计同比**已是百分数**（2026-08 同比 0.4% / 环比 2.06% ✓）；
> 工业增加值 `BASE_SAME`/`BASE_ACCUMULATE` **已是百分数**（2026-08 当月 5.2% / 累计 5.3% ✓），
> 本表无绝对量；固投 `BASE`/`BASE_ACCUMULATE` 单位**亿元**（2026-08 当月 32764 亿 / 自年初累计 293092 亿 ✓），
> 同比/环比**已是百分数**（2026-08 同比 -13.51% / 环比 -3.52% ✓）。
> **不暴露**：`TIME`（中文月份文本，与 ISO `REPORT_DATE` 重复）（严守「不确定不擅自改」）。
> 缺省 36 月、24h 缓存。实测：2026-08 社零 39824.40 亿元 / 工业增加值同比 5.2% / 固投 32764 亿元。

### 8.29 宏观·对外经济（Phase 17.23，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `macro_customs` | 海关进出口月度（月份/出口当月(亿美元)/出口同比·环比/进口当月(亿美元)/进口同比·环比/出口累计(亿美元)/出口累计同比/进口累计(亿美元)/进口累计同比） | 东财 datacenter `RPT_ECONOMY_CUSTOMS`（224 月） | `MacroAnalysisPanel`「对外经济（海关进出口）」section（宏观 Tab，无新 Tab） |
| `macro_reserves` | 外汇和黄金储备月度（月份/外汇储备(亿美元)/同比·环比/黄金储备(亿美元)/同比·环比） | 东财 datacenter `RPT_ECONOMY_GOLD_CURRENCY`（224 月） | 同上「对外经济（外汇和黄金储备）」section |

> 东财**经济数据**（页 JS `cjsj/cn/hgjck.js`、`hjwh.js` 实测核实 code=0）。
> **与既有宏观 feature 分工**：`macro_gdp`/`macro_cpi`/`macro_pmi` 为总量/物价/景气；
> `macro_rrr`/`macro_credit`/`macro_supply` 为货币/信贷/流动性；`macro_retail`/`macro_industrial`/
> `macro_investment` 为实体需求/产出；本组补齐**外部均衡**（进出口 / 外汇黄金储备），口径互补不重叠。
> **量纲核验（本工单核心）**：海关 `EXIT_BASE`/`IMPORT_BASE`/`EXIT_ACCUMULATE`/`IMPORT_ACCUMULATE`
> 原始单位为**美元**，页 JS `fieldfmt(v.EXIT_BASE, {omit:false, zoom:-5})` 的 **`zoom:-5` = 缩小 1e5 倍**
> → 单位**亿美元**（2026-08 当月出口 401440956.924 ÷ 1e5 = 4014.41 亿美元 ✓；累计出口
> 2923838647.644 ÷ 1e5 = 29238.39 亿美元 ✓），同比/环比**已是百分数**（`fix:'%'` 无 zoom；
> 2026-08 出口同比 25.0% / 环比 0.91% ✓）；外汇黄金储备 `FOREX`/`GOLD_RESERVES` 单位**亿美元**
> （`fieldfmt({num:2})` 无 zoom；2026-08 外汇 34383.25 亿美元 ≈ 3.44 万亿、黄金 3500.8 亿美元 ✓），
> 同比/环比**已是百分数**（2026-08 外汇同比 3.50% ✓）。
> **不暴露**：`TIME`（中文月份文本，与 ISO `REPORT_DATE` 重复）（严守「不确定不擅自改」）。
> 缺省 36 月、24h 缓存。实测：2026-08 出口当月 4014.41 亿美元 / 累计 29238.39 亿美元；外汇储备 34383.25 亿美元。

### 8.30 宏观·财政收支（Phase 17.24，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `macro_fiscal_income` | 财政收入月度（月份/当月(亿元)/同比(%)/环比(%)/累计(亿元)/累计同比(%)） | 东财 datacenter `RPT_ECONOMY_INCOME`（216 月） | `MacroAnalysisPanel`「财政收支（财政收入）」section（宏观 Tab，无新 Tab） |
| `macro_tax` | 全国税收收入季度（季度/税收收入合计(亿元)/较上年同期(%)/季度环比(%)） | 东财 datacenter `RPT_ECONOMY_TAX`（84 季） | 同上「财政收支（全国税收收入）」section |

> 东财**经济数据**（页 JS `cjsj/cn/czsr.js`、`qgsssr.js` 实测核实 code=0）。
> **与既有宏观 feature 分工**：`macro_gdp`/`macro_cpi`/`macro_pmi` 为总量/物价/景气；
> `macro_rrr`/`macro_credit`/`macro_supply` 为货币/信贷/流动性；`macro_retail`/`macro_industrial`/
> `macro_investment` 为实体需求/产出；`macro_customs`/`macro_reserves` 为外部均衡；本组补齐
> **财政收支**（财政收入 / 税收收入），口径互补不重叠。
> **量纲核验（本工单核心）**：财政收入 `BASE`/`BASE_ACCUMULATE` 单位**亿元**（`fieldfmt({num:2})`
> 无 zoom；2026-08 当月 12937 亿元、累计 156633 亿元 ≈ 15.7 万亿 ✓），同比/环比/累计同比
> **已是百分数**（`fix:'%'` 无 zoom；2026-08 同比 4.68% / 环比 -42.88% / 累计同比 5.7% ✓）；
> 税收收入 `TAX_INCOME`（季度累计）单位**亿元**（2026H1 97865 亿元 ✓），`TAX_INCOME_SAME`
> （较上年同期）**已是百分数**（2026H1 同比 5.3% ✓），`TAX_INCOME_SEQUENTIAL`（季度环比）
> **为小数需 ×100**（页 JS `fieldfmt(v.TAX_INCOME_SEQUENTIAL, {zoom:2, ...})` 的 `zoom:2` = 放大
> 100 倍；2026Q2 单季 49360 ÷ 48505 − 1 = 0.01762705 → 1.76% ✓）。
> **不暴露**：`TIME`（中文月份/季度文本，与 ISO `REPORT_DATE` 重复）（严守「不确定不擅自改」）。
> 缺省 36 月 / 24 季、24h 缓存。实测：2026-08 财政收入 12937 亿元 / 累计 156633 亿元；2026Q2 税收 97865 亿元（同比 5.3%）。

### 8.31 宏观·景气与价格指数（Phase 17.25，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `macro_boom_index` | 企业景气指数季度（季度/企业景气指数/同比(%)/环比(%)） | 东财 datacenter `RPT_ECONOMY_BOOM_INDEX`（86 季） | `MacroAnalysisPanel`「景气指数（企业景气指数）」section（宏观 Tab，无新 Tab） |
| `macro_consumer_confidence` | 消费者信心指数月度（月份/信心指数/同比·环比/满意指数/同比·环比/预期指数/同比·环比） | 东财 datacenter `RPT_ECONOMY_FAITH_INDEX`（236 月） | 同上「景气指数（消费者信心指数）」section |
| `macro_goods_index` | 企业商品价格指数月度（月份/总指数/同比·环比/农产品/同比·环比/矿产品/同比·环比/能源/同比·环比） | 东财 datacenter `RPT_ECONOMY_GOODS_INDEX`（260 月） | 同上「物价指数（企业商品价格指数）」section |

> 东财**经济数据**（页 JS `cjsj/cn/qyjqzs.js`、`xfzxx.js`、`qyspjg.js` 实测核实 code=0）。
> **与既有宏观 feature 分工**：`macro_gdp`/`macro_cpi`/`macro_pmi` 为总量/物价/景气
> （PMI = 采购经理指数，akshare 国家统计局）；银行货币组为货币/信贷/流动性；增长与需求组为
> 消费/工业/投资；对外经济组为进出口/外汇黄金储备；财政收支组为财政收入/税收；本组补齐
> **景气与信心/价格指数**（企业景气 / 消费者信心 / 企业商品价格），与 PMI/CPI 口径互补不重叠。
> **量纲核验（本工单核心）**：企业景气 `BOOM_INDEX` 单位**指数点**（`fieldfmt({num:2})` 无 zoom；
> 2026Q2 109.5 ✓），同比/环比**已是百分数**（`fix:'%'` 无 zoom；2026Q2 环比 0.2% =
> 109.5÷109.3−1 ✓）；消费者信心 `CONSUMERS_FAITH_INDEX`/`_ASTIS_`/`_EXPECT_` 单位**指数点**
> （2026-08 信心 89.5 / 满意 88.4 / 预期 90.3 ✓），各同比/环比**已是百分数**（信心环比
> 0.33632287 = 89.5÷89.2−1 ✓）；企业商品价格 `BASE`/`FARM_BASE`/`MINERAL_BASE`/`ENERGY_BASE`
> 单位**指数点**（2026-08 总 102.7 / 农产品 96.0 / 矿产品 109.0 / 能源 105.7 ✓），各同比/环比
> **已是百分数**（总指数环比 0.48923679 = 102.7÷102.2−1 ✓）。
> **不暴露**：`TIME`（中文月份/季度文本，与 ISO `REPORT_DATE` 重复）；企业景气表 `FAITH_INDEX`
> 系列（实测恒 NULL，页面已废弃）（严守「不确定不擅自改」）。
> 缺省 36 月 / 24 季、24h 缓存。实测：2026Q2 企业景气 109.5；2026-08 消费者信心 89.5；企业商品价格总指数 102.7。

### 8.32 宏观·货币补充与外商直接投资（Phase 17.26，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `macro_forex_deposit` | 本外币存款月度（月份/当月新增(亿元)/同比(%)/环比(%)/存款余额(亿元)） | 东财 datacenter `RPT_ECONOMY_FOREX_DEPOSIT`（224 月） | `MacroAnalysisPanel`「银行货币（本外币存款）」section（宏观 Tab，无新 Tab） |
| `macro_forex_loan` | 外汇贷款月度（月份/当月新增(亿美元)/同比(%)/环比(%)/贷款余额(亿美元)） | 东财 datacenter `RPT_ECONOMY_FOREX_LOAN`（224 月） | 同上「银行货币（外汇贷款）」section |
| `macro_fdi` | 外商直接投资年度（年份/当年实际使用(亿美元)/同比(%)） | 东财 datacenter `RPT_ECONOMY_FDI_NEW`（43 年） | 同上「对外经济（外商直接投资）」section |

> 东财**经济数据**（页 JS `cjsj/cn/wbck.js`、`whxd.js`、`fdi.js` 实测核实 code=0）。
> **与既有宏观 feature 分工**：存款/贷款补充「银行货币」（与 `macro_rrr`/`macro_credit`/`macro_supply`
> 同域）；FDI 补充「对外经济」（与 `macro_customs`/`macro_reserves` 同域），口径互补不重叠。
> **量纲核验（本工单核心）**：本外币存款 `BASE`（当月新增）/`BASE_ACCUMULATE`（存款余额）单位**亿元**
> （差值互证：2026-08 余额 3557702.7 − 2026-07 余额 3544902.56 = 12800.14 = 当月新增 ✓；
> 余额 ≈ 355.8 万亿 ✓），同比/环比**已是百分数**（`fix:'%'` 无 zoom；2026-08 环比 687.83 =
> 12800.14÷1624.74−1 ✓）；外汇贷款 `BASE`/`BASE_ACCUMULATE` 单位**亿美元**（差值互证：
> 2026-08 余额 5602 − 2026-07 余额 5569 = 33 = 当月新增 ✓），同比/环比**已是百分数**
> （2026-08 环比 512.5 = (33−(−8))÷8 ✓）；FDI `ACTUAL_FOREIGN` 单位**亿美元**（2025 年
> 1046.6 亿美元 ✓），`ACTUAL_FOREIGN_SAME` **为小数需 ×100**（页 JS `fieldfmt({zoom:2, ...})`；
> 2025 同比 −0.09960366 = 1046.6÷1162.377−1 → −9.96% ✓）。
> **不暴露/留档**：`TIME`（中文月份文本，与 ISO `REPORT_DATE` 重复）不暴露；同页「银证转账」
> `RPT_BANKSECURITY_TRANSFER_FUND`（169 周）**源止于 2017-06-16 已停更 → 留档不接入**
> （严守「不确定不擅自改」）。
> 缺省 36 月 / 20 年、24h 缓存。实测：2026-08 本外币存款新增 12800.14 亿元 / 余额 3557702.70 亿元；
> 外汇贷款新增 33.00 亿美元 / 余额 5602.00 亿美元；2025 年 FDI 1046.60 亿美元（同比 −9.96%）。

### 8.33 宏观·70 城房价指数（Phase 17.27，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `macro_house_price` | 70 城住宅销售价格指数月度（月份/城市/新房同比指数/新房环比指数/二手房同比指数/二手房环比指数） | 东财 datacenter `RPT_ECONOMY_HOUSE_PRICE`（13160 行 ≈ 188 月 × 70 城） | `MacroAnalysisPanel`「物价指数（70城住宅销售价格指数）」section（宏观 Tab，无新 Tab） |

> 东财**经济数据**（页 JS `cjsj/cn/newhouse.js` 实测核实 code=0）。
> **与既有宏观 feature 分工**：`macro_goods_index`（Phase 17.25）为企业商品价格指数（PBoC 口径，
> 厂商端）；本 feature 为**国家统计局 70 城住宅销售价格指数**（居民端房地产价格），口径互补不重叠。
> **量纲核验（本工单核心）**：`*_SAME`/`*_SEQUENTIAL` 均为**指数**（非百分数）——国家统计局口径
> 同比 = 上年同月=100、环比 = 上月=100（页 JS `fieldfmt({num:2, omit:false, trim:true})` 无 zoom
> 无 `fix:'%'` → 按指数值原样展示；2026-08 北京新房同比指数 97.7（-2.3%）、环比指数 99.8（-0.2%）、
> 上海同比指数 103（+3.0%）✓）。`FIRST_COMHOUSE_*` = 新建商品住宅、`SECOND_HOUSE_*` = 二手住宅；
> 一个月恰 70 行（filter `REPORT_DATE='2026-08-01'` → count=70 ✓）。
> **不暴露**：`FIRST_COMHOUSE_BASE`/`SECOND_HOUSE_BASE`/`FIRST_HOUSE_*`（实测恒 NULL）与
> `REPORT_DAY`（中文日期文本，与 ISO `REPORT_DATE` 重复）（严守「不确定不擅自改」）。
> 缺省最新一期全量 70 城（城市名升序）、支持 `params.month`（YYYY-MM）跨期查询、24h 缓存。
> 实测：2026-08 上海新房同比指数 103.00 / 环比 100.40；北京 97.70 / 99.80。

### 8.34 宏观·利率与国债收益率（Phase 17.28，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `macro_lpr` | LPR 报价与贷款基准利率（日期/LPR_1Y(%)/LPR_5Y(%)/贷款基准:1年内(%)/贷款基准:5年以上(%)） | 东财 datacenter `RPTA_WEB_RATE`（1576 行，LPR 月频自 2019-08 + 基准利率历次调整自 1991） | `MacroAnalysisPanel`「银行货币（LPR 报价与贷款基准利率）」section（宏观 Tab，无新 Tab） |
| `macro_treasury_yield` | 中美国债收益率日度（日期/中债2/5/10/30年/中债10Y-2Y/美债2/5/10/30年/美债10Y-2Y） | 东财 datacenter `RPTA_WEB_TREASURYYIELD`（9357 行，日度） | 同上「对外经济（中美国债收益率）」section |

> 东财**经济数据**（页 JS `newstatic/js/cjsj/globalratelpr.js`、`zmgzsyl.js` 实测核实 code=0；
> 两页 JS 均直连 `api/data/v1/get`，图表配置含 series 名称与列码映射）。
> **与既有宏观 feature 分工**：`macro_rrr`/`macro_credit`/`macro_supply` 为货币/信贷/流动性；
> 本组补齐**利率体系**——LPR 月度报价（现行贷款定价锚）+ 贷款基准利率（历史调整）+ 中美国债
> 收益率曲线（无风险利率锚），口径互补不重叠。
> **量纲核验（本工单核心）**：`LPR1Y`/`LPR5Y`/`RATE_1`/`RATE_2` **已是百分数**（2026-09-20
> LPR1Y 3.0% / LPR5Y 3.5% ✓）；`RATE_1`/`RATE_2` 自 2015-10-24 后**冻结**（基准利率时代结束，
> LPR 接棒，历史调整序列保留）。国债收益率列名为 **EMM/EMG 指标码**，语义自页 JS 图表配置
> 反解（`EMM00166466`=中国10年、`EMG00001310`=美国10年 等），**已是百分数**（2026-09-30
> 中国10年 1.6822%、2026-10-02 美国10年 5.28% ✓）；节假日休市日单边列 NULL → `-` 占位
> （2026-10-01/02 中国列空、美国列有值 ✓）。
> **不暴露**：`EMM00000024`/`EMG00159635`（中/美 GDP 实际年增率，实测恒 NULL，GDP 已有
> `macro_gdp`）（严守「不确定不擅自改」）。**留档不接入**：股票开户数据 `RPT_STOCK_OPEN_DATA`
> （101 月）源止于 2023-08（中国结算停发月度新增投资者数据）。
> 缺省 36 行（LPR）/ 60 交易日（收益率）、24h 缓存。实测：LPR1Y 3.00% / LPR5Y 3.50%；
> 中国10年 1.68% / 美国10年 5.28% / 中美10Y利差 0.41%。

### 8.35 资金流向历史（Phase 17.29，东财 push2his 行情中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `stock_fund_flow_hist` | 个股资金流历史（日期/收盘价/涨跌幅/主力·超大单·大单·中单·小单 各净流入(亿元)+净占比(%)，13 列） | 东财 push2his `fflow/daykline`（`klt=101` 日频，`secid=1.6xxxxx/0.xxxxxx`） | `StockFundFlowHistPanel`（个股 Tab「资金流历史」） |
| `market_fund_flow_hist` | 大盘资金流历史（日期/上证 主力净流入(亿元)·净占比·收盘·涨跌幅 / 深证同四列，9 列） | 同上（`secid=1.000001` 上证 + `0.399001` 深证，按日并表） | `FundFlowPanel`「资金」Tab 增「大盘」子页签 |

> 东财**行情中心·资金流向**（页 JS `newstatic/js/zjlx/dapan.js` 实测核实；与 §8.14 涨停板同属
> push2 家族——push2his 域名偶发 TLS 指纹拦截，复用 `eastmoney_client` 的 **IP 直连降级**策略）。
> **与既有 feature 分工**：`industry_fund_flow`/`concept_fund_flow`（Phase 12.01）为**板块当日**
> 主力净流入排名；本组补齐**时间序列**（个股逐日 + 大盘逐日），口径互补不重叠。
> **量纲核验（本工单核心，kline 串 f51..f63 切分）**：`[1]`主力/`[2]`小单/`[3]`中单/`[4]`大单/
> `[5]`超大单净额单位**元** → ÷1e8 转亿元；恒等式核验（茅台 2026-09-30）：主力 = 大单+超大单
> （121427904+412137616=533565520 ✓）、主力+小+中≈0 ✓；`[6]..[10]` 各净占比**已是百分数**
> （大单 2.53%+超大单 8.59%=主力 11.12% ✓）；`[11]`收盘价（1258.62 与估值分析序列一致 ✓）、
> `[12]`涨跌幅已是百分数。
> **不暴露**：`f64`/`f65`（实测恒 0.00，语义未核实）（严守「不确定不擅自改」）。
> 缺省 60 日（升序）、日频 → 默认 TTL（无缓存版本化）。实测：茅台 2026-09-30 主力净流入
> 5.34 亿（占比 11.12%）；上证 2026-09-30 主力净流出 59.27 亿、深证净流出 77.02 亿。

### 8.36 成品油价格（Phase 17.30，东财数据中心 cjsj 域）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `macro_oil_price` | 全国各省成品油零售价（调价日/省份/89#·92#·95# 汽油(元/升)·0#柴油(元/升) 各 价格+涨跌，10 列） | 东财 datacenter `RPTA_WEB_YJ_JH`（按最新调价日 filter，31 省全量） | `MacroAnalysisPanel`「能源生产（全国各省成品油零售价，元/升）」 |
| `macro_oil_adjust` | 成品油调价历史（调价日期/汽油(元/吨)/汽油涨跌/柴油(元/吨)/柴油涨跌，5 列） | 东财 datacenter `RPTA_WEB_YJ_BD`（按调价日降序） | `MacroAnalysisPanel`「能源生产（成品油调价历史，元/吨）」 |

> 东财**数据中心·经济数据·全国油价数据**（页面 `cjsj/oil_default.html`，页 JS
> `newstatic/js/cjsj/cn/oil_default.js` 实测核实 code=0）。**与既有宏观 feature 分工**：
> `macro_cpi`（akshare 国家统计局）为居民消费价格总量；`macro_goods_index`（§8.31）为企业
> 商品价格指数（厂商端）；本组补齐**成品油（汽油/柴油）零售与调价**（能源价格，居民/工业
> 成本端），口径互补不重叠。
> **量纲核验（本工单核心，2026-10-04 数值互证）**：调价历史 `VALUE`（汽油）/`CY_JG`（柴油）
> 单位**元/吨**（2026-09-25 汽油 9960、柴油 8890 ✓）；`QY_FD`/`CY_FD` 涨跌元/吨带符号
> （2026-09-25 汽油 +395、柴油 +385；2026-08-15 汽油 −230 ✓）；页 JS `fieldfmt(v.VALUE,
> {smart:true})` 无 zoom → 原值。各省油价 `V89`/`V92`/`V95`/`V0` 单位**元/升**（2026-09-25 安徽
> 92# 8.55、95# 9.14、0# 8.34 ✓），`ZDE*` 为涨跌、`QE*` 为前值，恒等式 `ZDE = V − QE` 实测
> 成立（安徽 92#: 8.55 − 8.24 = 0.31 ✓）；最新一期恰 31 省（filter `DIM_DATE='2026-09-25'`
> → count=31 ✓）。缺省 24h 缓存（调价周期约 10 日）。
> **不暴露**：`DIM_ID`（内部维度 ID）、`FIRST_LETTER`（拼音首字母，仅用于排序）、`QE*`
> （前值，可由现价 − 涨跌还原）（严守「不确定不擅自改」）。

### 8.37 龙虎榜·机构与个股统计（Phase 17.31，东财数据中心 lhb 域）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `lhb_org_daily` | 机构买卖每日统计（上榜日期/代码/简称/收盘价/涨跌幅/买卖机构数/买卖净额(万元)/总成交额/占比/换手/流通市值/上榜原因，15 列） | 东财 datacenter `RPT_ORGANIZATION_TRADE_DETAILSNEW`（按最新上榜日 filter，当日全量） | `LhbStatPanel`（市场页「龙虎统计」Tab） |
| `lhb_org_seat` | 机构席位追踪（统计周期/代码/简称/所属板块/上榜次数/买卖额·次数/净买额(万元)/近1·3·6·12月涨跌幅，17 列） | 东财 datacenter `RPT_ORGANIZATION_SEATNEW`（filter `STATISTICSCYCLE`，上榜次数降序） | 同上（周期选择器） |
| `lhb_stock_statistic` | 个股上榜统计（统计周期/代码/简称/最近上榜日/上榜次数/龙虎榜买卖净额(万元)/机构次数·净额/近1·3·6·12月涨跌幅，20 列） | 东财 datacenter `RPT_BILLBOARD_TRADEALLNEW`（filter `STATISTICS_CYCLE`，上榜次数降序） | 同上（周期选择器） |

> 东财**数据中心·龙虎榜**（页面 `stock/jgmmtj.html`/`jgstatistic.html`/`stockstatistic.html`，
> 页 JS `lhb/*.js` 实测核实）。**与既有 feature 分工**：`dragon_tiger`（§8 既有，Phase 8）为
> **个股榜单买卖席位明细**（`RPT_DAILYBILLBOARD_DETAILSNEW`）；`seat_activity`/`stock_activity`
> 聚合买卖明细报表。本组为**机构/个股统计视图**（每日统计、席位追踪、上榜统计），口径互补不重叠。
> **统计周期码**（页 HTML `#filter_xwmmzz` 实测）：`01`=近一月 / `02`=近三月 / `03`=近六月 /
> `04`=近一年（缺省 04；`params.cycle` 可覆盖）。注意两报表字段名不同：
> `SEATNEW` 用 `STATISTICSCYCLE`、`TRADEALLNEW` 用 `STATISTICS_CYCLE`。
> **量纲核验（本工单核心，2026-10-05 数值互证）**：金额字段（`BUY_AMT`/`SELL_AMT`/
> `NET_BUY_AMT`/`ACCUM_AMOUNT`/`AMOUNT`/`BILLBOARD_*`/`ORG_*`）单位**元**，页 JS
> `formatter: {zoom:-4, num:2}` → ×1e-4 = **万元**（茅台 2013-01-28 净额 -553856176.87 元
> = -55385.62 万 ✓）；`RATIO`/`TURNOVERRATE`/`CHANGE_RATE`/`IPCT*` **已是百分数**（百瑞吉
> 2026-09-30 净买 3465259.5 / 总成交 538731900 = 0.6432% = RATIO ✓）；`FREECAP` 单位**亿元**
> （茅台 2013-01-28 流通市值 1853.15 亿 ✓）；恒等式 `净买额 = 买入额 − 卖出额` 实测成立
> （科力股份近一年：4314013452.81 − 4587651848.12 = −273638395.31 ✓）。
> **不暴露**：`D1/D2/D3/D5/D10_CLOSE_ADJCHRATE`（上榜后 N 日涨跌幅，最新数据期实测恒 NULL，
> 上榜后未满期）、`MARKET`/`PERIOD`（中文文本，与周期参数重复）、各类内部 `*_CODE`（严守
> 「不确定不擅自改」）。缺省 24h 缓存。实测 2026-09-30 机构买卖统计 40 行（万科A 净买
> 11817.19 万、占比 2.29%）。

### 8.38 龙虎榜·营业部统计（Phase 17.34，东财数据中心 lhb 域·营业部维度）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `lhb_seat_daily` | 每日活跃营业部（上榜日期/营业部简称·全称/买入·卖出次数/买入·卖出·净额(万元)/上榜股，9 列，按净额降序） | 东财 datacenter `RPT_OPERATEDEPT_ACTIVE`（filter `ONLIST_DATE`，缺省最新上榜日当日全量） | `LhbSeatPanel`（市场页「营业部」Tab） |
| `lhb_seat_statistic` | 营业部上榜统计（统计周期/营业部简称·全称/上榜次数/动用资金总额·买入·卖出(万元)/买卖次数，9 列） | 东财 datacenter `RPT_OPERATEDEPT_LIST_STATISTICS`（filter `STATISTICSCYCLE`，`AMOUNT` 降序） | 同上（周期选择器） |
| `lhb_seat_return` | 营业部回报排行（统计周期/营业部简称·全称 + 上榜后 1/2/3/5/10 日三组：平均涨幅·上涨概率·样本数，18 列） | 东财 datacenter `RPT_RATEDEPT_RETURNT_RANKING`（filter `STATISTICSCYCLE`，1 日样本数降序——页端默认） | 同上（周期选择器） |

> 东财**数据中心·龙虎榜·营业部维度**三视图（页 JS `lhb/default.js` 的 `load_hyyyb`/
> `load_yybsbtj`/`load_yybph` 实测核实，2026-11-14 code=0）。**与既有 feature 分工**：
> §8.37 机构/个股统计视图 + `dragon_tiger`/`seat_activity` 之后，本组补齐 **营业部维度**，
> lhb 域收口。**周期码**与 §8.37 同款（`01`~`04`，缺省 04）。**量纲核验（2026-11-14 数值
> 互证）**：金额字段（`TOTAL_BUYAMT`/`TOTAL_SELLAMT`/`TOTAL_NETAMT`/`AMOUNT`/`ACT_BUY`/
> `ACT_SELL`）单位**元**，页 JS `formatter: {zoom:-4}` → **万元**（深股通专用近一月
> AMOUNT 77271832264.07 元 = 7727183.23 万 ✓）；`AVERAGE_INCREASE_*`/`RISE_PROBABILITY_*`
> **已是百分数**（页 JS `fix:'%'` 无 zoom）；恒等式 `净额 = 买入 − 卖出` 实测成立。
> **字段形态**：`BUY_STOCK` 为空格分隔多代码列表（营业部一日多股上榜）→ 单代码拼
> `名称(代码)`、多代码仅列去后缀代码；回报排行报表**无** `ORG_NAME_ABBR` 字段 → 简称
> 回退 `OPERATEDEPT_NAME`。**不暴露**：`OPERATEDEPT_CODE(_OLD)` 内部编码。缺省 24h 缓存。
> 实测 2026-11-13 每日活跃 194 行（民生证券慈溪影清路 买入 34427.19 万净额居首）；近一月
> 上榜统计 994 行（深股通专用 772.7 亿动用资金居首）；回报排行 993 行（国泰海通 351 样本）。

### 8.39 个股融资融券历史 + 宏观 PPI（Phase 17.34，东财数据中心 rzrq / cjsj 域）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `margin_stock_hist` | 个股融资融券历史时序（日期/融资余额·买入·偿还·净买入(元)/融券余量·余额·卖出量·净卖出(股·元)/两融余额/融资余额占比(%)/收盘价/涨跌幅，13 列，按日期降序） | 东财 datacenter `RPTA_WEB_RZRQ_GGMX`（filter `(SCODE=…)`，个股维度时序） | `MarginStockHistPanel`（个股 Tab「两融历史」第 48 个） |
| `macro_ppi` | 工业生产者出厂价格指数月度（月份/PPI 当月指数(上年同月=100)/当月同比增长(%)/累计指数(上年同期=100)，4 列） | 东财 datacenter `RPT_ECONOMY_PPI`（页 JS `cjsj/cn/ppi.js`，月度 250 行） | `MacroAnalysisPanel`「物价指数（PPI）」section（无新 Tab） |

> `margin_stock_hist` 补齐两融组**个股维度时序**（`margin_detail`/`margin_market_stat`/
> `margin_industry` 均为市场/日期维度，口径互补不重叠）。**量纲互证（2026-11-14 茅台
> 600519）**：金额单位**元**（恒等式 `融资净买入 = 买入 − 偿还`、`两融余额 = 融资余额 +
> 融券余额`、`RQYL × SPJ ≈ RQYE` 实测成立）；`RZYEZB` 已是百分数（15058351439 ÷
> 1794192118651 × 100 = 0.839 ✓，分母总市值）；`ZDF` 已是百分数。日频 → 默认 TTL。
> `macro_ppi` 与 `macro_goods_index`（央行企业商品价格指数，厂商端）互补，本表为统计局
> PPI（居民端工业品出厂价格）；`BASE_SAME` 已是百分数（105.7−100 = 5.7 ✓）；指数口径
> 同 70 城房价指数。月频 → 24h。

### 8.40 融资融券·板块区间 + 全国股票交易统计 + 个股资金流排名（Phase 17.35）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `margin_board_interval` | 融资融券板块区间明细（板块名称/融资余额·占比/区间融资买入·偿还·净买入(元)/两融余额/融券余额·余量·净卖出，10 列，按融资余额降序） | 东财 datacenter `RPTA_WEB_BKQJYMXN`（filter `INTERVAL_TYPE`+`BOARD_TYPE`；3日 127 行业/553 概念/31 地域） | `MarginBoardIntervalPanel`（市场页「融资」Tab 第四分区，区间/板块双选择器） |
| `stock_trade_statistic` | 全国股票交易统计月度（月份/沪深两市总股本(亿股)·总市值(亿元)·成交额(亿元)·成交量(亿股)·指数高低，13 列，按月份降序） | 东财 datacenter `RPT_ECONOMY_STOCK_STATISTICS`（`/cjsj/gpjytj.html`，月度 227 月） | `MarketTablePanel` 第四表（市场页「统计」Tab） |
| `stock_fund_flow_rank` | 个股资金流排名（代码/名称/最新价/涨跌幅/主力·超大单·大单·中单·小单 净流入(亿)·净占比(%)，14 列，按净额排序） | 东财 push2 clist（`fid` f62/f66/f72/f78/f84 可排序，`order` 可反向；全市场 5225 只） | `FundFlowPanel`「个股」子页签（市场页「资金」Tab 第四分区） |

> **与既有 feature 分工**：`margin_industry`（§8.26 前批次）为板块**当日**口径余额分布，
> 本组 `margin_board_interval` 补**区间**口径（3/5/10 日融资买卖净额），板块维度互补不重叠；
> `stock_fund_flow_rank` 补齐资金流组**个股当日排名**（`industry_/concept_` 为板块当日、
> `stock_fund_flow_hist` 为个股逐日时序）。**量纲互证（2026-11-14 数值自洽）**：
> 板块区间金额单位**元**（恒等式 `融资净买入 = 买入 − 偿还`、`两融余额 = 融资余额 +
> 融券余额` ✓，`FIN_BALANCE_RATIO` 已是百分数且分母 `NOTLIMITED_MARKETCAP_A` 实测吻合）；
> 交易统计 亿股/亿元（总市值÷总股本 = 12.15 元/股、月成交额÷成交量 = 16.18 元/股，
> 量级合理 ✓；当月未结束字段 NULL → 后端跳过不发）；资金流排名 `fltt=2` 下价格已是小数、
> 净额元→亿、占比已是百分数（恒等式 `主力 = 超大单 + 大单`、`主力+中单+小单 ≈ 0` ✓，
> 华胜天成 10.78 亿 = 11.77 − 0.99）。**push2 通道注记**：Phase 17.08 留档「整机拒连」
> 本轮复测部分恢复——域名直连仍间歇被掐（系统代理干扰），模块沿用 `fund_flow_hist` 的
> **IP 直连降级**（47.112.165.11 / 43.144.251.121）。**同域判定不重复接入**：
> `RPT_BILLBOARD_STATISTICS`（个股上榜次数 1/3/6 月）与 `lhb_stock_statistic` 同域；
> `RPT_TRADE_BACK_PROFILE`（营业部回报含全称）与 `lhb_seat_return` 同域。
> **不暴露**：`FIN_BALANCE_DIFF`（疑期初余额，语义未核实）、`f204/f205/f206`（恒 "-"）、
> 内部 `*_CODE`。板块区间/交易统计 24h 缓存，资金流排名实时（默认 TTL）。
> e2e（2026-11-13 行业 3日：半导体融资余额 1594.22 亿居首；2026-10 沪成交 126677.75 亿元 /
> 深成交 145039.49 亿元；华胜天成主力净流入 10.78 亿 / 42.94% 居首）。

### 8.41 融资融券·市场历史 + 增减持市场概况（Phase 17.36）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `margin_market_hist` | 融资融券市场历史时序（日期/融资余额·买入·偿还·净买入(元)/融券余量·余额·卖出量(股·元)/两融余额/融资余额占比(%)/指数收盘·涨跌幅，12 列，按日期降序） | 东财 datacenter `RPTA_WEB_RZRQ_LSSH`（filter `SCDM`：007 沪证 4037 日 / 001 深证 4036 日） | `MarginMarketHistPanel`（市场页「融资」Tab 第五分区，沪/深选择器） |
| `holder_change_summary` | 股东/高管增减持市场概况（日期/增持·减持 金额(万元)·次数/净变动金额(万元)/增持·减持·净变动 股数(万股)/沪深300 收盘·涨跌幅，11 列，按期降序） | 东财 datacenter `RPTA_WEB_GDSCTJ`（股东）/ `RPTA_WEB_GGSCTJ`（高管），`params.kind` 二口径 × `params.period` 日/月/季三粒度 | `HolderChangeSummaryPanel`（市场页「增减持榜」Tab 顶部，口径/粒度双选择器） |

> `margin_market_hist` 为 `margin_market_stat`（akshare 交易所口径）的同维度东财直连
> **增强版**（同一时序 + 指数联动 + 融资余额占比），两 feature 口径互补保留不替换；
> 深证数据滞后一交易日为常态。**量纲互证（2026-11-15 沪证 2026-11-13）**：恒等式
> `融资净买入 = 买入 − 偿还`（73820243959 − 82492029916 = −8671785957 ✓）、
> `两融余额 = 融资余额 + 融券余额` ✓、`融券净卖出量 = 卖出量 − 偿还量` ✓；
> `RZYEZB` 已是百分数（分母流通市值 `LTSZ` 1169263907994÷57290290000000×100 = 2.04 ✓）。
> `holder_change_summary` 的 `GDSCTJ`/`GGSCTJ` **语义破解（页 JS `scgk_chart.getData`
> + 页 HTML `#filter_type_ul` 实测，17.10 留档「语义待核」解除）**：`TYPE` 为**时间粒度**
> （1=日/2=月/3=季，非指数类型）；`SECURITYCODE` 恒 000300（沪深300，`NEW`/`CHG` 为配套
> 指数行情）；`ZCGFJE/JCGFJE` 增持/减持金额**元**（恒等式 `GFBDJJE = ZCGFJE − JCGFJE`
> ✓；量级互证：高管月增持合计 10.8 亿 ≈ 近一月增持榜 Top 中国平安 6.37 亿 + 其余 ✓）；
> `ZCGFSL/JCGFSL` 股数**股**（`GFBDJSL = ZCGFSL − JCGFSL` ✓；均价 42.6 元/股合理 ✓）；
> `ZCJS/JCJS` 增持/减持次数。**与既有 feature 分工**：`holder_change_rank`（§8.18）为
> 个股排名、`insider_change_chart` 为逐条明细，本 feature 为**市场汇总时序**，互补不重叠。
> 两 feature 均 24h 缓存。e2e（沪证 2026-11-13 融资余额 11692.64 亿 / 净买入 −86.72 亿 /
> 指数 3634.35；股东日 2026-11-12 增持 3.49 亿/3 次、减持 1.13 亿/4 次；高管月 2026-10
> 增持 10.80 亿/72 次、减持 22.03 亿/84 次）。

### 8.42 十大股东 + 两融市场历史合计（Phase 17.37）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `top_holders` | 十大股东（报告期/排名/股东名称/股份类型/持股数量(股)/持股比例(%)/持股市值(亿)/持股变动，8 列，报告期降序·期内排名升序） | 东财 F10 `RPT_F10_EH_HOLDERS`（个股过滤 `SECUCODE`，缺省自动发现最新报告期） | `TopHoldersPanel`（个股 Tab「十大股东」第 49 个） |
| `tick_big_trades` | 大笔成交复盘（时间/方向(买入·卖出·中性)/价格(元)/成交量(手)/成交额(万)，5 列，时间倒序） | 腾讯分笔 `stock.gtimg.cn`（T-1 日归档，二分探最新页，尾盘大单短线复盘素材） | `TickBigTradesPanel`（个股 Tab「大笔成交」第 50 个） |
| `margin_market_hist`（扩展） | **新增 `market=total`**：全市场（含北交所）两融合计时序，走 `RPTA_RZRQ_LSHJ`（4036 日） | 东财 datacenter `RPTA_RZRQ_LSHJ` | `MarginMarketHistPanel` 增「全市场」chip（市场页「融资」Tab） |

> `top_holders` 与 ``free_holders``（十大**流通**股东，Phase 12.02）互补：含限售股份
> （茅台 2026-09-30 榜首集团持股 54.5% 在流通表中不出现）。**量纲互证（2026-11-15）**：
> `HOLD_NUM` 单位**股**（6.81 亿股 ✓）；`HOLD_NUM_RATIO` 已是百分数且与总股本互证
> （681282935 ÷ 1250081601 × 100 = 54.50 ✓）；`HOLDER_MARKET_CAP` 单位**元**（6.81 亿股
> × 收盘 ≈ 8574.76 亿 ✓）。**`market=total` 判定**：2026-11-12 合计 RZYE 22738.3 亿 ≠
> 沪 11779.4 + 深 10883.9 = 22663.3 亿，差值 75 亿即北交所两融（LSSH 无北证单列）——
> 合计表 `NEW`/`ZDF` 为沪深300 收盘/涨跌幅（与增减持概况同源 11-12 收盘 4043.93 ✓）。
> 不暴露：内部 `*_CODE`、`IS_HOLDORG`/`IS_REPORT` 标记、语义重复的三份变动文本。
> 均 24h 缓存。e2e（茅台当期十大 10 行 榜首 54.50%/8574.76 亿；全市场合计 60 期
> 2026-11-12 融资余额 22738.31 亿 / 两融余额 23028.65 亿）。

### 8.9 关联交易 / 期权龙虎榜（Phase 16.03，东财数据中心）

| feature | 说明 | 数据源 | 面板 |
|---------|------|--------|------|
| `related_trade` | 关联交易明细（关联方/关系/是否控制方/交易方式/金额/起始截止日） | 东财 datacenter `RPT_RELATED_TRADE` | `RelatedTradePanel`（个股 Tab「关联交易」） |
| `option_billboard` | ETF 期权会员榜单（认购/认沽 × 交易量/持仓量四榜，长表） | 东财 datacenter `RPT_IF_BILLBOARD_TD` | `OptionBillboardPanel`（市场页「期权」Tab，缺省沪深300ETF嘉实 159919） |

> 关联交易金额为**万元**（与公告原文互证：立航科技 8000 万借款、博瑞传播 1800 万增资均吻合）；
> `TRADE_PROFILE` 交易简介为数千字长文本，后端**显式选列排除**。期权榜单两类字段不同——
> 交易量榜（`BILLBOARD_TYPE=01`，SELL_VOLUME 卖出量）与持仓量榜（`02`，BUY_POSITION 持买仓量），
> 后端统一为「榜单/排名/会员/数值/变动/净值/占比%」长表并过滤全空占位行；榜单缺省取该标的
> 最新有数据日，`target`/`top_n` 可经 params 覆盖。

---

## 9. AI 多智能体分析

本平台区别于通达信的核心功能。

### 9.1 多智能体研究流程 ✅

- **分析师团队**（可勾选）：
  - **Market Analyst** — 技术面（K线/指标/量价）
  - **Sentiment Analyst** — 市场情绪（社交媒体/热度）
  - **News Analyst** — 新闻与事件
  - **Fundamentals Analyst** — 基本面（财报/估值）
- **研究深度**：浅度（1 轮辩论）/ 中度（3 轮）/ 深度（5 轮）——多空研究员 + 研究经理辩论后产出最终交易决策（买入/卖出/观望 + 置信度）。
- **两步工作流**：先预览/确认市场数据（`MarketDataPanel`），再启动分析，避免脏数据白跑全程。
- **断点续析**：分析过程自动存 checkpoint，可中断后恢复（`GET /api/checkpoints/{ticker}`）。

### 9.2 多 LLM 平台配置 ✅

- **功能**：同时配置多个 LLM 平台（自定义名称 + 提供商协议 + API Key + 代理 URL），快速/深度模型可分别选自不同平台（如：深度用 Claude，快速用 GLM）。
- **连通性验证**：「查询可用模型」按钮实时探测代理的 `/v1/models`，成功后显示平台健康状态（绿点）。
- **API**：`GET /api/providers`（提供商目录）；`GET /api/models/{provider}?proxy_url=&api_key=`（代理模型探测）。

### 9.3 报告与可视化 ✅

- **报告渲染**：Markdown 分节标签页 + 关键词智能高亮（交易信号/指标/风险等级），支持搜索。
- **报告图表**：K线、MACD、RSI、布林带、资金流、信号仪表盘、基本面卡片、新闻流 8 类组件自动嵌入报告。
- **过程可视化**：`ProgressPanel` 实时展示各智能体进度流（SSE token 级推送）。
- **API**：`POST /api/analyze` → `GET /api/analyze/{task_id}/stream`（SSE）→ `GET /api/report/{task_id}`。

---

## 10. 数据源与缓存

### 10.1 数据源路由（6 大 vendor）✅

| Vendor | 定位 | 覆盖 |
|--------|------|------|
| `a_stock` | A股主数据源 | 行情/基本面/新闻/信号数据全套 |
| `akshare` | A股备选数据源（可选依赖） | 与 a_stock 同构的 17 个函数，配置切换 |
| `yfinance` | 全球市场 | 美股/港股/外汇/加密 |
| `alpha_vantage` | 全球补充 | 基本面/内幕交易/新闻 |
| `fred` | 宏观经济 | 利率/通胀/就业/GDP |
| `polymarket` | 预测市场 | 事件概率 |

- **配置方式**：`data_vendors` 按类别指定主源，逗号分隔多源自动故障转移（如 `"akshare,yfinance"`）；工具级 `tool_vendors` 可精确覆盖到单个方法。
- **无数据哨兵**：所有源都无数据时返回明确 `NO_DATA_AVAILABLE` 说明（禁止模型编造数值）。
- **后端模块**：`tradingagents/dataflows/interface.py` → `route_to_vendor()`。

### 10.2 PostgreSQL 缓存 + 永久归档 ✅

- **TTL 缓存（`data_cache` 表）**：行情与指标数据写 PG 缓存（PG 不可用时降级 SQLite 落盘），交易时段 TTL 4h / 盘后 24h，可按标的/类型清理。`POST /api/cache/clear` 只清此表。
- **永久归档（`data_history` 表）**：所有经 `CacheManager.set()` 写入的市场与个股数据同步归档一份每日快照，**永不删除**——清缓存、TTL 过期均不影响归档。主键 `(ticker, data_type, trade_date, param_hash)`：同日重复写入仅更新（保留当日最终快照），不同参数变体各自保留。`date` 为非日期值（如 `"latest"`）时按当天归档。
- **归档查询 API**：`GET /api/history?data_type=market_overview[&ticker=&date=&limit=]` 查快照明细；`GET /api/history/types` 列出已归档类型及天数范围。
- **后端模块**：`tradingagents/cache/manager.py` → `CacheManager._pg_archive()`（`set()` 写穿透）。

### 10.3 SQLite 本地缓存 ✅

- **功能**：行情与指标数据落盘缓存（每标的一个 .db，WAL 模式避免锁冲突），TTL 过期（默认 24h），可强制刷新、按标的/按时间清理。
- **容量上限**：500MB。
- **API**：`POST /api/cache/clear`；`GET /api/cache/stats`。
- **后端模块**：`data_center/cache.py` → `CacheManager`；上层 `DataCenter.get_ohlcv()` 自动"缓存优先、未命中回源"。

---

## 11. API 接口总览

FastAPI 后端（默认 `http://127.0.0.1:8000`），共 30+ 端点：

### 分析流程

| 方法 | 端点 | 说明 |
|------|------|------|
| POST | `/api/analyze` | 启动多智能体分析（支持断点恢复） |
| GET | `/api/analyze/{task_id}/stream` | SSE 进度/token 流 |
| GET | `/api/report/{task_id}` | 获取最终报告 |
| GET | `/api/report/{task_id}/sections/{section}` | 分节获取报告 |
| GET | `/api/checkpoints` · `/api/checkpoints/{ticker}` | 断点查询 |

### 行情与图表

| 方法 | 端点 | 说明 |
|------|------|------|
| POST | `/api/market-data` | 分析前市场数据包 |
| POST | `/api/chart-data` | K线 + 指标数据 |
| POST | `/api/realtime-prices` | 批量实时报价 |
| WS | `/ws/realtime` | 实时行情推送 |
| POST | `/api/astock-features` | A股特色数据分发（144 个 feature key，142 结构化，见 §8） |
| GET | `/api/global-quotes` | 港股/美股行情分页（market=hk\|us，板块筛选/搜索/排序/分页，见 §2.5） |
| GET | `/api/global-indices` | 全球指数快照（A 股四 + 港股三 + 美股三大，腾讯源，见 §2.5） |

### 交易工具

| 方法 | 端点 | 说明 |
|------|------|------|
| POST | `/api/screener` | 条件/模板/自然语言选股 |
| GET | `/api/portfolio` | 持仓汇总 |
| POST | `/api/portfolio/trade` | 模拟下单 |
| GET | `/api/portfolio/history` | 成交记录 |
| GET | `/api/portfolio/nav` | 净值曲线 |
| POST | `/api/portfolio/reset` | 重置账户 |
| POST | `/api/backtest` | 策略/AI 决策回测 📋 |

### 系统与配置

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/` · `/api/today` | 健康检查 / 当前交易日 |
| GET/POST | `/api/config` | 运行配置读写 |
| GET | `/api/providers` | LLM 提供商目录 |
| GET | `/api/models/{provider}` | 模型列表（支持代理探测） |
| POST | `/api/cache/clear` · GET `/api/cache/stats` | 缓存管理 |

---

## 12. 通达信功能对照表

| 通达信功能 | 本平台对应 | 状态 |
|-----------|-----------|------|
| **市场全景图** | — | 📋 Phase 8 规划 |
| K线图（多周期） | TradingViewChart + 13 种周期 | ✅ |
| 分时图 | 实时行情轮询 + 日内分钟K | ⚠️ 无独立分时页面 |
| 技术指标（200+） | 25 种（常用集）+ 参数调整 | ⚠️ 数量少于 TDX，核心指标齐 |
| 画线工具 | 15 种 + 撤销重做 + 样式 | ✅ |
| 智能选股 | 50 字段 × 10 运算符 + 10 模板 | ✅ |
| 定制选股（公式） | 自定义 Filter 组合 | ⚠️ 无公式编辑器 |
| 价格预警 | AlertPanel + 桌面通知 | ✅（本地） |
| 条件预警（指标） | SignalEngine 7 条件（3 求值） | ⚠️ |
| 模拟炒股 | PortfolioPanel + 组合引擎 | ✅ |
| 盘后复盘 | ReplayControls 逐根回放 | ✅ |
| 多窗口看盘 | 1×1 / 1×2 / 2×2 布局 | ✅ |
| 自选股板块 | WatchlistPanel 多分组 | ✅（本地） |
| 筹码分布 | ChipPanel | ✅ |
| 龙虎榜 | DragonTigerPanel | ✅ |
| 北向资金 | NorthboundPanel | ✅ |
| 概念/行业板块 | ConceptPanel | ✅ |
| 盈利预测 | ProfitForecastPanel | ✅ |
| 解禁日历 | LockupPanel | ✅ |
| 人气榜 | HotStockPanel | ✅ |
| 三大报表 | FinancialStatementPanel | ✅ |
| 新股中心 | IpoCenterPanel（发行+上市预告，结构化） | ✅ |
| 融资融券 | MarginTradingPanel（明细+市场统计，结构化） | ✅ |
| 投资日历（综合） | InvestmentCalendarPanel（结构化） | ✅ |
| 龙虎榜席位活跃度 | DragonActivityPanel（席位+个股排行，结构化） | ✅ |
| 消息面/资讯 | NewsFeed + 新闻智能体 | ✅ |
| 交易下单（实盘） | 无（合规边界，仅模拟） | ❌ 不做 |
| **AI 多智能体研究** | 通达信没有 | ⭐ 本平台独有 |
| **AI 决策回测** | 通达信没有 | ⭐ 本平台独有 |

---

## 13. 已知差距与后续路线

如实列出当前实现与完整愿景之间的差距（按优先级）。

> **2026-11-19 快照**：#1/2/4/5/6/8/9/10 已收口；#3 NL 离线解析已强化（规则表驱动，Phase 17.42）；
> #7 后端 29 + GUI 副图 14 指标（常用核心覆盖）；#11 显式警示（终态）；#12 数据中心域已对齐
> （外部阻塞项见该行「方向」列：盘口异动待盘中验证、NORTHSTA 待 EM 恢复、美股 NASDAQ/AMEX 全量待 CDN 窗口）。

| # | 差距 | 现状 | 方向 |
|---|------|------|------|
| 1 | ~~回测无 GUI~~ | **已实现（文档过时，2026-10-02 审计）**：`BacktestSection.tsx` 已挂 ReportPanel（报告页），`backtest-utils.ts` + 测试俱在 | — |
| 2 | ~~预警条件 3/7 求值~~ | **已消除（2026-10-02，Phase 17.02）**：引擎 7 类条件全实现；服务端 `POST /api/alerts/check` 自动求指标值（RSI/MACD/KDJ 等 15 种主线值，日线 400 日窗）；GUI 实时报价驱动防抖检查循环（30s/ticker），成交量/指标/上穿下穿四类真正可触发并推送 Tauri 通知 | — |
| 3 | 自然语言选股引擎离线路径为正则 | **已强化（2026-11-19，Phase 17.41）**：离线解析器重写为规则表驱动（`parse_nl_query`）——中文比较词归一（大于/超过/高于→GT、不低于/至少→GTE、小于/低于→LT、不超过/至多→LTE、后置「以上/以下/以内」）、数值区间（`50-200亿`/`50亿到200亿之间`→BETWEEN，首数单位继承）、单位换算（市值 万亿/千亿/亿/千万/万→元）、新增字段（换手率/量比/股价/流通市值/营收增长）、行业关键词扩至 19 个、排序意图（按涨幅排序/市值最大/PE 最低→screen sort_by）；HTTP 主路径仍为 LLM 结构化解析，离线规则为其回退 | 引擎 `screen_natural()` 离线回退（已强化） |
| 4 | ~~`export_image` 占位~~ | **已实现（文档过时，2026-10-02 审计）**：`chart_export.py` matplotlib 渲染器（K线+均线+水印，250 行）+ `POST /api/chart-export`（缺 matplotlib 503 / 无数据 404）+ 12 测试通过 | — |
| 5 | ~~自选股仅存本地~~ | **已实现（文档过时，2026-10-02 审计）**：`watchlist.py` SQLite sync（组+条目+墓碑，newer-wins）+ `GET/PUT /api/watchlist` + `tests/test_watchlist_api.py`；`WatchlistPanel` mount 拉 `loadFromServer`、变更推 `syncToServer` | — |
| 6 | ~~分时图缺独立页~~ | **已实现（文档过时，2026-10-02 审计）**：`IntradayTimeline.tsx` 已挂 `TradingViewLayout`（两处使用） | — |
| 7 | 指标数量 ~~25~~ **29**（后端）+ **14**（GUI 副图）+ **9**（GUI 主图 overlay，BOLL 三线）vs TDX 200+ | 常用核心已覆盖；后端 Phase 17.03 新增 BBI/DKX/PSY/TD9；**GUI 副图 Phase 17.43 新增 BIAS/OBV/VR/MTM/TRIX**（与后端公式同口径）；**GUI 主图 overlay Phase 17.49 新增 BBI/SAR（TDX 风格递推 + 翻转点着色 17.50）、Phase 17.51 新增 BOLL 通道（上中下三线，中轨虚线）**——客户端自算，仅在选中时 compute | 薛斯通道（XS 公式变体多）等按需增量 |
| 8 | ~~3 个 feature 无前端消费者~~ | **已消除（2026-09-29，Phase 15.03）**：`macro_overview` → 宏观 Tab 速览条、`stock_info_panel` → 个股 Tab「个股资料」四节表、`insider_change_chart` → 市场「增减持」Tab（三者全转结构化，passthrough 5 → 2） | — |
| 9 | ~~`margin_industry` 后端占位~~ | **已消除（2026-09-29）**：接东财 `RPTA_WEB_BKJYMXN`，127 行业 / 502 概念结构化 | — |
| 10 | ~~`hk_ipo` 数据错标~~ | **已消除（工单 08）**：换源阿斯达克 aastocks，`HkIpoPanel` 结构化双分区 | — |
| 11 | `us_ipo` / `neeq` 无公开源 | 显式「暂不提供」警示 | SEC EDGAR / neeq.com.cn 官方站解析器 |
| 12 | 东财数据中心尚未覆盖的域 | **东财数据中心域已对齐（2026-09-29 ~ 11-16，Phase 15.01~17.37）**：商誉/股东大会（§8.5）、增发配股/估值分析/高管持股（§8.6）、重大合同/并购重组（§8.7）、委托理财/预约披露（§8.8）、关联交易/期权龙虎榜（§8.9）、转融通（§8.10）、停复牌/公司证券投资（§8.11）、业绩报表（§8.12）、核心题材（§8.13，东财 F10 接口）、涨停板行情五池（§8.14，东财 push2ex）、千股千评（§8.15）、指数成分股（§8.16，13 宽基指数）、一致行动人（§8.17）、股东/高管增减持排名（§8.18）、沪深港通三视图（§8.19）、国家队/重要机构持股四视图（§8.20）、沪深港通持股四视图（§8.21）、机构持仓股六类型（§8.22，东财 zlsj 域）、限售解禁三视图（§8.23，东财 xsjj 域）、股东户数排行（§8.24，东财 gdhs 域）、打新收益率（§8.25，东财 RPTA_APP_IPOAPPLY）、宏观·银行货币（§8.26，东财 RPT_ECONOMY_*）、机构调研明细（§8.27，东财 RPT_ORG_SURVEY）、货币供应量 M2/M1/M0（§8.26 补，东财 RPT_ECONOMY_CURRENCY_SUPPLY）、宏观增长与需求（§8.28，东财 RPT_ECONOMY_TOTAL_RETAIL/INDUS_GROW/ASSET_INVEST）、宏观对外经济（§8.29，东财 RPT_ECONOMY_CUSTOMS/GOLD_CURRENCY）、宏观财政收支（§8.30，东财 RPT_ECONOMY_INCOME/TAX）、宏观景气与价格指数（§8.31，东财 RPT_ECONOMY_BOOM_INDEX/FAITH_INDEX/GOODS_INDEX）、宏观货币补充与外商直接投资（§8.32，东财 RPT_ECONOMY_FOREX_DEPOSIT/FOREX_LOAN/FDI_NEW）、70城房价指数（§8.33，东财 RPT_ECONOMY_HOUSE_PRICE）、利率与国债收益率（§8.34，东财 RPTA_WEB_RATE/TREASURYYIELD）、资金流向历史（§8.35，东财 push2his fflow/daykline）、成品油价格（§8.36，东财 RPTA_WEB_YJ_JH/BD）、龙虎榜·机构与个股统计（§8.37，东财 RPT_ORGANIZATION_*/RPT_BILLBOARD_TRADEALLNEW）、**龙虎榜·营业部统计三视图（§8.38，东财 RPT_OPERATEDEPT_*/RPT_RATEDEPT_RETURNT_RANKING，lhb 域收口）**、**个股融资融券历史 + 宏观 PPI（§8.39，东财 RPTA_WEB_RZRQ_GGMX / RPT_ECONOMY_PPI）**、**两融板块区间 + 全国股票交易统计 + 个股资金流排名（§8.40，东财 RPTA_WEB_BKQJYMXN / RPT_ECONOMY_STOCK_STATISTICS / push2 clist，push2 通道复活）**、**两融市场历史 + 增减持市场概况（§8.41，东财 RPTA_WEB_RZRQ_LSSH / GDSCTJ+GGSCTJ 语义破解）**、**十大股东 + 两融合计（§8.42，东财 RPT_F10_EH_HOLDERS / RPTA_RZRQ_LSHJ）**、**港美股行情列表（§2.5，push2 clist m:116/m:105-107 全集 + 腾讯 r_hk/us 批量行情）** | 北向每日个股 `RPT_MUTUAL_STOCK_NORTHSTA`（2026-11-14 复测仍 9701 繁忙，akshare 同样，留档待恢复）；盘口异动 `push2ex getAllStockChanges`（**终态 2026-11-28 周五盘中实测**：21 类型码 × 3 token 变体全部 rc=205 空（date 变体同空）；同域 push2ex 涨停池同窗口实测有数据 → push2ex 域可达、仅 getAllStockChanges 单 endpoint 停更，不再候选；已由腾讯 T-1 分笔自算替代（Phase 17.68 `tick_big_trades`，§8.42 补充））；`RPT_MUTUAL_HOLD`（2026-11-14 复测已恢复 code=0，但实测**季频**且与 `RPT_MUTUAL_HOLDRANK_NEW`（hsgt_hold 北向个股排行）同域 → 不重复接入）；`RPT_NATIONAL_MARKET_STATISTICS`（国家队分市场统计，源止于 2021-12-31 已停更，留档）；`RPT_MUTUAL_BOARD_HOLDRANK_WEB`（源止于 2024-08-16 已停更）；`RPT_BILLBOARD_STATISTICS`（个股上榜次数 1/3/6 月，与 `lhb_stock_statistic` 同域不重复接入，2026-11-15 判定）；`RPT_TRADE_BACK_PROFILE`（营业部回报含全称，与 `lhb_seat_return` 同域不重复接入，2026-11-15 判定）；`RPTA_RZRQ_LSDB`（两融历史对比，4037 行，与 `margin_market_hist` LSSH/LSHJ 同域不重复接入，2026-11-15 判定）；港股 t:2 人民币柜台类（1324 只 89xxx-R，语义未核实不拉取，留档） |

> 已消除的历史差距：新股中心、融资融券、投资日历、席位/个股活跃度、市场全景图页面、行业对比/股东动向/三大报表专属面板、性能基准测试（`tests/test_performance_benchmarks.py`）、`margin_industry` 真源、一致预期/股指期货/更名-ST/港股新股的专属结构化面板、商誉四表 + 股东大会（2026-09-29 Phase 15.01）——均已在 Phase 7–15 及 2026-09-29 两批收口中落地。

---

*交互层功能基于 2026-08-29 代码库事实编写；§8 A股数据侧按 2026-11-19 收敛后的状态重写（144 feature / 142 结构化 / 2 passthrough）。全量功能由后端全量测试 + 前端测试覆盖（2026-11-15 ~ 19：Phase 17.34 营业部统计三视图 + 个股两融历史 + 宏观 PPI；Phase 17.35 两融板块区间 + 全国股票交易统计 + 个股资金流排名 push2 复活；Phase 17.36 两融市场历史 + 增减持市场概况语义破解；Phase 17.37 十大股东 + 两融合计 + 港美股行情列表 `GET /api/global-quotes`；Phase 17.38 接线审计门禁 + 缓存择优加固；Phase 17.39 港股全量拉取复核 + 全球指数概览条 `GET /api/global-indices`；Phase 17.40 板块资金流历史）。*
