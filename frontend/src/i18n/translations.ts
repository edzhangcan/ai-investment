export type LanguageMode = 'en' | 'zh' | 'hybrid';

export interface Translations {
  // Navigation & General
  appSubtitle: string;
  searchPlaceholder: string;
  searchButton: string;
  tabPreMarket: string;
  tabTooBusy: string;
  tabPortfolioLedger: string;
  tabEquityLab: string;
  tabMacroRegime: string;
  plainTalkOn: string;
  starred: string;
  addStar: string;
  source: string;
  currentMarketPrice: string;
  calcButtonTitle: string;
  discordButtonTitle: string;
  themeLight: string;
  themeDark: string;
  exportMemoBtn: string;
  backToMacro: string;
  exportMemoModalTitle: string;
  exportMemoModalSubtitle: string;
  exportMemoStyledPreview: string;
  exportMemoRawMarkdown: string;
  exportMemoDownloadMd: string;
  exportMemoPrintPdf: string;
  exportMemoCopied: string;
  exportMemoCopy: string;

  // PL-722: News & Portfolio Intelligence

  // Startup Loading Screen

  // Macro Dashboard & Scanner Bar
  cycleStage: string;
  indicator: string;
  value: string;
  impact: string;

  // Recommendations Grid
  recsTitle: string;
  recsSubtitle: string;
  refreshRecommendations: string;
  refreshingPicks: string;
  catSectorChampions: string;
  catMarketLeaders: string;
  catGoldNuggets: string;
  catSectorDesc: string;
  catLeaderDesc: string;
  catGoldDesc: string;
  drillDownAnalysis: string;
  score: string;

  // Key Metrics Labels
  freeCashFlow: string;
  peRatio: string;
  moatRating: string;
  buyZone: string;
  fairValue: string;
  fcfQualityAssessment: string;
  guidanceShiftDeltas: string;

  // Debate Arena & Verdicts
  debateTitle: string;
  debateSubtitle: string;
  bullCase: string;
  bearCase: string;
  retrieveGroundTruthBtn: string;
  retrievingGroundTruth: string;
  groundTruthVerifiedSuccess: string;
  cioVerdict: string;
  riskReward: string;
  recommendedBuyBracket: string;
  positionSizing: string;
  judgeSummary: string;
  keyUpsideCatalyst: string;
  keyDownsideRisk: string;
  shareVerdictBtn: string;
  shareVerdictModalTitle: string;
  shareVerdictModalSubtitle: string;
  shareVerdictPreviewTab: string;
  shareVerdictMarkdownTab: string;
  shareVerdictCopyBtn: string;
  shareVerdictCopied: string;
  shareVerdictDownloadMd: string;
  shareVerdictClose: string;
  shareVerdictTooltip: string;
  shareVerdictAttribution: string;
  shareVerdictHeaderBull: string;
  shareVerdictHeaderBear: string;
  shareVerdictHeaderCIO: string;

  // Soul Check, Regime & Falsification
  trendTemperatureTitle: string;
  rightSideBattingZone: string;
  leftSideObservation: string;
  bayesianPriorTitle: string;
  narrativePenetrationTitle: string;
  falsificationBreachedWarning: string;
  falsificationBreachedDesc: string;
  notifyFalsificationBtn: string;
  falsificationNotified: string;
  assetDiagnosisTitle: string;
  implied10YCeilingLabel: string;
  prosperityTrapLabel: string;
  trapTriggered: string;
  trapSafe: string;

  // Pricing Chart & Timing
  pricingOverlay: string;
  valuationStatus: string;
  idealBuyRange: string;

  // SEC Text Mining Viewer
  secTitle: string;
  secSubtitle: string;
  insertedDisclaimer: string;
  removedDisclaimer: string;
  extractedKeywordTrends: string;
  comparisonPeriod: string;

  // Quantitative Backtest Viewer
  backtestTitle: string;
  backtestSubtitle: string;
  filingYear: string;
  returnHeader: string;
  cagr: string;
  sharpeRatio: string;
  maxDrawdown: string;
  winRate: string;
  alpha: string;
  riskFreeRate: string;
  peakToTroughRisk: string;
  outperformedBenchmark: string;

  // Fundamental Review Section

  // Hover Card Everyday Analogy
  everydayAnalogyHeader: string;

  // Watchlist Drawer
  watchlistTitle: string;
  tickerPlaceholder: string;
  companyPlaceholder: string;
  addWatchlistBtn: string;
  targetPrice: string;

  // Portfolio Calculator Modal

  // Discord Push Alert Modal
  discordModalTitle: string;
  discordModalSubtitle: string;
  discordDirectWebhookBadge: string;
  discordGuideStep1: string;
  discordGuideStep2: string;
  discordGuideStep3: string;
  discordChannelStatus: string;
  discordConnected: string;
  discordNotConfigured: string;
  discordWebhookInputLabel: string;
  discordEnableToggleTitle: string;
  discordEnableToggleDesc: string;
  discordTestChannelsTitle: string;
  discordTestChannelsSub: string;
  discordTestBuyBtn: string;
  discordTestSellBtn: string;
  discordTestEodBtn: string;
  discordTestPreMarketBtn: string;
  discordConnTestBtn: string;
  discordSaveConfigBtn: string;
  discordSavingBtn: string;
  discordSavedSuccess: string;
  discordSaveFailed: string;
  discordEnterUrlFirst: string;
  discordConnTestSuccess: string;
  discordBuySuccess: string;
  discordSellSuccess: string;
  discordEodSuccess: string;
  discordPreMarketSuccess: string;
  discordDispatchFailed: string;

  // In-App Notification Center & Alerts
  notificationCenterTitle: string;
  notificationInbox: string;
  notificationCenterAria: string;
  clearAllNotifications: string;
  noNotificationsTitle: string;
  noNotificationsDesc: string;
  checkAlertsNow: string;
  checkingAlerts: string;
  dismissNotification: string;

  // Responsive Left-Side Navigation Drawer (Workstation Hub)
  navDrawerTitle: string;
  navDrawerSubtitle: string;
  navGuestAnalyst: string;
  navFreeTier: string;
  navSignInPlaceholder: string;
  navWatchlistDesc: string;
  navDiscordDesc: string;
  navValuationDesc: string;
  navCalcDesc: string;
  navCloseDrawer: string;

  // Watchlist Sync
  syncTargetsSuccess: string;

  // Alert Sensitivity & Valuation Range Settings
  settingsButtonTitle: string;
  settingsModalTitle: string;
  settingsTabGlobal: string;
  settingsGlobalMosTitle: string;
  settingsGlobalMosSubtitle: string;
  settingsMosAggressive: string;
  settingsMosBalanced: string;
  settingsMosConservative: string;
  settingsMosDeepValue: string;
  settingsAnchorModeTitle: string;
  settingsAnchorModeSubtitle: string;
  settingsAnchorAdaptive: string;
  settingsAnchorAdaptiveDesc: string;
  settingsAnchorStrict: string;
  settingsAnchorStrictDesc: string;
  settingsAnchorTactical: string;
  settingsAnchorTacticalDesc: string;
  settingsResetBtn: string;
  settingsResetConfirm: string;
  settingsSaveBtn: string;
  settingsSavingBtn: string;
  settingsSavedSuccess: string;
  settingsResetSuccess: string;
  settingsSaveFailed: string;
  settingsTradeoffNoticeTitle: string;
  settingsTradeoffNoticeDesc: string;

