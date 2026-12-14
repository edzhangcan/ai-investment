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
