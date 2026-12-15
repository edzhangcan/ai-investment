import React, { useState, useEffect, useRef, useCallback, Suspense, lazy } from 'react';
import {
  LayoutDashboard,
  LineChart,
  Search,
  Menu,
  Clock,
  Sunrise,
  Briefcase
} from 'lucide-react';
const MacroDashboard = lazy(() => import('./components/MacroDashboard').then(m => ({ default: m.MacroDashboard })));
import { NotificationCenter } from './components/NotificationCenter';
import { LanguageSelector } from './components/LanguageSelector';
import { ThemeToggle } from './components/ThemeToggle';
import { PrismLoopLogo } from './components/PrismLoopLogo';
import { useLanguage } from './context/LanguageContext';
import {
  fetchMacroDashboard,
  fetchStockAnalysis,
  refreshRecommendationsApi,
  fetchWatchlistApi,
  deleteWatchlistApi,
  setStockBucketApi,
  updatePushAlertStrategyApi,
  fetchPushAlertConfig,
} from './api/client';
import { MacroDashboardResponse, QuantStrategyProfile, StockAnalysisResponse, StockTrackingItem } from './types';
import { QUANT_STRATEGY_STORAGE_KEY } from './constants/quant';

// Code Splitting & Lazy-Loaded Modals / Viewers
const NavigationDrawer = lazy(() => import('./components/NavigationDrawer').then(m => ({ default: m.NavigationDrawer })));
const WatchlistAlertsView = lazy(() => import('./components/WatchlistAlertsView').then(m => ({ default: m.WatchlistAlertsView })));
const PositionSizingView = lazy(() => import('./components/PositionSizingView').then(m => ({ default: m.PositionSizingView })));
const CommandPalette = lazy(() => import('./components/CommandPalette').then(m => ({ default: m.CommandPalette })));
const DiscordAlertSettingsModal = lazy(() => import('./components/DiscordAlertSettingsModal').then(m => ({ default: m.DiscordAlertSettingsModal })));
const ValuationSettingsModal = lazy(() => import('./components/ValuationSettingsModal').then(m => ({ default: m.ValuationSettingsModal })));
const ExportMemoModal = lazy(() => import('./components/ExportMemoModal').then(m => ({ default: m.ExportMemoModal })));
const PreTradeSoulCheckModal = lazy(() => import('./components/PreTradeSoulCheckModal').then(m => ({ default: m.PreTradeSoulCheckModal })));
const EquityLabView = lazy(() => import('./components/EquityLabView').then(m => ({ default: m.EquityLabView })));
const PreMarketView = lazy(() => import('./components/PreMarketView').then(m => ({ default: m.PreMarketView })));
const TooBusyView = lazy(() => import('./components/TooBusyView').then(m => ({ default: m.TooBusyView })));

export type ResearchTab = 'premarket' | 'toobusy' | 'portfolio' | 'equity' | 'macro';
export type WorkspaceTab = ResearchTab | 'sizing';

const getSmartEtDefaultTab = (): 'premarket' | 'toobusy' => {
  try {
    const parts = new Intl.DateTimeFormat('en-US', {
      timeZone: 'America/New_York',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    }).formatToParts(new Date());
    const hh = parseInt(parts.find((p) => p.type === 'hour')?.value || '12', 10);
    const mm = parseInt(parts.find((p) => p.type === 'minute')?.value || '0', 10);
    const hhmm = (hh === 24 ? 0 : hh) * 100 + mm;
    if (hhmm >= 400 && hhmm < 1030) return 'premarket';
  } catch {
    // Fallback cleanly to EOD Kanban if Intl timezone unavailable
  }
  return 'toobusy';
};