  // Advanced Methodology & Taxonomy Fields
  impliedCeilingTitle: string;
  reverseDcfHelpText: string;
  volumeLabel: string;
  avgVolumeLabel: string;
  volumePaceRatioLabel: string;
  volumePaceElevated: string;
  volumePaceNormal: string;
  volumePaceLight: string;
  chartSubtitleHelp: string;
  prosperityTrapAlert: string;
  soulCheckTitle: string;
  logScaleLabel: string;
  linearScaleLabel: string;
  shareholderYieldLabel: string;
  underwaterDrawdownTitle: string;
  rebalanceBonusLabel: string;
  // PL-721
  bucketHolding: string;
  bucketWatchlist: string;
  bucketRegular: string;
  buyInPrice: string;
  buyInDate: string;
  sellOffPrice: string;
  sellOffDate: string;
  realizedPnl: string;
  holdingDuration: string;
  logHoldingTitle: string;
  logHoldingSubtitle: string;
  sellHoldingTitle: string;
  postSellDestination: string;
  exitToRegular: string;
  keepOnWatchlist: string;
  sellOffBtn: string;
  buyInBtn: string;
  daysUnit: string;
}

export const TRANSLATIONS: Record<LanguageMode, Translations> = {
  en: {
    appSubtitle: "Multi-Spectrum Equity Intelligence",
    searchPlaceholder: "Search US & Canadian Stocks ($NVDA, $AAPL, $SHOP.TO, $TD.TO)...",
    searchButton: "Analyze Ticker",
    plainTalkOn: "PlainTalk Mode: ON",
    starred: "Starred",
    addStar: "+ Add Star",
    source: "Source",
    currentMarketPrice: "Current Market Price",
    calcButtonTitle: "Position Sizing Calculator",
    discordButtonTitle: "Discord Push Alerts",
    themeLight: "Light Mode",
    themeDark: "Dark Mode",
    exportMemoBtn: "Export Memo",
    backToMacro: "← Back to Macro Dashboard",
    exportMemoModalTitle: "Institutional Investment Memo Export",
    exportMemoModalSubtitle: "1-Click Export in Clean Printable PDF or Markdown",
    exportMemoStyledPreview: "Styled Preview",
    exportMemoRawMarkdown: "Raw Markdown",
    exportMemoDownloadMd: "Download .md",
    exportMemoPrintPdf: "Print / Save PDF",
    exportMemoCopied: "Copied!",
    exportMemoCopy: "Copy",

    // PL-722: News & Portfolio Intelligence


    cycleStage: "Macro Cycle Stage",
    indicator: "Economic Indicator",
    value: "Current Value",
    impact: "Portfolio Impact",

    recsTitle: "Top Macro-Driven Stock Recommendations",
    recsSubtitle: "Categorized by Macro Overweight Sectors, Blue-Chip Leaders, and Hidden Gold Nuggets",
    refreshRecommendations: "Refresh Recommendations",
    refreshingPicks: "Rotating candidate batch...",
    catSectorChampions: "Sector Overweight Champions",
    catMarketLeaders: "Core Market Leaders",
    catGoldNuggets: "Hidden Gold Nuggets",
    catSectorDesc: "High FCF leaders strictly matching active macro overweight sectors.",
    catLeaderDesc: "Blue-chip core leaders with wide economic moats and strong cash flows.",
    catGoldDesc: "Non-mainstream mid-cap / niche growth stocks with high upside potential.",
    drillDownAnalysis: "Drill Down Full Analysis",
    score: "Score",

    freeCashFlow: "Free Cash Flow (FCF)",
    peRatio: "P/E Ratio",
    moatRating: "Morningstar Moat Rating",
    buyZone: "Ideal Buy Zone",
    fairValue: "DCF Intrinsic Fair Value",
    fcfQualityAssessment: "FCF Quality Assessment",
    guidanceShiftDeltas: "5-Yr Guidance Shift Deltas",

    debateTitle: "Multi-Agent Institutional Investment Arena",
    debateSubtitle: "Bull Agent vs Bear Agent Data Debate → CIO Verdict & Evidence Verification",
    bullCase: "Bull Case Advocate",
    bearCase: "Bear Case Prosecutor",
    retrieveGroundTruthBtn: "Retrieve Ground Truth",
    retrievingGroundTruth: "Retrieving Filings...",
    groundTruthVerifiedSuccess: "Audited filing facts verified and updated!",
    cioVerdict: "Chief Investment Officer (CIO) Final Verdict",
    riskReward: "Risk / Reward Ratio",
    recommendedBuyBracket: "Recommended Entry Bracket",
    positionSizing: "Position Sizing Advice",
    judgeSummary: "CIO Decision Rationale",
    keyUpsideCatalyst: "Key Upside Catalyst",
    keyDownsideRisk: "Key Downside Risk",
    shareVerdictBtn: "Share Debate Verdict",
    shareVerdictModalTitle: "Debate Verdict & CIO Analysis",
    shareVerdictModalSubtitle: "Multi-Agent Institutional Bull vs Bear Thesis & Allocation Verdict",
    shareVerdictPreviewTab: "Formatted Preview",
    shareVerdictMarkdownTab: "Raw Markdown",
    shareVerdictCopyBtn: "Copy for Reddit / X",
    shareVerdictCopied: "Copied to Clipboard!",
    shareVerdictDownloadMd: "Download .md",
    shareVerdictClose: "Close",
    shareVerdictTooltip: "Preview and copy formatted debate verdict for Reddit, X, and Discord",
    shareVerdictAttribution: "Analysis generated by Prism Loop • Multi-Spectrum Equity Intelligence",
    shareVerdictHeaderBull: "Bull Case Advocate",
    shareVerdictHeaderBear: "Bear Case Prosecutor",
    shareVerdictHeaderCIO: "Chief Investment Officer (CIO) Verdict",

    // Soul Check, Regime & Falsification
    trendTemperatureTitle: "Trend Temperature / Batting Zone",
    rightSideBattingZone: "Right Side Batting Zone",
    leftSideObservation: "Left Side Observation",
    bayesianPriorTitle: "Bayesian Prior Confidence",
    narrativePenetrationTitle: "Narrative Penetration (10Y Ceiling)",
    falsificationBreachedWarning: "FALSIFICATION THRESHOLD BREACHED",
    falsificationBreachedDesc: "Current market price has fallen below the quantified bottom exit threshold. Counter-trend averaging down is strictly prohibited by the Investment Constitution!",
    notifyFalsificationBtn: "Dispatch Falsification Alert",
    falsificationNotified: "Falsification Alert Sent!",
    assetDiagnosisTitle: "Asset Qualitative Diagnosis",
    implied10YCeilingLabel: "Implied 10Y Profit Ceiling",
    prosperityTrapLabel: "Prosperity Trap",
    trapTriggered: "TRIGGERED",
    trapSafe: "SAFE",

    pricingOverlay: "Pricing & Technical Overlay",
    valuationStatus: "Valuation Status",
    idealBuyRange: "Ideal Buy Range",

    secTitle: "5-Year SEC 10-K & SEDAR+ Text Mining Pipeline",
    secSubtitle: "Algorithmic extraction of executive risk disclaimer mutations over 5 reporting years",
    insertedDisclaimer: "Inserted Risk Disclaimers",
    removedDisclaimer: "Removed Disclaimers",
    extractedKeywordTrends: "Extracted Keyword Trends",
    comparisonPeriod: "Comparison Period",

    backtestTitle: "5-Year Historical Quantitative Strategy Backtest",
    backtestSubtitle: "Simulated 5-year rolling returns, Sharpe Ratio, Max Drawdown & CAGR vs Benchmark",
    filingYear: "Year",
    returnHeader: "Return",
    cagr: "CAGR (Annual Return)",
    sharpeRatio: "Sharpe Ratio",
    maxDrawdown: "Max Drawdown",
    winRate: "Win Rate vs Benchmark",
    alpha: "Alpha (Excess Return)",
    riskFreeRate: "Risk-free rate: 3.5%",
    peakToTroughRisk: "Peak-to-trough risk",
    outperformedBenchmark: "Outperformed benchmark",


    everydayAnalogyHeader: "Everyday Analogy:",

    watchlistTitle: "Watchlist & Price Alerts",
    tickerPlaceholder: "Ticker ($NVDA, $TD.TO)",
    companyPlaceholder: "Company Name (Optional)",
    addWatchlistBtn: "Add to Watchlist",
    targetPrice: "Target Price",


    discordModalTitle: "Discord Push Alerts",
    discordModalSubtitle: "Real-time automated institutional alerts sent directly to your Discord server.",
    discordDirectWebhookBadge: "Direct Webhook Delivery",
    discordGuideStep1: "Open Discord → Server/Channel Settings → Integrations.",
    discordGuideStep2: "Click Webhooks → Create New Webhook.",
    discordGuideStep3: "Copy the Webhook URL and paste it below.",
    discordChannelStatus: "Channel Status:",
    discordConnected: "Connected",
    discordNotConfigured: "Not Configured",
    discordWebhookInputLabel: "Discord Webhook URL",
    discordEnableToggleTitle: "Enable Automatic Push Alerts",
    discordEnableToggleDesc: "Dispatches high-signal cards for Watchlist Right-Side Buy-In, Holdings Exit & Profit Guard, 15:50 EST EOD Kanban, and 09:20 EST Pre-Market Kanban.",
    discordTestChannelsTitle: "Action Channels & Preview Dispatch",
    discordTestChannelsSub: "Toggle channels individually or send a labeled [TEST PREVIEW] card",
    discordTestBuyBtn: "1. Watchlist Right-Side Buy",
    discordTestSellBtn: "2. Holdings Exit & Profit Guard",
    discordTestEodBtn: "3. EOD Kanban 15:50 EST",
    discordTestPreMarketBtn: "4. Pre-Market Kanban 09:20 EST",
    discordConnTestBtn: "Connection Test",
    discordSaveConfigBtn: "Save Configuration",
    discordSavingBtn: "Saving...",
    discordSavedSuccess: "Discord Webhook configuration saved successfully!",
    discordSaveFailed: "Save failed:",
    discordEnterUrlFirst: "Please enter a valid Discord Webhook URL first.",
    discordConnTestSuccess: "Connection test alert sent! Check your Discord channel.",
    discordBuySuccess: "[TEST PREVIEW] Watchlist Right-Side Buy-In preview sent to Discord!",
    discordSellSuccess: "[TEST PREVIEW] Holdings Exit & Profit Guard preview sent to Discord!",
    discordEodSuccess: "[TEST PREVIEW] EOD Kanban 15:50 EST signal preview sent to Discord!",
    discordPreMarketSuccess: "[TEST PREVIEW] Pre-Market Kanban 09:20 EST briefing preview sent to Discord!",
    discordDispatchFailed: "Alert dispatch failed:",

    // In-App Notification Center & Alerts
    notificationCenterTitle: "Notification Centre",
    notificationInbox: "Alert Inbox",
    notificationCenterAria: "Toggle notification center",
    clearAllNotifications: "Clear All",
    noNotificationsTitle: "All Caught Up",
    noNotificationsDesc: "No active price triggers or valuation alerts. Stocks entering your Ideal Buy Zone will appear here.",
    checkAlertsNow: "Check Live Alerts",
    checkingAlerts: "Scanning...",
    dismissNotification: "Dismiss",

    // Responsive Left-Side Navigation Drawer (Workstation Hub)
    navDrawerTitle: "Workstation Hub",
    navDrawerSubtitle: "Multi-Spectrum Equity Intelligence",
    navGuestAnalyst: "Guest Analyst",
    navFreeTier: "Local Session • Free Tier",
    navSignInPlaceholder: "Sign In / Multi-Tenant (Coming Soon)",
    navWatchlistDesc: "Full-page 3-bucket ledger & inline price alerts",
    navDiscordDesc: "Right-Side Buy, Holdings Exit & 15:50 EST EOD Kanban",
    navValuationDesc: "Global Margin of Safety (MoS) & anchor mode",
    navCalcDesc: "Beginner 3-step share sizer & risk guardrails",
    navCloseDrawer: "Close navigation drawer",

    // Watchlist Sync
    syncTargetsSuccess: "Watchlist target buy prices synced to live Buy Zones!",

    // Alert Sensitivity & Valuation Range Settings
    settingsButtonTitle: "Alert & Valuation Settings",
    settingsModalTitle: "Alert Sensitivity & Valuation Settings",
    settingsTabGlobal: "Global Valuation & Anchors",
    settingsGlobalMosTitle: "Global Margin of Safety (MoS) Discount",
    settingsGlobalMosSubtitle: "Adjust the intrinsic discount applied to DCF fair value before calculating Ideal Buy Zone ceilings.",
    settingsMosAggressive: "Aggressive Compounder (10%)",
    settingsMosBalanced: "Balanced Standard (15%)",
    settingsMosConservative: "Conservative Moat (20%)",
    settingsMosDeepValue: "Deep Value Graham (30%)",
    settingsAnchorModeTitle: "Technical Pullback Anchor Mode",
    settingsAnchorModeSubtitle: "Defines the moving average synthesis used to anchor entry ceilings and prevent chasing rallies.",
    settingsAnchorAdaptive: "Adaptive Balanced (50D & 200D)",
    settingsAnchorAdaptiveDesc: "Synthesizes 50D & 200D SMA support to eliminate cash drag while guarding against overvaluation.",
    settingsAnchorStrict: "Strict 200D SMA Support",
    settingsAnchorStrictDesc: "Restricts buy zone ceilings strictly at or below the 200-day moving average for maximum cycle protection.",
    settingsAnchorTactical: "Tactical 5% Pullback",
    settingsAnchorTacticalDesc: "Optimized for high-momentum compounders, setting triggers near the 50D SMA or 5% pullbacks off peaks.",
    settingsResetBtn: "Reset to Institutional Defaults",
    settingsResetConfirm: "Are you sure you want to reset all valuation settings and overrides to institutional defaults?",
    settingsSaveBtn: "Save Settings & Overrides",
    settingsSavingBtn: "Saving Changes...",
    settingsSavedSuccess: "Valuation and alert sensitivity settings saved successfully!",
    settingsResetSuccess: "Settings restored to institutional defaults (15% MoS, Adaptive Balanced)!",
    settingsSaveFailed: "Failed to save settings:",
    settingsTradeoffNoticeTitle: "Institutional Sensitivity Trade-Offs",
    settingsTradeoffNoticeDesc: "Higher Margin of Safety (20%-30%) provides superior downside protection but can induce cash drag in bull markets. Lower MoS (10%) maximizes capital deployment into premium growth stocks at the cost of higher volatility.",

    // Advanced Methodology & Taxonomy Fields
    impliedCeilingTitle: "Reverse-DCF Implied 10Y Earnings Ceiling",
    reverseDcfHelpText: "Reverse-DCF inverts traditional valuation by taking today's market price to deduce what earnings growth the market is pricing in over 10 years at a 10% discount rate. If the implied profit ceiling exceeds market reality, a Prosperity Trap risk is present.",
    volumeLabel: "Trading Volume",
    avgVolumeLabel: "3M Avg Volume",
    volumePaceRatioLabel: "Volume Pace",
    volumePaceElevated: "Elevated Liquidity",
    volumePaceNormal: "Normal Liquidity",
    volumePaceLight: "Light Liquidity",
    chartSubtitleHelp: "Authentic market daily closes with technical moving averages and intrinsic valuation overlays. X-axis shows calendar trading dates.",
    prosperityTrapAlert: "Prosperity Trap Warning: High short-term growth at low PE percentile — check if terminal ceiling is saturated.",
    soulCheckTitle: "Pre-Trade Four Soul Questions & Bayesian Prior",
    logScaleLabel: "Log Scale",
    linearScaleLabel: "Linear Scale",
    shareholderYieldLabel: "Total Shareholder Yield (Div + Net Buyback)",
    underwaterDrawdownTitle: "Underwater Drawdown Curve",
    rebalanceBonusLabel: "Rebalancing Bonus",
    // PL-721
    bucketHolding: "Holdings",
    bucketWatchlist: "Watchlist",
    bucketRegular: "Regular",
    buyInPrice: "Buy-In Price",
    buyInDate: "Buy-In Date",
    sellOffPrice: "Sell-Off Price",
    sellOffDate: "Sell-Off Date",
    realizedPnl: "Realized P&L",
    holdingDuration: "Holding Duration",
    logHoldingTitle: "Log Position as Holding",
    logHoldingSubtitle: "Enables Thesis Falsification Kill-Switch & Stop-Loss Monitoring",
    sellHoldingTitle: "Disciplined Sell-Off",
    postSellDestination: "Post-Sell Destination",
    exitToRegular: "Exit to Regular (Un-track)",
    keepOnWatchlist: "Keep on Watchlist (95% Buy Ceiling)",
    sellOffBtn: "Sell Off",
    buyInBtn: "Buy In",
    daysUnit: "days",
    tabPreMarket: "Pre-Market",
    tabTooBusy: "EOD Kanban",
    tabPortfolioLedger: "Portfolio & Ledger",
    tabEquityLab: "Equity Lab",
    tabMacroRegime: "Macro Regime",
  },

  zh: {
    appSubtitle: "多维光谱智能投研工作站",
    searchPlaceholder: "搜索美股与加拿大股票 ($NVDA, $AAPL, $SHOP.TO, $TD.TO)...",
    searchButton: "深度剖析标的",
    tabPreMarket: "盘前汇总",
    tabTooBusy: "尾盘看板",
    tabPortfolioLedger: "实盘与持仓",
    tabEquityLab: "个股研究",
    tabMacroRegime: "宏观水温",
    plainTalkOn: "通俗白话模式: 开",
    starred: "已关注",
    addStar: "+ 关注",
    source: "数据源",
    currentMarketPrice: "当前市场价格",
    calcButtonTitle: "仓位管理计算器",
    discordButtonTitle: "Discord 警报推送",
    themeLight: "明亮模式",
    themeDark: "暗黑模式",
    exportMemoBtn: "导出投研备忘录",
    backToMacro: "← 返回宏观周期看板",
    exportMemoModalTitle: "机构级投研备忘录导出",
    exportMemoModalSubtitle: "一键导出排版规范的 PDF 报告或 Markdown 文档",
    exportMemoStyledPreview: "精美排版预览",
    exportMemoRawMarkdown: "Markdown 源码",
    exportMemoDownloadMd: "下载 .md",
    exportMemoPrintPdf: "打印 / 保存为 PDF",
    exportMemoCopied: "已复制！",
    exportMemoCopy: "复制源码",

    // PL-722: News & Portfolio Intelligence


    cycleStage: "宏观经济周期阶段",
    indicator: "经济指标",
    value: "最新数据",
    impact: "组合影响",

    recsTitle: "宏观驱动多维度股票推荐阵列",
    recsSubtitle: "按宏观超配板块、蓝筹核心龙头与隐形金矿股精准分类",
    refreshRecommendations: "刷新推荐组合",
    refreshingPicks: "正在更换新一批推荐标的...",
    catSectorChampions: "超配板块精选",
    catMarketLeaders: "核心龙头",
    catGoldNuggets: "隐形金矿股",
    catSectorDesc: "与当前超配板块完全契合的强现金流行业领头羊。",
    catLeaderDesc: "大盘核心蓝筹标的，兼具宽护城河与充沛现金流。",
    catGoldDesc: "中小盘利基龙头，估值合理且具备高上涨潜力。",
    drillDownAnalysis: "剖析完整报告",
    score: "评分",

    freeCashFlow: "自由现金流 (FCF)",
    peRatio: "市盈率 (P/E)",
    moatRating: "护城河评级",
    buyZone: "理想买入区间",
    fairValue: "DCF 固有价值",
    fcfQualityAssessment: "现金流质量评估",
    guidanceShiftDeltas: "5年业绩指引变动",

    debateTitle: "多智能体投资辩论竞技场",
    debateSubtitle: "多头辩护人 vs 空头公诉人 数据辩论 → CIO 裁决与实证核验",
    bullCase: "多头辩护人",
    bearCase: "空头公诉人",
    retrieveGroundTruthBtn: "拉取财报真实数据",
    retrievingGroundTruth: "正在拉取实时财报...",
    groundTruthVerifiedSuccess: "已拉取并验证最新审计财报真实数据！",
    cioVerdict: "首席投资官 (CIO) 最终裁决",
    riskReward: "风险/收益比",
    recommendedBuyBracket: "建议买入区间",
    positionSizing: "仓位管理建议",
    judgeSummary: "CIO 决策逻辑",
    keyUpsideCatalyst: "核心看涨催化剂",
    keyDownsideRisk: "主要下行风险",
    shareVerdictBtn: "分享辩论裁决",
    shareVerdictModalTitle: "辩论裁决与首席投资官分析",
    shareVerdictModalSubtitle: "多智能体机构级多空辩论论据与资产配置裁决",
    shareVerdictPreviewTab: "排版预览",
    shareVerdictMarkdownTab: "Markdown 源码",
    shareVerdictCopyBtn: "复制到社区 (Reddit / X)",
    shareVerdictCopied: "已复制到剪贴板！",
    shareVerdictDownloadMd: "下载 Markdown",
    shareVerdictClose: "关闭",
    shareVerdictTooltip: "预览并复制格式化多空辩论裁决，用于分享至 Reddit、X 或 Discord",
    shareVerdictAttribution: "投研分析由 Prism Loop 多维光谱智能投研工作站生成 • 开源投研平台",
    shareVerdictHeaderBull: "多头辩护人论据",
    shareVerdictHeaderBear: "空头公诉人论据",
    shareVerdictHeaderCIO: "首席投资官 (CIO) 最终裁决",

    // Soul Check, Regime & Falsification
    trendTemperatureTitle: "量价温度 / 击球区",
    rightSideBattingZone: "右侧击球区",
    leftSideObservation: "左侧观察",
    bayesianPriorTitle: "贝叶斯先验置信度",
    narrativePenetrationTitle: "穿透叙事 (10年天花板)",
    falsificationBreachedWarning: "证伪底线已击穿",
    falsificationBreachedDesc: "当前股价已跌破量化止损底线。恪守反破产投资宪法：破位机械离场，严禁左侧逆势加仓补仓！",
    notifyFalsificationBtn: "推送告警通知 (Discord/应用内)",
    falsificationNotified: "证伪告警已推送！",
    assetDiagnosisTitle: "标的定性归因",
    implied10YCeilingLabel: "逆向10年利润天花板",
    prosperityTrapLabel: "景气度陷阱",
    trapTriggered: "已触发",
    trapSafe: "安全",

    pricingOverlay: "估值与技术面走势",
    valuationStatus: "估值状态",
    idealBuyRange: "理想买入区间",

    secTitle: "5年期 SEC 10-K 与 SEDAR+ 财报文本挖掘",
    secSubtitle: "基于算法对比 5 年年度财报中高管风险免责声明变动",
    insertedDisclaimer: "新增风险披露条款",
    removedDisclaimer: "移除与重分类声明",
    extractedKeywordTrends: "提取风险关键词趋势",
    comparisonPeriod: "对比年份",

    backtestTitle: "5年期历史量化策略回测",
    backtestSubtitle: "5 年滚动年化收益率、Sharpe Ratio、Max Drawdown 与 CAGR 对比",
    filingYear: "年份",
    returnHeader: "收益率",
    cagr: "年化复合收益率 (CAGR)",
    sharpeRatio: "夏普比率 (Sharpe Ratio)",
    maxDrawdown: "最大回撤 (Max Drawdown)",
    winRate: "胜率 (Win Rate)",
    alpha: "超额收益 (Alpha)",
    riskFreeRate: "无风险利率: 3.5%",
    peakToTroughRisk: "峰谷回撤风险",
    outperformedBenchmark: "跑赢基准大盘",


    everydayAnalogyHeader: "通俗比喻：",

    watchlistTitle: "自选股与价格提醒",
    tickerPlaceholder: "代码 ($AAPL, $TD.TO)",
    companyPlaceholder: "公司名称 (可选)",
    addWatchlistBtn: "添加关注与价格提醒",
    targetPrice: "目标买入价",


    discordModalTitle: "Discord 推送警报",
    discordModalSubtitle: "在 Discord 服务器中实时接收 4 种多类型投资警报。",
    discordDirectWebhookBadge: "直接推送 (Direct Webhook)",
    discordGuideStep1: "打开 Discord → 频道设置 → 整合 (Integrations)。",
    discordGuideStep2: "点击 Webhooks → 新建 Webhook (New Webhook)。",
    discordGuideStep3: "点击 Copy Webhook URL 并粘贴在下方。",
    discordChannelStatus: "通道连接状态:",
    discordConnected: "已连接",
    discordNotConfigured: "未配置",
    discordWebhookInputLabel: "Discord Webhook URL",
    discordEnableToggleTitle: "开启 Discord Webhook 自动推送",
    discordEnableToggleDesc: "精准推送 4 类高价值行动通知：自选股右侧买点、持仓止损/止盈守护、15:50 尾盘看板及 09:20 盘前汇总简报。",
    discordTestChannelsTitle: "4 大高信噪比通道配置与预览",
    discordTestChannelsSub: "支持分通道开关与发送带 [测试预览] 标记的试发卡片",
    discordTestBuyBtn: "1. 自选右侧买点",
    discordTestSellBtn: "2. 持仓离场与止盈",
    discordTestEodBtn: "3. 尾盘看板 15:50",
    discordTestPreMarketBtn: "4. 盘前汇总 09:20",
    discordConnTestBtn: "连通性测试",
    discordSaveConfigBtn: "保存配置",
    discordSavingBtn: "保存中...",
    discordSavedSuccess: "Discord Webhook 配置保存成功！",
    discordSaveFailed: "保存失败:",
    discordEnterUrlFirst: "请先输入有效的 Discord Webhook URL。",
    discordConnTestSuccess: "连通性测试警报已发送！请检查您的 Discord 频道。",
    discordBuySuccess: "[测试预览] 自选股右侧买点通知已发送至 Discord！",
    discordSellSuccess: "[测试预览] 持仓离场与止盈守护通知已发送至 Discord！",
    discordEodSuccess: "[测试预览] 尾盘看板 15:50 EST 信号预览已发送至 Discord！",
    discordPreMarketSuccess: "[测试预览] 盘前汇总 09:20 EST 简报预览已发送至 Discord！",
    discordDispatchFailed: "警报发送失败:",

    // In-App Notification Center & Alerts
    notificationCenterTitle: "消息通知中心",
    notificationInbox: "预警收件箱",
    notificationCenterAria: "打开或关闭通知中心",
    clearAllNotifications: "清空全部",
    noNotificationsTitle: "暂无新通知",
    noNotificationsDesc: "当前没有触发的买入或估值预警。当自选股或精选股票进入理想买入区间时将在此通知。",
    checkAlertsNow: "立即扫描预警",
    checkingAlerts: "扫描中...",
    dismissNotification: "清除此条",

    // Responsive Left-Side Navigation Drawer (Workstation Hub)
    navDrawerTitle: "投研工作站导航",
    navDrawerSubtitle: "多维光谱智能投研工作站",
    navGuestAnalyst: "访客分析师",
    navFreeTier: "本地会话 • 免费版",
    navSignInPlaceholder: "登录 / 多租户身份认证 (即将推出)",
    navWatchlistDesc: "全屏 3 桶账本与行内买卖提醒价编辑",
    navDiscordDesc: "右侧买点、持仓离场守护与 15:50 尾盘看板",
    navValuationDesc: "全局安全边际折扣 (MoS) 与均线锚点",
    navCalcDesc: "新手 3 步股数计算与最大亏损防线",
    navCloseDrawer: "关闭工作站导航",

    // Watchlist Sync
    syncTargetsSuccess: "已成功将所有观察标的同步至最新买入区间！",

    // Alert Sensitivity & Valuation Range Settings
    settingsButtonTitle: "估值与预警设置",
    settingsModalTitle: "预警灵敏度与估值设置",
    settingsTabGlobal: "全局估值与技术锚点",
    settingsGlobalMosTitle: "全局安全边际 (Margin of Safety) 折扣",
    settingsGlobalMosSubtitle: "调整基于 DCF 固有价值计算理想买入区间上限时的安全边际折扣率。",
    settingsMosAggressive: "进攻型高成长股 (10%)",
    settingsMosBalanced: "平衡基准标准 (15%)",
    settingsMosConservative: "护城河稳健型 (20%)",
    settingsMosDeepValue: "格雷厄姆深度价值 (30%)",
    settingsAnchorModeTitle: "技术均线回调锚定模式",
    settingsAnchorModeSubtitle: "定义用于锚定买入上限的技术均线综合逻辑，杜绝追高与假突破。",
    settingsAnchorAdaptive: "自适应平衡模式 (50D & 200D)",
    settingsAnchorAdaptiveDesc: "综合 50 日与 200 日均线支撑，杜绝永久现金踏空的同时提供严密估值保护。",
    settingsAnchorStrict: "严格 200 日均线支撑 (Strict 200D)",
    settingsAnchorStrictDesc: "严格将买入上限限制在 200 日均线支撑或以下，获取极致的周期回撤保护。",
    settingsAnchorTactical: "战术性 5% 回调突破 (Tactical Pullback)",
    settingsAnchorTacticalDesc: "专为强势成长复利股设计，将买入触发点设定在 50 日均线或自高点回调 5% 位置。",
    settingsResetBtn: "恢复机构默认参数",
    settingsResetConfirm: "确定要将所有估值灵敏度与自选股覆盖重置为机构默认值（15% 安全边际，自适应平衡）吗？",
    settingsSaveBtn: "保存设置与覆盖",
    settingsSavingBtn: "正在保存...",
    settingsSavedSuccess: "估值灵敏度与预警设置保存成功！",
    settingsResetSuccess: "已成功恢复至机构默认参数（15% 安全边际，自适应平衡）！",
    settingsSaveFailed: "保存设置失败:",
    settingsTradeoffNoticeTitle: "机构级灵敏度权衡说明",
    settingsTradeoffNoticeDesc: "较高的安全边际（20%-30%）可提供卓越的下行保护，但在强劲牛市中可能带来现金踏空（Cash Drag）；较低的安全边际（10%）能提高资本周转率与成长股参与度，但波动回撤承受度要求更高。",

    // Advanced Methodology & Taxonomy Fields
    impliedCeilingTitle: "穿透叙事：当前股价隐含 10 年利润天花板倍数",
    reverseDcfHelpText: "反向 DCF 逆向推演当前市场股价中所隐含的未来10年利润增长要求（以10%要求回报率折现）。若隐含的10年后利润天花板超越商业物理极限，即触发‘景气度陷阱’预警。",
    volumeLabel: "今日成交量",
    avgVolumeLabel: "3个月日均量",
    volumePaceRatioLabel: "量比",
    volumePaceElevated: "量能充沛",
    volumePaceNormal: "成交平稳",
    volumePaceLight: "地量缩量",
    chartSubtitleHelp: "真实交易所每日收盘价与技术均线、固有估值覆盖。横轴标明自然交易日历日期。",
    prosperityTrapAlert: "景气度陷阱预警：高增速+低PE分位，警惕行业终局天花板见顶导致估值压缩。",
    soulCheckTitle: "投资灵魂四问与贝叶斯先验记录",
    logScaleLabel: "对数坐标",
    linearScaleLabel: "普通坐标",
    shareholderYieldLabel: "总股东回报率（股息 + 净回购）",
    underwaterDrawdownTitle: "自高点回撤面积图 (Underwater)",
    rebalanceBonusLabel: "再平衡波动率收割收益",
    // PL-721
    bucketHolding: "持仓标的",
    bucketWatchlist: "关注列表",
    bucketRegular: "常规标的",
    buyInPrice: "买入成本价",
    buyInDate: "买入建仓日期",
    sellOffPrice: "卖出平仓价",
    sellOffDate: "卖出平仓日期",
    realizedPnl: "平仓实现收益",
    holdingDuration: "持仓周期",
    logHoldingTitle: "记入实盘持仓",
    logHoldingSubtitle: "启用 200日均线证伪底线熔断与反破产纪律监控",
    sellHoldingTitle: "纪律平仓卖出",
    postSellDestination: "平仓后状态流转",
    exitToRegular: "彻底平仓离场（转为常规标的）",
    keepOnWatchlist: "保留在关注列表（按 95% 买入上限继续跟踪）",
    sellOffBtn: "平仓卖出",
    buyInBtn: "买入建仓",
    daysUnit: "天",
  },

  hybrid: {
    appSubtitle: "多维光谱投研工作站 (Multi-Spectrum Equity Intelligence)",
    searchPlaceholder: "搜索美股与加拿大股票 ($NVDA, $AAPL, $SHOP.TO, $TD.TO)...",
    searchButton: "深度剖析标的",
    tabPreMarket: "盘前汇总 (Pre-Market)",
    tabTooBusy: "尾盘看板 (EOD Kanban)",
    tabPortfolioLedger: "实盘与持仓 (Portfolio)",
    tabEquityLab: "个股研究 (Equity Lab)",
    tabMacroRegime: "宏观水温 (Macro Regime)",
    plainTalkOn: "通俗白话模式: 开",
    starred: "已关注 (Starred)",
    addStar: "+ 关注 (Star)",
    source: "Source (数据源)",
    currentMarketPrice: "当前价格 (Current Market Price)",
    calcButtonTitle: "仓位计算器 (Position Sizing)",
    discordButtonTitle: "Discord 警报 (Push Alerts)",
    themeLight: "明亮模式 (Light)",
    themeDark: "暗黑模式 (Dark)",
    exportMemoBtn: "导出备忘录 (Export Memo)",
    backToMacro: "← 返回宏观周期看板 (Back to Macro Dashboard)",
    exportMemoModalTitle: "机构级投研备忘录导出 (Memo Export)",
    exportMemoModalSubtitle: "一键导出 PDF 或 Markdown (Printable PDF / Markdown)",
    exportMemoStyledPreview: "精美排版预览 (Styled Preview)",
    exportMemoRawMarkdown: "Markdown 源码 (Raw Markdown)",
    exportMemoDownloadMd: "下载 .md (Download)",
    exportMemoPrintPdf: "打印 / 保存 PDF (Print / PDF)",
    exportMemoCopied: "已复制 (Copied!)",
    exportMemoCopy: "复制 (Copy)",

    // PL-722: News & Portfolio Intelligence


    cycleStage: "宏观周期阶段 (Macro Cycle Stage)",
    indicator: "经济指标 (Indicator)",
    value: "最新数据 (Value)",
    impact: "组合影响 (Impact)",

    recsTitle: "宏观驱动股票推荐阵列 (Top Macro Recommendations)",
    recsSubtitle: "按 Overweight 板块、Blue-Chip 核心龙头与 Hidden Gold Nuggets 精准分类",
    refreshRecommendations: "刷新推荐 (Refresh Picks)",
    refreshingPicks: "正在刷新标的 (Rotating Picks)...",
    catSectorChampions: "超配板块精选 (Sector Champions)",
    catMarketLeaders: "核心龙头 (Market Leaders)",
    catGoldNuggets: "隐形金矿股 (Hidden Gold Nuggets)",
    catSectorDesc: "与当前 Overweight 板块 100% 契合的强现金流领头羊。",
    catLeaderDesc: "美股与加股大盘蓝筹核心标的，兼具 Wide Moat 与强劲 FCF。",
    catGoldDesc: "非散户热搜的中小盘利基龙头，具高 FCF 转换率与强 upside 潜力。",
    drillDownAnalysis: "剖析完整报告 (Drill Down Analysis)",
    score: "Score",

    freeCashFlow: "自由现金流 (Free Cash Flow)",
    peRatio: "市盈率 (P/E Ratio)",
    moatRating: "护城河评级 (Morningstar Moat Rating)",
    buyZone: "理想买入区间 (Buy Zone)",
    fairValue: "DCF 固有价值 (Fair Value)",
    fcfQualityAssessment: "自由现金流质量 (FCF Quality Assessment)",
    guidanceShiftDeltas: "5年指引变动 (5-Yr Guidance Shift Deltas)",

    debateTitle: "多智能体投资辩论竞技场 (Multi-Agent Investment Arena)",
    debateSubtitle: "多头 (Bull) vs 空头 (Bear) 数据辩论 → CIO 裁决与 Evidence 核验",
    bullCase: "多头辩护人 (Bull Case Advocate)",
    bearCase: "空头公诉人 (Bear Case Prosecutor)",
    retrieveGroundTruthBtn: "拉取财报真实数据 (Retrieve Ground Truth)",
    retrievingGroundTruth: "正在拉取实时财报 (Retrieving Filings...)",
    groundTruthVerifiedSuccess: "已拉取并验证最新审计财报真实数据 (Ground Truth Verified!)",
    cioVerdict: "CIO 最终裁决 (Chief Investment Officer Verdict)",
    riskReward: "风险/收益比 (Risk / Reward)",
    recommendedBuyBracket: "建议买入区间 (Entry Bracket)",
    positionSizing: "仓位管理建议 (Position Sizing)",
    judgeSummary: "CIO 决策逻辑 (Judge Summary)",
    keyUpsideCatalyst: "核心看涨催化剂 (Key Upside Catalyst)",
    keyDownsideRisk: "主要下行风险 (Key Downside Risk)",
    shareVerdictBtn: "分享辩论裁决 (Share Verdict)",
    shareVerdictModalTitle: "辩论裁决与 CIO 分析 (Debate Verdict & CIO Analysis)",
    shareVerdictModalSubtitle: "多智能体多空辩论与配置裁决 (Multi-Agent Debate & Allocation)",
    shareVerdictPreviewTab: "排版预览 (Formatted Preview)",
    shareVerdictMarkdownTab: "Markdown 源码 (Raw Markdown)",
    shareVerdictCopyBtn: "复制到社区 (Copy for Reddit / X)",
    shareVerdictCopied: "已复制到剪贴板！ (Copied!)",
    shareVerdictDownloadMd: "下载 Markdown (Download .md)",
    shareVerdictClose: "关闭 (Close)",
    shareVerdictTooltip: "预览并复制辩论裁决 (Preview & Copy for Reddit/X/Discord)",
    shareVerdictAttribution: "投研分析由 Prism Loop 生成 • Multi-Spectrum Equity Intelligence",
    shareVerdictHeaderBull: "多头论据 (Bull Case Advocate)",
    shareVerdictHeaderBear: "空头论据 (Bear Case Prosecutor)",
    shareVerdictHeaderCIO: "CIO 最终裁决 (CIO Final Verdict)",

    // Soul Check, Regime & Falsification
    trendTemperatureTitle: "量价温度 / 击球区 (Trend Temp & Batting Zone)",
    rightSideBattingZone: "右侧击球区 (Right Side)",
    leftSideObservation: "左侧观察 (Left Side)",
    bayesianPriorTitle: "贝叶斯先验置信度 (Prior Confidence)",
    narrativePenetrationTitle: "穿透叙事 (10年天花板) (Narrative Penetration)",
    falsificationBreachedWarning: "证伪底线已击穿 (FALSIFICATION BREACHED)",
    falsificationBreachedDesc: "当前股价已跌破量化止损底线。恪守反破产投资宪法：破位机械离场，严禁逆势加仓！",
    notifyFalsificationBtn: "推送告警通知 (Notify Alert)",
    falsificationNotified: "证伪告警已推送！ (Alert Dispatched)",
    assetDiagnosisTitle: "标的定性归因 (Asset Diagnosis)",
    implied10YCeilingLabel: "逆向10年利润天花板 (Implied 10Y Ceiling)",
    prosperityTrapLabel: "景气度陷阱 (Prosperity Trap)",
    trapTriggered: "已触发 (TRIGGERED)",
    trapSafe: "安全 (SAFE)",

    pricingOverlay: "估值与技术面走势 (Pricing & Technical Overlay)",
    valuationStatus: "估值状态 (Valuation Status)",
    idealBuyRange: "理想买入区间 (Ideal Buy Range)",

    secTitle: "5年期 SEC 10-K 与 SEDAR+ 财报文本挖掘 (Text Mining Pipeline)",
    secSubtitle: "基于算法对比 5 年年度财报中高管 Risk Disclaimer 变动",
    insertedDisclaimer: "新增风险披露条款 (Inserted Risk Disclaimer)",
    removedDisclaimer: "移除与重分类声明 (Removed Disclaimers)",
    extractedKeywordTrends: "提取风险关键词趋势 (Extracted Keyword Trends)",
    comparisonPeriod: "对比年份 (Comparison Period)",

    backtestTitle: "5年期历史量化策略回测 (5-Year Quantitative Backtest)",
    backtestSubtitle: "5 年滚动年化收益率、Sharpe Ratio、Max Drawdown 与 CAGR 对比",
    filingYear: "财报年份 (Filing Year)",
    returnHeader: "收益率 (Return)",
    cagr: "年化复利 (CAGR)",
    sharpeRatio: "夏普比率 (Sharpe Ratio)",
    maxDrawdown: "最大回撤 (Max Drawdown)",
    winRate: "胜率 (Win Rate vs Benchmark)",
    alpha: "超额收益 (Alpha)",
    riskFreeRate: "无风险利率 (Risk-free rate): 3.5%",
    peakToTroughRisk: "最大回撤风险 (Peak-to-trough risk)",
    outperformedBenchmark: "跑赢基准大盘 (Outperformed benchmark)",


    everydayAnalogyHeader: "通俗比喻 (Everyday Analogy)：",

    watchlistTitle: "自选股与价格提醒 (Watchlist & Price Alerts)",
    tickerPlaceholder: "代码 ($AAPL, $TD.TO)",
    companyPlaceholder: "公司名称 (可选)",
    addWatchlistBtn: "添加关注与价格提醒",
    targetPrice: "目标价 (Target Price)",


    discordModalTitle: "Discord 推送警报 (Push Alerts)",
    discordModalSubtitle: "在 Discord 服务器中实时接收 4 种多类型投资 alert。",
    discordDirectWebhookBadge: "直接推送 (Direct Webhook)",
    discordGuideStep1: "打开 Discord → 频道设置 → 整合 (Integrations)。",
    discordGuideStep2: "点击 Webhooks → 新建 Webhook (New Webhook)。",
    discordGuideStep3: "点击 Copy Webhook URL 并粘贴在下方。",
    discordChannelStatus: "通道连接状态 (Channel Status):",
    discordConnected: "已连接 (Connected)",
    discordNotConfigured: "未配置 (Not Configured)",
    discordWebhookInputLabel: "Discord Webhook URL",
    discordEnableToggleTitle: "开启 Discord Webhook 自动推送",
    discordEnableToggleDesc: "精准推送 4 类行动信号 (Right-Side Buy, Exit Guard, 15:50 EOD & 09:20 Pre-Market).",
    discordTestChannelsTitle: "4 大行动推送通道 (Action Channels)",
    discordTestChannelsSub: "支持独立开关与发送 [测试预览 / TEST PREVIEW] 卡片",
    discordTestBuyBtn: "1. 右侧买入 (Buy-In)",
    discordTestSellBtn: "2. 持仓离场与止盈 (Exit Guard)",
    discordTestEodBtn: "3. 尾盘看板 (15:50 EOD)",
    discordTestPreMarketBtn: "4. 盘前汇总 (09:20 Pre-Market)",
    discordConnTestBtn: "连通性测试 (Conn Test)",
    discordSaveConfigBtn: "保存配置 (Save)",
    discordSavingBtn: "保存中...",
    discordSavedSuccess: "Discord Webhook 配置保存成功！",
    discordSaveFailed: "保存失败:",
    discordEnterUrlFirst: "请先输入有效的 Discord Webhook URL。",
    discordConnTestSuccess: "连通性测试警报已发送！请检查 Discord 频道。",
    discordBuySuccess: "[TEST PREVIEW] 自选股右侧买点通知已发送至 Discord！",
    discordSellSuccess: "[TEST PREVIEW] 持仓离场与止盈守护通知已发送至 Discord！",
    discordEodSuccess: "[TEST PREVIEW] 尾盘看板 15:50 EST 信号预览已发送至 Discord！",
    discordPreMarketSuccess: "[TEST PREVIEW] 盘前汇总 09:20 EST 简报预览已发送至 Discord！",
    discordDispatchFailed: "警报发送失败:",

    // In-App Notification Center & Alerts
    notificationCenterTitle: "消息通知中心 (Notification Centre)",
    notificationInbox: "预警收件箱 (Alert Inbox)",
    notificationCenterAria: "打开或关闭通知中心 (Toggle Notifications)",
    clearAllNotifications: "清空全部 (Clear All)",
    noNotificationsTitle: "暂无新通知 (All Caught Up)",
    noNotificationsDesc: "当前没有触发的买入或估值预警。当自选股或精选股票进入理想买入区间时将在此通知。",
    checkAlertsNow: "立即扫描预警 (Check Live Alerts)",
    checkingAlerts: "扫描中 (Scanning...)",
    dismissNotification: "清除此条 (Dismiss)",

    // Responsive Left-Side Navigation Drawer (Workstation Hub)
    navDrawerTitle: "投研工作站导航 (Workstation Hub)",
    navDrawerSubtitle: "多维光谱投研工作站 (Prism Loop)",
    navGuestAnalyst: "访客分析师 (Guest Analyst)",
    navFreeTier: "本地会话 • 免费版 (Free Tier)",
    navSignInPlaceholder: "登录 / 多租户身份认证 (Coming Soon)",
    navWatchlistDesc: "全屏 3 桶台账与行内目标价 (Full-Page Ledger)",
    navDiscordDesc: "右侧买点、持仓守护与 15:50 EOD 信号",
    navValuationDesc: "全局安全边际与均线锚点 (Global MoS & Anchors)",
    navCalcDesc: "新手 3 步股数计算与风控 (3-Step Share Sizer)",
    navCloseDrawer: "关闭工作站导航 (Close Drawer)",

    // Watchlist Sync
    syncTargetsSuccess: "观察列表目标价已同步 (Synced to Buy Zones)！",

    // Alert Sensitivity & Valuation Range Settings
    settingsButtonTitle: "估值与预警设置 (Settings)",
    settingsModalTitle: "预警灵敏度与估值设置 (Alert Sensitivity & Valuation Settings)",
    settingsTabGlobal: "全局估值与技术锚点 (Global & Anchors)",
    settingsGlobalMosTitle: "全局安全边际折扣 (Global Margin of Safety MoS)",
    settingsGlobalMosSubtitle: "调整基于 DCF 固有价值计算理想买入区间上限时的安全边际折扣率 (10% - 30%)。",
    settingsMosAggressive: "进攻型高成长股 (10% MoS)",
    settingsMosBalanced: "平衡基准标准 (15% MoS)",
    settingsMosConservative: "护城河稳健型 (20% MoS)",
    settingsMosDeepValue: "格雷厄姆深度价值 (30% MoS)",
    settingsAnchorModeTitle: "技术均线回调锚定模式 (Technical Anchor Mode)",
    settingsAnchorModeSubtitle: "定义用于锚定买入上限的技术均线综合逻辑，杜绝追高 (Overextension Prevention)。",
    settingsAnchorAdaptive: "自适应平衡模式 (Adaptive Balanced 50D & 200D)",
    settingsAnchorAdaptiveDesc: "综合 50 日与 200 日均线支撑，杜绝永久现金踏空的同时提供严密估值保护。",
    settingsAnchorStrict: "严格 200 日均线支撑 (Strict 200D SMA)",
    settingsAnchorStrictDesc: "严格将买入上限限制在 200 日均线支撑或以下，获取极致的周期回撤保护。",
    settingsAnchorTactical: "战术性 5% 回调突破 (Tactical 5% Pullback)",
    settingsAnchorTacticalDesc: "专为强势成长复利股设计，将买入触发点设定在 50 日均线或自高点回调 5% 位置。",
    settingsResetBtn: "恢复机构默认参数 (Reset)",
    settingsResetConfirm: "确定要将所有估值灵敏度与自选股覆盖重置为机构默认值（15% MoS，自适应平衡）吗？",
    settingsSaveBtn: "保存设置与覆盖 (Save Settings)",
    settingsSavingBtn: "正在保存 (Saving...)",
    settingsSavedSuccess: "估值灵敏度与预警设置保存成功 (Settings Saved)！",
    settingsResetSuccess: "已成功恢复至机构默认参数（15% MoS，自适应平衡）！",
    settingsSaveFailed: "保存设置失败 (Save Failed):",
    settingsTradeoffNoticeTitle: "机构级灵敏度权衡说明 (Sensitivity Trade-Offs)",
    settingsTradeoffNoticeDesc: "较高的安全边际（20%-30%）可提供卓越的下行保护，但在强劲牛市中可能带来现金踏空（Cash Drag）；较低的安全边际（10%）能提高资本周转率与成长股参与度，但波动回撤承受度要求更高。",

    // Advanced Methodology & Taxonomy Fields
    impliedCeilingTitle: "穿透叙事: 隐含 10Y 天花板倍数 (Reverse-DCF)",
    reverseDcfHelpText: "反向 DCF 逆向推演股价隐含的10年利润扩张要求 (Reverse-DCF inverts price to deduce market-implied 10Y profit growth). 若超越物理极限即触发景气度陷阱。",
    volumeLabel: "今日成交量 (Volume)",
    avgVolumeLabel: "3个月日均量 (3M Avg Volume)",
    volumePaceRatioLabel: "量比 (Volume Pace)",
    volumePaceElevated: "量能充沛 (Elevated)",
    volumePaceNormal: "成交平稳 (Normal)",
    volumePaceLight: "地量缩量 (Light)",
    chartSubtitleHelp: "真实交易所收盘价与技术均线覆盖。横轴为自然交易日历日期 (Authentic Market Closes & Calendar Dates).",
    prosperityTrapAlert: "景气度陷阱预警 (Prosperity Trap): 高增速+低PE分位，警惕行业终局见顶估值压缩。",
    soulCheckTitle: "投资灵魂四问与先验 (Soul Check & Prior)",
    logScaleLabel: "对数坐标 (Log)",
    linearScaleLabel: "线性坐标 (Linear)",
    shareholderYieldLabel: "总股东回报率 (Div + Buyback Yield)",
    underwaterDrawdownTitle: "高点回撤图 (Underwater Curve)",
    rebalanceBonusLabel: "再平衡收益 (Rebalancing Bonus)",
    // PL-721
    bucketHolding: "持仓标的 (Holdings)",
    bucketWatchlist: "关注列表 (Watchlist)",
    bucketRegular: "常规标的 (Regular)",
    buyInPrice: "买入成本价 (Buy Price)",
    buyInDate: "买入日期 (Buy Date)",
    sellOffPrice: "平仓卖出价 (Sell Price)",
    sellOffDate: "平仓日期 (Sell Date)",
    realizedPnl: "平仓盈亏 (Realized P&L)",
    holdingDuration: "持仓周期 (Holding Period)",
    logHoldingTitle: "记入持仓 (Log Holding)",
    logHoldingSubtitle: "启用证伪底线与止损监控 (Enable Falsification & Stop-Loss)",
    sellHoldingTitle: "纪律平仓 (Disciplined Sell-Off)",
    postSellDestination: "平仓流转 (Post-Sell Destination)",
    exitToRegular: "彻底离场 (Exit to Regular)",
    keepOnWatchlist: "转入关注继续跟踪 (Keep on Watchlist)",
    sellOffBtn: "平仓卖出 (Sell Off)",
    buyInBtn: "买入建仓 (Buy In)",
    daysUnit: "天 (days)",
  }
};
