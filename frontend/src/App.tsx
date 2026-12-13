import React, { useState, useEffect, useRef, Suspense, lazy } from 'react';
import {
  TrendingUp,
  LayoutDashboard,
  LineChart,
  Search,
  RefreshCw,
  HelpCircle,
  ShieldCheck,
  ShieldAlert,
  Layers,
  Sparkles,
  BarChart3,
  Star,
  Command,
  Calculator,
  Bell,
  Sliders,
  FileText,
  Info,
  ExternalLink,
  ArrowLeft,
  ChevronRight,
  Compass,
  Menu,
  Newspaper,
  Clock,
  Sunrise
} from 'lucide-react';
import { MacroDashboard } from './components/MacroDashboard';
import { BilingualHoverCard } from './components/BilingualHoverCard';
import { MacroScannerBar } from './components/MacroScannerBar';
import { NotificationCenter } from './components/NotificationCenter';
import { StartupLoadingOverlay } from './components/StartupLoadingOverlay';
import { LanguageSelector } from './components/LanguageSelector';
import { ThemeToggle } from './components/ThemeToggle';
import { PrismLoopLogo } from './components/PrismLoopLogo';
import { StockBucketBadge } from './components/StockBucketBadge';
import { useLanguage } from './context/LanguageContext';
import {
  fetchMacroDashboard,
  fetchStockAnalysis,
  refreshRecommendationsApi,
  fetchWatchlistApi,
  addWatchlistApi,
  deleteWatchlistApi,
  setStockBucketApi,
} from './api/client';
import { MacroDashboardResponse, QuantStrategyProfile, StockAnalysisResponse, StockBucket, StockTrackingItem } from './types';
import { QUANT_STRATEGY_STORAGE_KEY } from './components/QuantStrategySwitcher';

// Code Splitting & Lazy-Loaded Modals / Viewers
const NavigationDrawer = lazy(() => import('./components/NavigationDrawer').then(m => ({ default: m.NavigationDrawer })));
const WatchlistAlertsView = lazy(() => import('./components/WatchlistAlertsView').then(m => ({ default: m.WatchlistAlertsView })));
const PositionSizingView = lazy(() => import('./components/PositionSizingView').then(m => ({ default: m.PositionSizingView })));
const CommandPalette = lazy(() => import('./components/CommandPalette').then(m => ({ default: m.CommandPalette })));
const DiscordAlertSettingsModal = lazy(() => import('./components/DiscordAlertSettingsModal').then(m => ({ default: m.DiscordAlertSettingsModal })));
const ValuationSettingsModal = lazy(() => import('./components/ValuationSettingsModal').then(m => ({ default: m.ValuationSettingsModal })));
const ExportMemoModal = lazy(() => import('./components/ExportMemoModal').then(m => ({ default: m.ExportMemoModal })));
const SecTextMiningViewer = lazy(() => import('./components/SecTextMiningViewer').then(m => ({ default: m.SecTextMiningViewer })));
const BacktestViewer = lazy(() => import('./components/BacktestViewer').then(m => ({ default: m.BacktestViewer })));
const PreTradeSoulCheckModal = lazy(() => import('./components/PreTradeSoulCheckModal').then(m => ({ default: m.PreTradeSoulCheckModal })));
const NewsPortfolioAnalysis = lazy(() => import('./components/NewsPortfolioAnalysis').then(m => ({ default: m.NewsPortfolioAnalysis })));
const RecommendedStocksGrid = lazy(() => import('./components/RecommendedStocksGrid').then(m => ({ default: m.RecommendedStocksGrid })));
const PricingChart = lazy(() => import('./components/PricingChart').then(m => ({ default: m.PricingChart })));
const DebateArena = lazy(() => import('./components/DebateArena').then(m => ({ default: m.DebateArena })));
const PreMarketView = lazy(() => import('./components/PreMarketView').then(m => ({ default: m.PreMarketView })));
const TooBusyView = lazy(() => import('./components/TooBusyView').then(m => ({ default: m.TooBusyView })));

export type ResearchTab = 'macro' | 'news' | 'picks' | 'stock' | 'premarket' | 'toobusy';
export type WorkspaceTab = ResearchTab | 'watchlist' | 'sizing';