const resolveTabAndSubTab = (rawTab: string | null, rawSub: string | null): { tab: WorkspaceTab; subTab: 'screener' | 'deepdive' } => {
  const t = (rawTab || '').toLowerCase().trim();
  const s = (rawSub || '').toLowerCase().trim();
  if (t === 'premarket') return { tab: 'premarket', subTab: 'screener' };
  if (t === 'toobusy') return { tab: 'toobusy', subTab: 'screener' };
  if (t === 'portfolio' || t === 'watchlist' || t === 'news') return { tab: 'portfolio', subTab: 'screener' };
  if (t === 'equity') return { tab: 'equity', subTab: s === 'deepdive' ? 'deepdive' : 'screener' };
  if (t === 'picks') return { tab: 'equity', subTab: 'screener' };
  if (t === 'stock' || t === 'deepdive') return { tab: 'equity', subTab: 'deepdive' };
  if (t === 'macro') return { tab: 'macro', subTab: 'screener' };
  if (t === 'sizing') return { tab: 'sizing', subTab: 'screener' };
  return { tab: getSmartEtDefaultTab(), subTab: 'screener' };
};

export const App: React.FC = () => {
  const { t, language } = useLanguage();

  const initialNav = typeof window !== 'undefined'
    ? (() => {
        const params = new URLSearchParams(window.location.search);
        return resolveTabAndSubTab(params.get('tab'), params.get('subtab'));
      })()
    : { tab: 'toobusy' as WorkspaceTab, subTab: 'screener' as const };

  const [activeTab, setActiveTab] = useState<WorkspaceTab>(initialNav.tab);
  const [equitySubTab, setEquitySubTab] = useState<'screener' | 'deepdive'>(initialNav.subTab);
  const [activeQuantStrategy, setActiveQuantStrategy] = useState<QuantStrategyProfile>(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      const sParam = (params.get('strategy') || '').toUpperCase().trim();
      if (sParam === 'PRISM_SHIELD_2X' || sParam === 'TOO_BUSY_3X_GROWTH' || sParam === 'CORE_1X_DEFENSIVE' || sParam === 'MULTI_ASSET_1X_CONSERVATIVE') {
        return sParam;
      }
      try {
        const saved = (window.localStorage.getItem(QUANT_STRATEGY_STORAGE_KEY) || '').toUpperCase().trim();
        if (saved === 'PRISM_SHIELD_2X' || saved === 'TOO_BUSY_3X_GROWTH' || saved === 'CORE_1X_DEFENSIVE' || saved === 'MULTI_ASSET_1X_CONSERVATIVE') {
          return saved;
        }
      } catch {
        // ignore storage restrictions
      }
    }
    return 'PRISM_SHIELD_2X';
  });
  const lastResearchTabRef = useRef<ResearchTab>(initialNav.tab === 'sizing' ? 'toobusy' : initialNav.tab);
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

  const [macroCountry, setMacroCountry] = useState<'US' | 'CA'>(() => {
    if (typeof window !== 'undefined') {
      const saved = window.localStorage.getItem('prism_market_pref_v1');
      if (saved === 'CA' || saved === 'US') return saved;
    }
    return 'US';
  });

  useEffect(() => {
    try {
      window.localStorage.setItem('prism_market_pref_v1', macroCountry);
    } catch {
      // ignore
    }
  }, [macroCountry]);

  const handleChangeQuantStrategy = (next: QuantStrategyProfile) => {
    setActiveQuantStrategy(next);
    updatePushAlertStrategyApi(next).catch(() => {});
  };
  const [dashboardData, setDashboardData] = useState<MacroDashboardResponse | null>(null);
  const [loadingDashboard, setLoadingDashboard] = useState<boolean>(false);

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
  const lastDashboardCacheKeyRef = useRef<string>('');

  const loadDashboard = useCallback(async (targetCountry: 'US' | 'CA' = macroCountry, forceRefresh: boolean = false) => {
    const cacheKey = `${language}:${targetCountry}`;
    if (!forceRefresh && lastDashboardCacheKeyRef.current === cacheKey) {
      return;
    }
    if (dashboardAbortControllerRef.current) {
      dashboardAbortControllerRef.current.abort();
    }
    const controller = new AbortController();
    dashboardAbortControllerRef.current = controller;

    setLoadingDashboard(true);
    try {
      const data = await fetchMacroDashboard(language, forceRefresh, targetCountry, controller.signal);
      setDashboardData(data);
      lastDashboardCacheKeyRef.current = cacheKey;
    } catch (err: any) {
      if (err.name === 'AbortError') return;
      console.error("Dashboard fetch error:", err);
    } finally {
      if (dashboardAbortControllerRef.current === controller) {
        setLoadingDashboard(false);
      }
    }
  }, [language, macroCountry]);

  useEffect(() => {
    fetchWatchlistSymbols();
  }, []);

  useEffect(() => {
    if (activeTab === 'equity' && equitySubTab !== 'deepdive') {
      loadDashboard(macroCountry);
    }
  }, [activeTab, equitySubTab, macroCountry, loadDashboard]);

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
      setEquitySubTab('deepdive');
      setActiveTab('equity');
    }
  };

  const handleSelectRecommendedStock = (sym: string) => {
    setTicker(sym);
    setSearchInput(sym);
    setEquitySubTab('deepdive');
    setActiveTab('equity');
  };

  useEffect(() => {
    if (activeTab === 'equity' && equitySubTab === 'deepdive') {
      loadStock(ticker);
    }
  }, [activeTab, equitySubTab, language, ticker]);

  useEffect(() => {
    if (activeTab !== 'portfolio' && activeTab !== 'sizing') {
      lastResearchTabRef.current = activeTab;
    }
    if (typeof window !== 'undefined') {
      const url = new URL(window.location.href);
      url.searchParams.set('tab', activeTab);
      if (activeTab === 'equity') {
        url.searchParams.set('subtab', equitySubTab);
        if (equitySubTab === 'deepdive') url.searchParams.set('ticker', ticker);
      } else {
        url.searchParams.delete('subtab');
      }
      if (activeTab === 'sizing') url.searchParams.set('ticker', sizingTicker);
      url.searchParams.set('strategy', activeQuantStrategy);
      window.history.replaceState({}, '', url.toString());
    }
    try {
      window.localStorage.setItem(QUANT_STRATEGY_STORAGE_KEY, activeQuantStrategy);
    } catch {
      // ignore storage quota
    }
  }, [activeTab, equitySubTab, ticker, sizingTicker, activeQuantStrategy]);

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
        setIsSoulCheckOpen(false);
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
              <NotificationCenter onSelectTicker={handleSelectRecommendedStock} onOpenPreMarket={() => setActiveTab('premarket')} onWatchlistChange={fetchWatchlistSymbols} />
              <LanguageSelector />
              <ThemeToggle />
            </div>
          </div>

          {/* 5-Tab Quant-First Navigation Bar (Pre-Market -> EOD Kanban -> Portfolio -> Equity Lab -> Macro Regime) */}
          <nav
            aria-label="Primary Workstation Sections"
            className="flex items-center gap-4 md:gap-6 overflow-x-auto border-b-2 border-border-ink pt-1"
          >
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

            <button
              onClick={() => setActiveTab('portfolio')}
              aria-current={activeTab === 'portfolio' ? 'page' : undefined}
              className={`py-2.5 text-xs md:text-sm whitespace-nowrap transition-colors cursor-pointer border-b-2 -mb-[2px] flex items-center gap-1.5 ${
                activeTab === 'portfolio'
                  ? 'border-brand text-content-primary font-medium'
                  : 'border-transparent text-content-muted hover:text-content-primary'
              }`}
            >
              <Briefcase className="w-3.5 h-3.5 opacity-80" />
              <span>{t.tabPortfolioLedger}</span>
              {watchlistSymbols.size > 0 && (
                <span className="px-1.5 py-0.5 bg-surface-subtle border border-border-subtle text-xs font-mono font-semibold text-content-primary rounded-[4px] leading-none">
                  {watchlistSymbols.size}
                </span>
              )}
            </button>

            <button
              onClick={() => setActiveTab('equity')}
              aria-current={activeTab === 'equity' ? 'page' : undefined}
              className={`py-2.5 text-xs md:text-sm whitespace-nowrap transition-colors cursor-pointer border-b-2 -mb-[2px] flex items-center gap-1.5 ${
                activeTab === 'equity'
                  ? 'border-brand text-content-primary font-medium'
                  : 'border-transparent text-content-muted hover:text-content-primary'
              }`}
            >
              <LineChart className="w-3.5 h-3.5 opacity-80" />
              <span>{t.tabEquityLab}</span>
              <span className="text-xs font-mono text-brand">${ticker}</span>
            </button>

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
              <span>{t.tabMacroRegime}</span>
            </button>
          </nav>
        </header>

        {/* TAB 1: PRE-MARKET KANBAN (09:20 EST BRIEFING) */}
        {activeTab === 'premarket' && (
          <Suspense fallback={<div className="prism-card p-8 text-center text-sm text-content-muted">Loading Pre-Market Kanban...</div>}>
            <PreMarketView
              activeStrategy={activeQuantStrategy}
              onChangeStrategy={handleChangeQuantStrategy}
              onSelectTicker={handleSelectRecommendedStock}
              onOpenWatchlist={() => setActiveTab('portfolio')}
              onOpenEodKanban={() => setActiveTab('toobusy')}
              onOpenDiscord={() => setIsDiscordModalOpen(true)}
            />
          </Suspense>
        )}

        {/* TAB 2: EOD KANBAN — STANDALONE 10-MINUTE EOD SYSTEMATIC INDEX TOOL */}
        {activeTab === 'toobusy' && (
          <Suspense fallback={<div className="prism-card p-8 text-center text-sm text-content-muted">Loading EOD Kanban 10-Min Engine...</div>}>
            <TooBusyView
              activeStrategy={activeQuantStrategy}
              onChangeStrategy={setActiveQuantStrategy}
            />
          </Suspense>
        )}

        {/* TAB 3: PORTFOLIO & LEDGER (3-BUCKET LEDGER + LAZY CATALYST STRIP) */}
        {activeTab === 'portfolio' && (
          <Suspense fallback={<div className="prism-card p-8 text-center text-sm text-content-muted">Loading Portfolio &amp; Ledger...</div>}>
            <WatchlistAlertsView
              activeStrategy={activeQuantStrategy}
              onSelectStock={handleSelectRecommendedStock}
              onOpenSizing={(sym) => handleOpenSizingForTicker(sym)}
              onOpenDiscord={() => setIsDiscordModalOpen(true)}
              onOpenValuationSettings={() => setIsValuationSettingsOpen(true)}
              onBackToResearch={() => setActiveTab(lastResearchTabRef.current)}
              onWatchlistChange={fetchWatchlistSymbols}
            />
          </Suspense>
        )}

        {/* TAB 4: CONSOLIDATED EQUITY LAB (SNIPER SCREENER + STOCK DEEP-DIVE) */}
        {activeTab === 'equity' && (
          <Suspense fallback={<div className="prism-card p-8 text-center text-sm text-content-muted">Loading Equity Lab...</div>}>
            <EquityLabView
              subTab={equitySubTab}
              onChangeSubTab={setEquitySubTab}
              recommendations={dashboardData?.recommendations}
              loadingRecommendations={loadingDashboard}
              cycleStage={dashboardData?.macro_assessment?.cycle_stage}
              selectedCountry={macroCountry}
              onSelectCountry={(c) => setMacroCountry(c)}
              onRefreshRecommendations={async (category, offset) => {
                const res = await refreshRecommendationsApi(category, offset, language, macroCountry);
                setDashboardData((prev) => {
                  if (!prev || !prev.recommendations) return prev;
                  const updatedRecs = { ...prev.recommendations };
                  if (category === 'SECTOR') updatedRecs.sector_overweight_stocks = res.stocks || res.sector_overweight_stocks;
                  else if (category === 'OVERALL') updatedRecs.overall_recommended_stocks = res.stocks || res.overall_recommended_stocks;
                  else if (category === 'GOLD') updatedRecs.gold_nugget_stocks = res.stocks || res.gold_nugget_stocks;
                  return { ...prev, recommendations: updatedRecs };
                });
              }}
              watchlistSymbols={watchlistSymbols}
              onToggleWatchlist={toggleWatchlist}
              ticker={ticker}
              searchInput={searchInput}
              onSearchInputChange={setSearchInput}
              onSubmitSearch={handleSearch}
              onSelectStock={handleSelectRecommendedStock}
              stockData={stockData}
              loadingStock={loadingStock}
              stockBucketMap={stockBucketMap}
              onRefreshStock={loadStock}
              onWatchlistChange={fetchWatchlistSymbols}
              onOpenSizing={(sym) => handleOpenSizingForTicker(sym)}
              onOpenExportMemo={() => setIsExportMemoModalOpen(true)}
              onOpenSoulCheck={() => setIsSoulCheckOpen(true)}
              onOpenMacroRegime={() => setActiveTab('macro')}
            />
          </Suspense>
        )}

        {/* TAB 5: MACRO REGIME (SIMPLIFIED 1-SCREEN CROSS-ASSET & LEVERAGE DRAG RADAR) */}
        {activeTab === 'macro' && (
          <Suspense fallback={<div className="prism-card p-8 text-center text-sm text-content-muted">Loading Macro Regime Radar...</div>}>
            <MacroDashboard />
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

        {/* Conditionally Mounted Suspended Lazy Modals & Drawers */}
        <Suspense fallback={null}>
          {isNavDrawerOpen && (
            <NavigationDrawer
              isOpen={isNavDrawerOpen}
              onClose={() => setIsNavDrawerOpen(false)}
              onOpenWatchlist={() => setActiveTab('portfolio')}
              onOpenCalculator={() => handleOpenSizingForTicker(ticker)}
              onOpenDiscord={() => setIsDiscordModalOpen(true)}
              onOpenValuationSettings={() => setIsValuationSettingsOpen(true)}
              activeTab={activeTab}
              watchlistCount={watchlistSymbols.size}
            />
          )}

          {isCommandPaletteOpen && (
            <CommandPalette
              isOpen={isCommandPaletteOpen}
              onClose={() => setIsCommandPaletteOpen(false)}
              onOpenWatchlist={() => setActiveTab('portfolio')}
              onSelectTicker={(sym) => {
                setTicker(sym);
                setSearchInput(sym);
                setEquitySubTab('deepdive');
                setActiveTab('equity');
              }}
            />
          )}

          {isDiscordModalOpen && (
            <DiscordAlertSettingsModal
              isOpen={isDiscordModalOpen}
              onClose={() => setIsDiscordModalOpen(false)}
              activeStrategy={activeQuantStrategy}
              onConfigSaved={() => {
                fetchPushAlertConfig()
                  .then((cfg) => {
                    const prof = cfg?.active_strategy_profile;
                    if (prof === 'PRISM_SHIELD_2X' || prof === 'TOO_BUSY_3X_GROWTH' || prof === 'CORE_1X_DEFENSIVE' || prof === 'MULTI_ASSET_1X_CONSERVATIVE') {
                      setActiveQuantStrategy(prof);
                    }
                  })
                  .catch(() => {});
              }}
            />
          )}

          {isValuationSettingsOpen && (
            <ValuationSettingsModal
              isOpen={isValuationSettingsOpen}
              onClose={() => setIsValuationSettingsOpen(false)}
              onSettingsSaved={() => {
                if (activeTab === 'equity' && equitySubTab === 'deepdive' && ticker) {
                  loadStock(ticker);
                } else if (activeTab === 'equity') {
                  loadDashboard(macroCountry, true);
                }
              }}
            />
          )}

          {isExportMemoModalOpen && stockData && (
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

          {isSoulCheckOpen && (
            <PreTradeSoulCheckModal
              isOpen={isSoulCheckOpen}
              onClose={() => setIsSoulCheckOpen(false)}
              symbol={stockData?.stock?.symbol || ticker}
              currentPrice={stockData?.stock?.current_price}
            />
          )}
        </Suspense>
      </div>
    </div>
  );
};

export default App;