export const App: React.FC = () => {
  const { t, language } = useLanguage();

  const [activeTab, setActiveTab] = useState<WorkspaceTab>(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      const tab = params.get('tab');
      if (
        tab === 'news' ||
        tab === 'picks' ||
        tab === 'stock' ||
        tab === 'macro' ||
        tab === 'premarket' ||
        tab === 'toobusy' ||
        tab === 'watchlist' ||
        tab === 'sizing'
      ) {
        return tab;
      }
    }
    return 'macro';
  });
  const [activeQuantStrategy, setActiveQuantStrategy] = useState<QuantStrategyProfile>(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      const sParam = (params.get('strategy') || '').toUpperCase().trim();
      if (sParam === 'PRISM_SHIELD_2X' || sParam === 'TOO_BUSY_3X_GROWTH' || sParam === 'CORE_1X_DEFENSIVE') {
        return sParam;
      }
      try {
        const saved = (window.localStorage.getItem(QUANT_STRATEGY_STORAGE_KEY) || '').toUpperCase().trim();
        if (saved === 'PRISM_SHIELD_2X' || saved === 'TOO_BUSY_3X_GROWTH' || saved === 'CORE_1X_DEFENSIVE') {
          return saved;
        }
      } catch {
        // ignore storage restrictions
      }
    }
    return 'PRISM_SHIELD_2X';
  });
  const lastResearchTabRef = useRef<ResearchTab>('macro');
  const [sizingTicker, setSizingTicker] = useState<string>(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      const tParam = params.get('ticker');
      if (tParam) return tParam.toUpperCase();
    }
    return 'NVDA';
  });
  const [ticker, setTicker] = useState<string>(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      const t = params.get('ticker');
      if (t) return t.toUpperCase();
    }
    return 'NVDA';
  });
  const [searchInput, setSearchInput] = useState<string>(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      const t = params.get('ticker');
      if (t) return t.toUpperCase();
    }
    return 'NVDA';
  });
  const [isNavDrawerOpen, setIsNavDrawerOpen] = useState<boolean>(false);
  const [isCommandPaletteOpen, setIsCommandPaletteOpen] = useState<boolean>(false);
  const [isDiscordModalOpen, setIsDiscordModalOpen] = useState<boolean>(false);
  const [isValuationSettingsOpen, setIsValuationSettingsOpen] = useState<boolean>(false);
  const [isExportMemoModalOpen, setIsExportMemoModalOpen] = useState<boolean>(false);
  const [isSoulCheckOpen, setIsSoulCheckOpen] = useState<boolean>(false);
  const [watchlistSymbols, setWatchlistSymbols] = useState<Set<string>>(new Set());
  const [stockBucketMap, setStockBucketMap] = useState<Record<string, StockTrackingItem>>({});

  const [macroCountry, setMacroCountry] = useState<'US' | 'CA'>('US');
  const [dashboardData, setDashboardData] = useState<MacroDashboardResponse | null>(null);
  const [loadingDashboard, setLoadingDashboard] = useState<boolean>(true);

  const [stockData, setStockData] = useState<StockAnalysisResponse | null>(null);
  const [loadingStock, setLoadingStock] = useState<boolean>(false);

  const fetchWatchlistSymbols = async () => {
    try {
      const items = await fetchWatchlistApi('ALL', false);
      const symSet = new Set<string>();
      const map: Record<string, StockTrackingItem> = {};
      items.forEach((it: StockTrackingItem) => {
        const sym = String(it.symbol).toUpperCase();
        map[sym] = it;
        if (it.bucket === 'WATCHLIST' || it.bucket === 'HOLDING') {
          symSet.add(sym);
        }
      });
      setStockBucketMap(map);
      setWatchlistSymbols(symSet);
    } catch (e) {
      console.warn("Failed to fetch watchlist symbols:", e);
    }
  };

  const toggleWatchlist = async (symbol: string, companyName?: string, targetBuyPrice?: number) => {
    try {
      const sym = symbol.toUpperCase();
      const isStarred = watchlistSymbols.has(sym);
      if (isStarred) {
        await deleteWatchlistApi(sym);
      } else {
        await setStockBucketApi({
          symbol: sym,
          company_name: companyName || sym,
          bucket: 'WATCHLIST',
          target_buy_price: targetBuyPrice,
          portfolio_allocation_pct: 3.0,
        });
      }
      await fetchWatchlistSymbols();
    } catch (e) {
      console.error("Failed to toggle watchlist symbol:", e);
    }
  };

  const stockAbortControllerRef = useRef<AbortController | null>(null);
  const dashboardAbortControllerRef = useRef<AbortController | null>(null);

  const loadDashboard = async (targetCountry: 'US' | 'CA' = macroCountry, forceRefresh: boolean = false) => {
    if (dashboardAbortControllerRef.current) {
      dashboardAbortControllerRef.current.abort();
    }
    const controller = new AbortController();
    dashboardAbortControllerRef.current = controller;

    setLoadingDashboard(true);
    try {
      const data = await fetchMacroDashboard(language, forceRefresh, targetCountry, controller.signal);
      setDashboardData(data);
    } catch (err: any) {
      if (err.name === 'AbortError') return;
      console.error("Dashboard fetch error:", err);
    } finally {
      if (dashboardAbortControllerRef.current === controller) {
        setLoadingDashboard(false);
      }
    }
  };

  useEffect(() => {
    loadDashboard(macroCountry);
    fetchWatchlistSymbols();
  }, [language, macroCountry]);

  const loadStock = async (sym: string, forceRefresh: boolean = false) => {
    if (stockAbortControllerRef.current) {
      stockAbortControllerRef.current.abort();
    }
    const controller = new AbortController();
    stockAbortControllerRef.current = controller;

    setLoadingStock(true);
    try {
      const data = await fetchStockAnalysis(sym, language, controller.signal, forceRefresh);
      setStockData(data);
    } catch (err: any) {
      if (err.name === 'AbortError') return;
      console.error(`Stock fetch error for ${sym}:`, err);
    } finally {
      if (stockAbortControllerRef.current === controller) {
        setLoadingStock(false);
      }
    }
  };

  useEffect(() => {
    return () => {
      if (stockAbortControllerRef.current) stockAbortControllerRef.current.abort();
      if (dashboardAbortControllerRef.current) dashboardAbortControllerRef.current.abort();
    };
  }, []);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (searchInput.trim()) {
      const cleanTicker = searchInput.trim().toUpperCase();
      setTicker(cleanTicker);
      setActiveTab('stock');
      loadStock(cleanTicker);
    }
  };

  const handleSelectRecommendedStock = (sym: string) => {
    setTicker(sym);
    setSearchInput(sym);
    setActiveTab('stock');
    loadStock(sym);
  };

  useEffect(() => {
    if (activeTab === 'stock') {
      loadStock(ticker);
    }
    if (activeTab !== 'watchlist' && activeTab !== 'sizing') {
      lastResearchTabRef.current = activeTab;
    }
    if (typeof window !== 'undefined') {
      const url = new URL(window.location.href);
      url.searchParams.set('tab', activeTab);
      if (activeTab === 'stock') url.searchParams.set('ticker', ticker);
      if (activeTab === 'sizing') url.searchParams.set('ticker', sizingTicker);
      url.searchParams.set('strategy', activeQuantStrategy);
      window.history.replaceState({}, '', url.toString());
    }
    try {
      window.localStorage.setItem(QUANT_STRATEGY_STORAGE_KEY, activeQuantStrategy);
    } catch {
      // ignore storage quota
    }
  }, [activeTab, language, ticker, sizingTicker, activeQuantStrategy]);

  const handleOpenSizingForTicker = (sym?: string) => {
    const clean = (sym || ticker || 'NVDA').toUpperCase();
    setSizingTicker(clean);
    setActiveTab('sizing');
  };

  // Global Keyboard Shortcuts: Esc to close any open modal/drawer, Ctrl+K/Cmd+K for Command Palette
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setIsNavDrawerOpen(false);
        setIsCommandPaletteOpen(false);
        setIsDiscordModalOpen(false);
        setIsExportMemoModalOpen(false);
        setIsValuationSettingsOpen(false);
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setIsCommandPaletteOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  return (
    <div className="min-h-screen bg-canvas text-content-primary font-sans p-4 md:p-8 selection:bg-brand selection:text-white transition-colors duration-150">
      {/* Startup Loading Overlay */}
      <StartupLoadingOverlay isLoading={loadingDashboard && activeTab === 'macro'} />

      <div className="max-w-6xl mx-auto relative z-10">
        
        {/* Main Editorial Masthead & Single-Accent Navigation */}
        <header className="flex flex-col gap-4 mb-6">
          {/* Top Row: Hamburger Hub, Brand Mark, Search Bar, Notification Centre, Language & Theme */}
          <div className="flex flex-col md:flex-row items-center justify-between gap-3 w-full">
            {/* Left: Hamburger Menu Button + Brand Mark */}
            <div className="flex items-center gap-2.5 shrink-0">
              <button
                onClick={() => setIsNavDrawerOpen(true)}
                aria-label={t.navDrawerTitle || 'Toggle Workstation Hub'}
                title={t.navDrawerTitle || 'Toggle Workstation Hub'}
                className="p-2 rounded border border-border-subtle bg-surface hover:bg-surface-subtle text-content-secondary hover:text-content-primary transition-colors cursor-pointer"
              >
                <Menu className="w-4 h-4 text-content-primary" />
              </button>

              <div className="flex items-center gap-2.5">
                <PrismLoopLogo size="md" />
                <div className="flex flex-col">
                  <div className="flex items-baseline gap-1.5 leading-none">
                    <span className="text-lg md:text-xl font-semibold tracking-tight text-content-primary">
                      PRISM
                    </span>
                    <span className="text-lg md:text-xl font-semibold tracking-tight text-brand">
                      LOOP
                    </span>
                  </div>
                  {t.appSubtitle && (
                    <span className="text-xs text-content-muted mt-0.5 hidden sm:inline">
                      {t.appSubtitle}
                    </span>
                  )}
                </div>
              </div>
            </div>

            {/* Center: Search Bar */}
            <form onSubmit={handleSearch} className="relative flex-1 w-full md:max-w-xl lg:max-w-2xl">
              <input
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder={t.searchPlaceholder}
                className="w-full bg-surface border border-border-subtle hover:border-border-strong focus:border-brand rounded px-3.5 py-2 text-xs text-content-primary placeholder:text-content-muted focus:outline-none transition-colors"
              />
              <button
                type="submit"
                aria-label={t.searchButton}
                className="absolute right-2 top-1/2 -translate-y-1/2 p-1.5 text-content-muted hover:text-brand transition-colors cursor-pointer"
              >
                <Search className="w-4 h-4" />
              </button>
            </form>

            {/* Right Controls: Notification Centre, Language & Theme Switchers */}
            <div className="flex items-center gap-2 shrink-0">
              <NotificationCenter onSelectTicker={handleSelectRecommendedStock} onOpenPreMarket={() => setActiveTab('premarket')} />
              <LanguageSelector />
              <ThemeToggle />
            </div>
          </div>

          {/* Editorial Navigation Bar (2px Ink Baseline + Single Vermilion Active Underline) */}
          <nav
            aria-label="Primary Workstation Sections"
            className="flex items-center gap-3 md:gap-4 overflow-x-auto border-b-2 border-border-ink pt-1"
          >
            <button
              onClick={() => setActiveTab('macro')}
              aria-current={activeTab === 'macro' ? 'page' : undefined}
              className={`py-2.5 text-xs md:text-sm whitespace-nowrap transition-colors cursor-pointer border-b-2 -mb-[2px] flex items-center gap-1.5 ${
                activeTab === 'macro'
                  ? 'border-brand text-content-primary font-medium'
                  : 'border-transparent text-content-muted hover:text-content-primary'
              }`}
            >
              <LayoutDashboard className="w-3.5 h-3.5 opacity-80" />
              <span>{t.tabMacro}</span>
              <span className="text-xs font-mono text-content-muted">({macroCountry})</span>
            </button>

            <button
              onClick={() => setActiveTab('news')}
              aria-current={activeTab === 'news' ? 'page' : undefined}
              className={`py-2.5 text-xs md:text-sm whitespace-nowrap transition-colors cursor-pointer border-b-2 -mb-[2px] flex items-center gap-1.5 ${
                activeTab === 'news'
                  ? 'border-brand text-content-primary font-medium'
                  : 'border-transparent text-content-muted hover:text-content-primary'
              }`}
            >
              <Newspaper className="w-3.5 h-3.5 opacity-80" />
              <span>{t.tabNewsPortfolio}</span>
            </button>

            <button
              onClick={() => setActiveTab('picks')}
              aria-current={activeTab === 'picks' ? 'page' : undefined}
              className={`py-2.5 text-xs md:text-sm whitespace-nowrap transition-colors cursor-pointer border-b-2 -mb-[2px] flex items-center gap-1.5 ${
                activeTab === 'picks'
                  ? 'border-brand text-content-primary font-medium'
                  : 'border-transparent text-content-muted hover:text-content-primary'
              }`}
            >
              <Sparkles className="w-3.5 h-3.5 opacity-80" />
              <span>{t.tabPicks}</span>
            </button>

            <button
              onClick={() => setActiveTab('watchlist')}
              aria-current={activeTab === 'watchlist' ? 'page' : undefined}
              className={`py-2.5 text-xs md:text-sm whitespace-nowrap transition-colors cursor-pointer border-b-2 -mb-[2px] flex items-center gap-1.5 ${
                activeTab === 'watchlist'
                  ? 'border-brand text-content-primary font-medium'
                  : 'border-transparent text-content-muted hover:text-content-primary'
              }`}
            >
              <Star className="w-3.5 h-3.5 text-warning opacity-90" />
              <span>{t.tabWatchlist}</span>
              {watchlistSymbols.size > 0 && (
                <span className="px-1.5 py-0.5 bg-surface-subtle border border-border-subtle text-xs font-mono font-semibold text-content-primary rounded-[4px] leading-none">
                  {watchlistSymbols.size}
                </span>
              )}
            </button>

            <button
              onClick={() => setActiveTab('stock')}
              aria-current={activeTab === 'stock' ? 'page' : undefined}
              className={`py-2.5 text-xs md:text-sm whitespace-nowrap transition-colors cursor-pointer border-b-2 -mb-[2px] flex items-center gap-1.5 ${
                activeTab === 'stock'
                  ? 'border-brand text-content-primary font-medium'
                  : 'border-transparent text-content-muted hover:text-content-primary'
              }`}
            >
              <LineChart className="w-3.5 h-3.5 opacity-80" />
              <span>{t.tabStock}</span>
              <span className="text-xs font-mono text-brand">${ticker}</span>
            </button>

            <button
              onClick={() => setActiveTab('premarket')}
              aria-current={activeTab === 'premarket' ? 'page' : undefined}
              className={`py-2.5 text-xs md:text-sm whitespace-nowrap transition-colors cursor-pointer border-b-2 -mb-[2px] flex items-center gap-1.5 ${
                activeTab === 'premarket'
                  ? 'border-brand text-content-primary font-medium'
                  : 'border-transparent text-content-muted hover:text-content-primary'
              }`}
            >
              <Sunrise className="w-3.5 h-3.5 opacity-80" />
              <span>{t.tabPreMarket}</span>
            </button>

            <button
              onClick={() => setActiveTab('toobusy')}
              aria-current={activeTab === 'toobusy' ? 'page' : undefined}
              className={`py-2.5 text-xs md:text-sm whitespace-nowrap transition-colors cursor-pointer border-b-2 -mb-[2px] flex items-center gap-1.5 ${
                activeTab === 'toobusy'
                  ? 'border-brand text-content-primary font-medium'
                  : 'border-transparent text-content-muted hover:text-content-primary'
              }`}
            >
              <Clock className="w-3.5 h-3.5 opacity-80" />
              <span>{t.tabTooBusy}</span>
            </button>
          </nav>
        </header>

        {/* TAB 1: MACRO DASHBOARD */}
        {activeTab === 'macro' && (
          loadingDashboard ? (
            <div className="flex flex-col items-center justify-center py-20 text-content-muted gap-3">
              <RefreshCw className="w-8 h-8 animate-spin text-brand" />
              <p className="text-xs">Fetching North American Macro Data...</p>
            </div>
          ) : dashboardData ? (
            <div className="space-y-6">
              <MacroDashboard
                macroData={dashboardData.macro_assessment}
                policyNews={dashboardData.policy_news}
                supportingFacts={dashboardData.empirical_supporting_facts}
                credibleSources={dashboardData.credible_sources}
                selectedCountry={macroCountry}
                onSelectCountry={(country) => {
                  setMacroCountry(country);
                }}
                onRefreshMacro={async (country) => {
                  await loadDashboard(country || macroCountry, true);
                }}
              />

              {/* Call to Action to proceed to Tab 2: Stock Picks */}
              <div className="prism-card p-5 flex flex-col sm:flex-row items-center justify-between gap-4">
                <div className="flex items-start gap-3">
                  <Sparkles className="w-5 h-5 text-positive mt-0.5 shrink-0" />
                  <div>
                    <h4 className="text-sm font-semibold text-content-primary">
                      {language === 'zh'
                        ? '根据宏观周期策略探索精选股票池'
                        : 'Explore Sector Champions & Macro-Driven Stock Universe'}
                    </h4>
                    <p className="text-xs md:text-sm text-content-secondary mt-1 leading-relaxed">
                      {language === 'zh'
                        ? `当前宏观判定为「${dashboardData.macro_assessment.cycle_stage}」，点击前往精选股票池查看行业领跑者与隐形冠军`
                        : `Current cycle is identified as "${dashboardData.macro_assessment.cycle_stage}". Proceed to view curated champions and gold nuggets.`}
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => setActiveTab('picks')}
                  className="w-full sm:w-auto px-5 py-2.5 bg-brand hover:bg-brand-hover text-white rounded text-xs font-medium transition-colors flex items-center justify-center gap-2 cursor-pointer shrink-0 group"
                >
                  <span>{t.tabPicks}</span>
                  <ChevronRight className="w-4 h-4 group-hover:translate-x-0.5 transition-transform" />
                </button>
              </div>
            </div>
          ) : (
            <div className="prism-card p-6 text-center max-w-2xl mx-auto my-12 border-negative">
              <ShieldAlert className="w-10 h-10 text-negative mx-auto mb-3" />
              <h3 className="text-base font-semibold text-negative mb-2">Backend Service Connection Timeout</h3>
              <p className="text-xs md:text-sm text-content-secondary mb-4 leading-relaxed">
                Unable to reach backend service at <code className="bg-surface-subtle px-2 py-0.5 rounded font-mono text-content-primary">{`http://${window.location.hostname}:8000`}</code>.
                <br />
                If connecting from another device on your Wi-Fi network, Windows Defender Firewall may be blocking inbound traffic on port 8000.
              </p>
              <button
                onClick={() => loadDashboard()}
                className="px-4 py-2 bg-negative hover:opacity-90 text-white rounded text-xs font-medium transition-opacity cursor-pointer inline-flex items-center gap-2"
              >
                <RefreshCw className="w-4 h-4" />
                <span>Retry Connection</span>
              </button>
            </div>
          )
        )}

        {/* TAB 2: NEWS & PORTFOLIO ANALYSIS */}
        {activeTab === 'news' && (
          <Suspense fallback={<div className="prism-card p-8 text-center text-sm text-content-muted">Loading module...</div>}>
            <NewsPortfolioAnalysis
              onSelectTicker={handleSelectRecommendedStock}
              onOpenWatchlistDrawer={() => setActiveTab('watchlist')}
              watchlistCount={watchlistSymbols.size}
            />
          </Suspense>
        )}

        {/* TAB 3: STOCK PICKS (RECOMMENDED STOCKS GRID) */}
        {activeTab === 'picks' && (
          <Suspense fallback={<div className="prism-card p-8 text-center text-sm text-content-muted">Loading module...</div>}>
          {loadingDashboard ? (
            <div className="flex flex-col items-center justify-center py-20 text-content-muted gap-3">
              <RefreshCw className="w-7 h-7 animate-spin text-brand" />
              <p className="text-xs">Fetching Macro-Driven Stock Recommendations...</p>
            </div>
          ) : dashboardData ? (
            <div className="space-y-6">
              <RecommendedStocksGrid
                recommendations={dashboardData.recommendations}
                onSelectStock={handleSelectRecommendedStock}
                watchlistSymbols={watchlistSymbols}
                onToggleWatchlist={toggleWatchlist}
                cycleStage={dashboardData.macro_assessment.cycle_stage}
                onBackToMacro={() => setActiveTab('macro')}
                selectedCountry={macroCountry}
                onSelectCountry={(c) => {
                  setMacroCountry(c);
                }}
                onRefreshRecommendations={async (category, offset) => {
                  try {
                    const res = await refreshRecommendationsApi(category, offset, language, macroCountry);
                    if (dashboardData && dashboardData.recommendations) {
                      const updatedRecs = { ...dashboardData.recommendations };
                      if (category === 'SECTOR') {
                        updatedRecs.sector_overweight_stocks = res.stocks || res.sector_overweight_stocks;
                      } else if (category === 'OVERALL') {
                        updatedRecs.overall_recommended_stocks = res.stocks || res.overall_recommended_stocks;
                      } else if (category === 'GOLD') {
                        updatedRecs.gold_nugget_stocks = res.stocks || res.gold_nugget_stocks;
                      } else if (res.sector_overweight_stocks) {
                        dashboardData.recommendations = res;
                      }
                      setDashboardData({ ...dashboardData, recommendations: updatedRecs });
                    }
                  } catch (e) {
                    console.warn("Failed to refresh recommendations:", e);
                  }
                }}
              />
            </div>
          ) : (
            <div className="prism-card p-6 text-center max-w-2xl mx-auto my-12 border-negative">
              <ShieldAlert className="w-10 h-10 text-negative mx-auto mb-3" />
              <h3 className="text-base font-semibold text-negative mb-2">Backend Service Connection Timeout</h3>
              <p className="text-xs md:text-sm text-content-secondary mb-4 leading-relaxed">
                Unable to reach backend service for stock recommendations.
              </p>
              <button
                onClick={() => loadDashboard()}
                className="px-4 py-2 bg-negative hover:opacity-90 text-white rounded text-xs font-medium transition-opacity cursor-pointer inline-flex items-center gap-2"
              >
                <RefreshCw className="w-4 h-4" />
                <span>Retry Connection</span>
              </button>
            </div>
          )}
          </Suspense>
        )}

        {/* TAB 4: SINGLE STOCK DEEP-DIVE ANALYSIS */}
        {activeTab === 'stock' && (
          <Suspense fallback={<div className="prism-card p-8 text-center text-sm text-content-muted">Loading module...</div>}>
          {loadingStock ? (
            <div className="flex flex-col items-center justify-center py-20 text-content-muted gap-3">
              <RefreshCw className="w-7 h-7 animate-spin text-brand" />
              <p className="text-xs font-mono">Fetching real-time market data & running debate for ${ticker}...</p>
            </div>
          ) : (
            stockData && (
              stockData.stock && stockData.stock.is_valid === false ? (
                <div className="prism-card p-8 text-center max-w-2xl mx-auto my-8 border-negative">
                  <div className="prism-badge-negative w-fit mx-auto mb-4 p-2">
                    <ShieldAlert className="w-7 h-7" />
                  </div>
                  <h3 className="text-xl font-semibold text-content-primary mb-2 font-mono">
                    NO REAL DATA FOUND FOR TICKER: ${ticker}
                  </h3>
                  <p className="text-xs md:text-sm text-content-secondary mb-6 leading-relaxed bg-surface-subtle p-4 rounded border border-border-subtle">
                    {stockData.stock.error || `No active market data feed found for symbol '${ticker}'. Please check symbol spelling or add '.TO' suffix for TSX stocks (e.g. $XEQT.TO, $SHOP.TO, $TD.TO).`}
                  </p>
                </div>
              ) : (
                <>
                  {/* Back to Stock Picks & Macro Dashboard Navigation Buttons */}
                  <div className="mb-4 flex items-center gap-2 flex-wrap">
                    <button
                      onClick={() => setActiveTab('picks')}
                      className="h-8 px-3.5 bg-surface hover:bg-surface-subtle border border-border-subtle hover:border-brand text-content-secondary hover:text-brand rounded text-xs font-medium transition-colors inline-flex items-center gap-2 cursor-pointer group"
                      title={t.backToStockPicks}
                    >
                      <ArrowLeft className="w-3.5 h-3.5 group-hover:-translate-x-0.5 transition-transform text-brand" />
                      <span>{t.backToStockPicks}</span>
                    </button>
                    <button
                      onClick={() => setActiveTab('macro')}
                      className="h-8 px-3.5 bg-surface hover:bg-surface-subtle border border-border-subtle hover:border-brand text-content-secondary hover:text-brand rounded text-xs font-medium transition-colors inline-flex items-center gap-2 cursor-pointer group"
                      title={t.backToMacro}
                    >
                      <LayoutDashboard className="w-3.5 h-3.5 text-brand" />
                      <span>{t.backToMacro}</span>
                    </button>
                  </div>

                  {/* Stock Header Card with Bucket Selector & Actions */}
                  <div className="prism-card p-5 mb-6 flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
                    <div>
                      <div className="flex items-center gap-2 mb-1.5 flex-wrap">
                        <span className="text-xl font-semibold text-content-primary">{stockData.stock.company_name}</span>
                        <span className="prism-badge-brand text-xs">
                          {stockData.stock.symbol} ({stockData.stock.market})
                        </span>
                        {(() => {
                          const sym = stockData?.stock?.symbol?.toUpperCase() || '';
                          const trackingItem = stockBucketMap[sym];
                          const currentBucket: StockBucket = trackingItem?.bucket || 'REGULAR';
                          const currPrice = Number(stockData?.stock?.current_price ?? stockData?.pricing?.current_price ?? 0);

                          return (
                            <div className="flex items-center gap-2 ml-1 flex-wrap">
                              <StockBucketBadge
                                symbol={sym}
                                companyName={stockData.stock.company_name}
                                currentBucket={currentBucket}
                                currentPrice={currPrice}
                                buyInPrice={trackingItem?.buy_in_price ?? undefined}
                                buyInDate={trackingItem?.buy_in_date ?? undefined}
                                sharesHeld={trackingItem?.shares_held ?? undefined}
                                onBucketChange={async () => {
                                  await fetchWatchlistSymbols();
                                }}
                              />

                              <button
                                onClick={() => setIsExportMemoModalOpen(true)}
                                className="h-8 px-3 bg-surface border border-border-subtle hover:border-brand text-brand rounded text-xs font-medium transition-colors inline-flex items-center gap-1.5 cursor-pointer"
                                title={t.exportMemoTitle}
                              >
                                <FileText className="w-3.5 h-3.5" />
                                <span>{t.exportMemoBtn}</span>
                              </button>

                              <button
                                onClick={() => setIsSoulCheckOpen(true)}
                                className="h-8 px-3 bg-surface border border-border-subtle hover:border-positive text-positive rounded text-xs font-medium transition-colors inline-flex items-center gap-1.5 cursor-pointer"
                                title={language === 'zh' ? '投前灵魂四问与先验记录' : 'Pre-Trade Soul Check & Prior'}
                              >
                                <Compass className="w-3.5 h-3.5 text-positive" />
                                <span>{language === 'zh' ? '投前自省' : 'Soul Check'}</span>
                              </button>

                              <button
                                type="button"
                                onClick={() => handleOpenSizingForTicker(sym)}
                                className="h-8 px-3 bg-surface border border-border-subtle hover:border-brand text-content-primary hover:text-brand rounded text-xs font-medium transition-colors inline-flex items-center gap-1.5 cursor-pointer"
                                title={language === 'zh' ? '计算该标的建议股数与止损风险' : 'Calculate Position Size & Max Loss'}
                              >
                                <Calculator className="w-3.5 h-3.5 text-positive" />
                                <span>{language === 'zh' ? '计算仓位' : 'Size Position'}</span>
                              </button>
                            </div>
                          );
                        })()}
                      </div>
                      <div className="text-xs font-mono text-content-muted flex items-center gap-3">
                        <span>{t.source}: <span className="text-content-secondary font-medium">{stockData.stock.source}</span></span>
                        <span>·</span>
                        <span>Ground Truth: <span className="text-positive font-semibold">{t.groundTruthVerified}</span></span>
                      </div>
                    </div>

                    <div className="flex items-center gap-6">
                      <div>
                        <div className="text-xs text-content-muted flex items-center gap-1.5 mb-0.5">
                          <span>{t.currentMarketPrice}</span>
                          <a
                            href={`https://finance.yahoo.com/quote/${encodeURIComponent(stockData.stock.symbol)}`}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-xs font-medium text-brand hover:text-brand-hover hover:underline transition-colors ml-0.5"
                            title={t.verifyOnYahoo}
                          >
                            <span>Yahoo Finance</span>
                            <ExternalLink className="w-3 h-3 inline opacity-80" />
                          </a>
                        </div>
                        <div className="text-xl font-semibold font-mono text-content-primary">
                          ${stockData.stock.current_price} <span className="text-xs font-normal text-content-muted">{stockData.stock.currency}</span>
                        </div>
                      </div>
                      <div>
                        <div className="text-xs text-content-muted">
                          <BilingualHoverCard termKey="FCF">
                            {t.freeCashFlow}
                          </BilingualHoverCard>
                        </div>
                        <div className="text-base font-semibold font-mono text-positive">
                          {stockData.stock.free_cash_flow && Math.abs(stockData.stock.free_cash_flow) >= 1e9
                            ? `$${(stockData.stock.free_cash_flow / 1e9).toFixed(2)}B ${stockData.stock.currency || 'USD'}`
                            : (stockData.stock.free_cash_flow && Math.abs(stockData.stock.free_cash_flow) >= 1e6
                                ? `$${Math.round(stockData.stock.free_cash_flow / 1e6)}M ${stockData.stock.currency || 'USD'}`
                                : 'N/A (ETF/Financial)')}
                        </div>
                      </div>
                      <div>
                        <div className="text-xs text-content-muted">
                          <BilingualHoverCard termKey="PE">
                            {t.peRatio}
                          </BilingualHoverCard>
                        </div>
                        <div className="text-base font-semibold font-mono text-brand">
                          {stockData.stock.pe_ratio ? `${stockData.stock.pe_ratio}x` : 'N/A'}
                        </div>
                      </div>
                    </div>
                  </div>

                  {(() => {
                    const allRecs: any[] = [];
                    if (dashboardData?.recommendations) {
                      if (Array.isArray(dashboardData.recommendations)) {
                        allRecs.push(...dashboardData.recommendations);
                      } else {
                        if (dashboardData.recommendations.sector_overweight_stocks) allRecs.push(...dashboardData.recommendations.sector_overweight_stocks);
                        if (dashboardData.recommendations.overall_recommended_stocks) allRecs.push(...dashboardData.recommendations.overall_recommended_stocks);
                        if (dashboardData.recommendations.gold_nugget_stocks) allRecs.push(...dashboardData.recommendations.gold_nugget_stocks);
                      }
                    }
                    const matchedRec = allRecs.find(r => r.symbol?.toUpperCase() === stockData.stock?.symbol?.toUpperCase());

                    const background = stockData.profile?.company_background 
                      || (stockData.fundamentals as any)?.company_background 
                      || (stockData.fundamentals as any)?.company_profile?.company_background 
                      || matchedRec?.company_background;

                    const catalysts: string[] = stockData.profile?.growth_catalysts 
                      || stockData.profile?.key_catalysts 
                      || (stockData.fundamentals as any)?.growth_catalysts 
                      || (stockData.fundamentals as any)?.company_profile?.growth_catalysts 
                      || matchedRec?.key_catalysts 
                      || [];

                    const drivers: string[] = stockData.profile?.revenue_drivers 
                      || (stockData.fundamentals as any)?.revenue_drivers 
                      || (stockData.fundamentals as any)?.company_profile?.revenue_drivers 
                      || (matchedRec as any)?.revenue_drivers 
                      || [];

                    const whyInvest = matchedRec?.why_recommend_rationale 
                      || (matchedRec as any)?.why_invest_now 
                      || (stockData.debate?.cio_verdict?.judge_summary 
                          ? `${stockData.stock.symbol} ${stockData.debate.cio_verdict.judge_summary}` 
                          : `High conviction strategic candidate aligned with current macroeconomic cycle.`);

                    if (!background && catalysts.length === 0 && drivers.length === 0) return null;

                    return (
                      <div className="prism-card p-6 mb-6 space-y-5">
                        <div className="p-4 rounded bg-surface-subtle border border-border-strong">
                          <div className="flex items-center gap-2 text-xs font-semibold text-brand mb-1.5">
                            <TrendingUp className="w-4 h-4" />
                            <span>{t.whyInvestNow}</span>
                          </div>
                          <p className="text-sm text-content-primary leading-relaxed">
                            {whyInvest}
                          </p>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                          {/* 1. Core Business Background */}
                          <div className="p-4 rounded bg-surface-subtle border border-border-subtle flex flex-col justify-between">
                            <div>
                              <div className="flex items-center gap-2 font-semibold text-sm text-content-primary mb-2">
                                <Layers className="w-4 h-4 text-brand" />
                                <span>{t.companyBackground}</span>
                              </div>
                              <p className="text-xs md:text-sm text-content-secondary leading-relaxed">
                                {background}
                              </p>
                            </div>
                            <div className="mt-3 pt-2.5 border-t border-border-subtle flex items-center justify-between text-xs font-mono text-content-muted">
                              <span>Sector: <span className="text-content-primary font-medium">{stockData.profile?.sector || stockData.stock.market}</span></span>
                              <span className="text-positive font-semibold">Verified Registry</span>
                            </div>
                          </div>

                          {/* 2. Key Growth Catalysts */}
                          <div className="p-4 rounded bg-surface-subtle border border-border-subtle">
                            <div className="flex items-center gap-2 font-semibold text-sm text-warning-text mb-2.5">
                              <Sparkles className="w-4 h-4 text-warning" />
                              <span>{t.growthCatalysts}</span>
                            </div>
                            <ul className="divide-y divide-border-subtle">
                              {catalysts.map((cat: string, idx: number) => (
                                <li key={idx} className="py-2 first:pt-0 last:pb-0 text-xs text-content-primary flex items-start gap-2 leading-relaxed">
                                  <span className="text-warning font-semibold">▸</span>
                                  <span>{cat}</span>
                                </li>
                              ))}
                            </ul>
                          </div>

                          {/* 3. Revenue Drivers & Segments */}
                          <div className="p-4 rounded bg-surface-subtle border border-border-subtle">
                            <div className="flex items-center gap-2 font-semibold text-sm text-brand-text mb-2.5">
                              <BarChart3 className="w-4 h-4 text-brand" />
                              <span>{t.revenueDrivers}</span>
                            </div>
                            <ul className="divide-y divide-border-subtle">
                              {drivers.map((drv: string, idx: number) => (
                                <li key={idx} className="py-2 first:pt-0 last:pb-0 text-xs text-content-primary flex items-start gap-2 leading-relaxed">
                                  <span className="text-brand font-semibold">•</span>
                                  <span>{drv}</span>
                                </li>
                              ))}
                            </ul>
                          </div>
                        </div>
                      </div>
                    );
                  })()}

                  <PricingChart pricingData={stockData.pricing} stockData={stockData.stock} />
                  <DebateArena
                    debateData={stockData.debate}
                    stock={stockData.stock}
                    pricing={stockData.pricing}
                    onRefreshDebate={(force) => loadStock(stockData.stock.symbol, force ?? true)}
                    isHolding={stockBucketMap[stockData.stock.symbol.toUpperCase()]?.bucket === 'HOLDING'}
                    buyInPrice={stockBucketMap[stockData.stock.symbol.toUpperCase()]?.buy_in_price}
                  />
                  <SecTextMiningViewer
                    symbol={stockData.stock.symbol}
                    earningsQuality={stockData.pricing?.earnings_quality}
                    provenance={stockData.pricing?.provenance}
                  />
                  <BacktestViewer symbol={stockData.stock.symbol} />

                  <div className="prism-card p-5">
                    <div className="prism-section-head flex items-center gap-2 text-sm font-semibold text-content-primary">
                      <ShieldCheck className="w-4 h-4 text-brand" />
                      <span>{t.fundamentalReportTitle}</span>
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                      <div className="prism-surface-subtle p-3.5">
                        <span className="text-content-muted block mb-1">
                          <BilingualHoverCard termKey="FCF">
                            {t.fcfQualityAssessment}
                          </BilingualHoverCard>:
                        </span>
                        <span className="font-semibold text-sm text-positive">{stockData.fundamentals.fcf_quality}</span>
                      </div>
                      <div className="prism-surface-subtle p-3.5">
                        <span className="text-content-muted block mb-1">
                          <BilingualHoverCard termKey="MoatRating">
                            {t.moatRating}
                          </BilingualHoverCard>:
                        </span>
                        <span className="font-semibold text-sm text-brand">{stockData.fundamentals.moat_rating}</span>
                      </div>
                      <div className="prism-surface-subtle p-3.5">
                        <span className="text-content-muted block mb-1">
                          <BilingualHoverCard termKey="GuidanceShift">
                            {t.guidanceShiftDeltas}
                          </BilingualHoverCard>:
                        </span>
                        <span className="font-semibold text-sm text-warning-text">{stockData.fundamentals.guidance_shift_deltas[0].added_disclaimer}</span>
                      </div>
                    </div>
                  </div>
                </>
              )
            )
          )}
          </Suspense>
        )}
        
        {/* PRE-MARKET KANBAN (09:20 EST BRIEFING) */}
        {activeTab === 'premarket' && (
          <Suspense fallback={<div className="prism-card p-8 text-center text-sm text-content-muted">Loading Pre-Market Kanban...</div>}>
            <PreMarketView
              activeStrategy={activeQuantStrategy}
              onChangeStrategy={setActiveQuantStrategy}
              onSelectTicker={handleSelectRecommendedStock}
              onOpenWatchlist={() => setActiveTab('watchlist')}
              onOpenEodKanban={() => setActiveTab('toobusy')}
              onOpenDiscord={() => setIsDiscordModalOpen(true)}
            />
          </Suspense>
        )}

        {/* TAB 6: EOD KANBAN — STANDALONE 10-MINUTE EOD SYSTEMATIC INDEX TOOL */}
        {activeTab === 'toobusy' && (
          <Suspense fallback={<div className="prism-card p-8 text-center text-sm text-content-muted">Loading EOD Kanban 10-Min Engine...</div>}>
            <TooBusyView
              activeStrategy={activeQuantStrategy}
              onChangeStrategy={setActiveQuantStrategy}
            />
          </Suspense>
        )}

        {/* FULL-PAGE WORKSPACE 1: PORTFOLIO, WATCHLIST & PRICE ALERTS HUB */}
        {activeTab === 'watchlist' && (
          <Suspense fallback={<div className="prism-card p-8 text-center text-sm text-content-muted">Loading Watchlist &amp; Alerts Hub...</div>}>
            <WatchlistAlertsView
              onSelectStock={handleSelectRecommendedStock}
              onOpenSizing={(sym) => handleOpenSizingForTicker(sym)}
              onOpenDiscord={() => setIsDiscordModalOpen(true)}
              onOpenValuationSettings={() => setIsValuationSettingsOpen(true)}
              onBackToResearch={() => setActiveTab(lastResearchTabRef.current)}
              onWatchlistChange={fetchWatchlistSymbols}
            />
          </Suspense>
        )}

        {/* FULL-PAGE WORKSPACE 2: BEGINNER POSITION SIZING & RISK PLANNER */}
        {activeTab === 'sizing' && (
          <Suspense fallback={<div className="prism-card p-8 text-center text-sm text-content-muted">Loading Position Sizing &amp; Risk Planner...</div>}>
            <PositionSizingView
              initialTicker={sizingTicker}
              onSelectStock={handleSelectRecommendedStock}
              onBackToResearch={() => setActiveTab(lastResearchTabRef.current)}
              onWatchlistChange={fetchWatchlistSymbols}
            />
          </Suspense>
        )}

        {/* Suspended Lazy Modals & Drawers */}
        <Suspense fallback={null}>
          {/* Streamlined Left-Side Hamburger Workstation Hub (PL-738.1) */}
          <NavigationDrawer
            isOpen={isNavDrawerOpen}
            onClose={() => setIsNavDrawerOpen(false)}
            onOpenWatchlist={() => setActiveTab('watchlist')}
            onOpenCalculator={() => handleOpenSizingForTicker(ticker)}
            onOpenDiscord={() => setIsDiscordModalOpen(true)}
            onOpenValuationSettings={() => setIsValuationSettingsOpen(true)}
            activeTab={activeTab}
            watchlistCount={watchlistSymbols.size}
          />

          {/* Command Palette Modal (Still accessible via Ctrl+K) */}
          <CommandPalette
            isOpen={isCommandPaletteOpen}
            onClose={() => setIsCommandPaletteOpen(false)}
            onOpenWatchlist={() => setActiveTab('watchlist')}
            onSelectTicker={(sym) => {
              setTicker(sym);
              setSearchInput(sym);
              setActiveTab('stock');
            }}
          />

          {/* Discord Push Alert Settings Modal */}
          <DiscordAlertSettingsModal
            isOpen={isDiscordModalOpen}
            onClose={() => setIsDiscordModalOpen(false)}
            activeStrategy={activeQuantStrategy}
          />

          {/* Alert Sensitivity & Valuation Settings Modal */}
          <ValuationSettingsModal
            isOpen={isValuationSettingsOpen}
            onClose={() => setIsValuationSettingsOpen(false)}
            onSettingsSaved={() => {
              if (activeTab === 'stock' && ticker) {
                loadStock(ticker);
              } else {
                loadDashboard();
              }
            }}
          />

          {/* Institutional Investment Memo Export Modal */}
          {stockData && (
            <ExportMemoModal
              isOpen={isExportMemoModalOpen}
              onClose={() => setIsExportMemoModalOpen(false)}
              memoData={{
                stock: stockData.stock,
                macro: stockData.macro,
                pricing: stockData.pricing,
                debate: stockData.debate,
                fundamentals: stockData.fundamentals,
                secMining: null,
                backtest: null,
                language
              }}
            />
          )}

          {/* Pre-Trade Four Soul Questions & Bayesian Journal Modal */}
          <PreTradeSoulCheckModal
            isOpen={isSoulCheckOpen}
            onClose={() => setIsSoulCheckOpen(false)}
            symbol={stockData?.stock?.symbol || ticker}
            currentPrice={stockData?.stock?.current_price}
          />
        </Suspense>
      </div>
    </div>
  );
};

export default App;
