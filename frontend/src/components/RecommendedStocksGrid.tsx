import React, { useState, useEffect, useMemo } from 'react';
import { StockRecommendation, CategorizedRecommendationsPayload, StockPickScorecardResponse } from '../types';
import {
  fetchStockPickScorecardApi,
  captureStockPickScorecardApi,
  scoreStockPickScorecardApi,
} from '../api/client';
import { BilingualHoverCard } from './BilingualHoverCard';
import { useLanguage } from '../context/LanguageContext';
import { Sparkles, Award, Coins, Compass, Star, ChevronLeft, ChevronRight, RefreshCw, ArrowLeft, Filter, ShieldCheck, TrendingUp } from 'lucide-react';
import { formatStatusTag } from '../utils/formatters';

interface RecommendedStocksGridProps {
  recommendations: CategorizedRecommendationsPayload | StockRecommendation[];
  onSelectStock: (symbol: string) => void;
  watchlistSymbols?: Set<string>;
  onToggleWatchlist?: (symbol: string, companyName: string, targetPrice?: number) => void;
  onRefreshRecommendations?: (category: 'SECTOR' | 'OVERALL' | 'GOLD', offset: number) => Promise<void> | void;
  cycleStage?: string;
  onBackToMacro?: () => void;
  selectedCountry?: 'US' | 'CA';
  onSelectCountry?: (country: 'US' | 'CA') => void;
  defaultZoneFilter?: string;
}

export const RecommendedStocksGrid: React.FC<RecommendedStocksGridProps> = ({
  recommendations,
  onSelectStock,
  watchlistSymbols = new Set(),
  onToggleWatchlist,
  onRefreshRecommendations,
  cycleStage,
  onBackToMacro,
  selectedCountry,
  onSelectCountry,
  defaultZoneFilter = 'ALL',
}) => {
  const { t, language } = useLanguage();
  const [activeCategory, setActiveCategory] = useState<'SECTOR' | 'OVERALL' | 'GOLD'>('SECTOR');
  const [activeZoneFilter, setActiveZoneFilter] = useState<string>(defaultZoneFilter);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [onlyTrueDiversifiers, setOnlyTrueDiversifiers] = useState<boolean>(false);
  const [scorecard, setScorecard] = useState<StockPickScorecardResponse | null>(null);
  const [showScorecardPanel, setShowScorecardPanel] = useState<boolean>(false);
  const [busyScorecard, setBusyScorecard] = useState<boolean>(false);

  const activeCountry: 'US' | 'CA' = selectedCountry || (
    recommendations && !Array.isArray(recommendations) && recommendations.country === 'CA' ? 'CA' : 'US'
  );

  // Extract categorization pools with fallbacks
  let sectorStocks: StockRecommendation[] = [];
  let overallStocks: StockRecommendation[] = [];
  let goldNuggetStocks: StockRecommendation[] = [];

  if (Array.isArray(recommendations)) {
    overallStocks = recommendations;
    sectorStocks = recommendations.slice(0, 32);
    goldNuggetStocks = recommendations.slice(0, 32);
  } else if (recommendations) {
    sectorStocks = recommendations.sector_overweight_stocks || [];
    overallStocks = recommendations.overall_recommended_stocks || recommendations.recommended_stocks || [];
    goldNuggetStocks = recommendations.gold_nugget_stocks || [];
  }

  const getActivePool = () => {
    if (activeCategory === 'SECTOR') return sectorStocks.length > 0 ? sectorStocks : overallStocks;
    if (activeCategory === 'GOLD') return goldNuggetStocks.length > 0 ? goldNuggetStocks : overallStocks;
    return overallStocks;
  };

  const activePool = getActivePool();
  const isTrueDiversifier = (r: StockRecommendation): boolean =>
    r.diversifier_tag === 'TRUE_DIVERSIFIER' ||
    (typeof r.ndx_correlation_1y === 'number' && r.ndx_correlation_1y < 0.55);
  const trueDiversifierCount = useMemo(
    () => activePool.filter(isTrueDiversifier).length,
    [activePool]
  );

  // Batting zone & action status counts for active pool
  const zoneCounts = useMemo(() => {
    const counts: Record<string, number> = {
      ALL: activePool.length,
      SNIPER: 0,
      IN_BUY_ZONE: 0,
      LEFT_SIDE_WATCH: 0,
      PULLBACK_WATCH: 0,
      GROWTH_PREMIUM: 0,
      OVEREXTENDED: 0,
      RIGHT_SIDE: 0,
      LEFT_SIDE: 0,
    };
    activePool.forEach((r) => {
      if (r.action_status === 'IN_BUY_ZONE' || r.batting_zone === 'RIGHT_SIDE') counts.SNIPER += 1;
      if (r.batting_zone === 'RIGHT_SIDE') counts.RIGHT_SIDE += 1;
      if (r.batting_zone === 'LEFT_SIDE') counts.LEFT_SIDE += 1;
      const status = r.action_status;
      if (status) {
        counts[status] = (counts[status] || 0) + 1;
      }
    });
    return counts;
  }, [activePool]);

  // Standard filter options list (order: ALL, specific action statuses, then high-level zones)
  const filterOptions = useMemo(() => {
    const list: { key: string; label: string; count: number }[] = [
      {
        key: 'SNIPER',
        label: language === 'zh' ? '买点 + 右侧狙击' : 'Sniper (Buy Zone + Right Side)',
        count: zoneCounts.SNIPER || 0,
      },
      {
        key: 'ALL',
        label: language === 'zh' ? '全部' : 'All',
        count: zoneCounts.ALL,
      },
      {
        key: 'IN_BUY_ZONE',
        label: language === 'zh' ? '买入区间' : 'IN BUY ZONE',
        count: zoneCounts.IN_BUY_ZONE || 0,
      },
      {
        key: 'LEFT_SIDE_WATCH',
        label: language === 'zh' ? '左侧观察' : 'LEFT SIDE WATCH',
        count: zoneCounts.LEFT_SIDE_WATCH || 0,
      },
      {
        key: 'PULLBACK_WATCH',
        label: language === 'zh' ? '回调观察' : 'PULLBACK WATCH',
        count: zoneCounts.PULLBACK_WATCH || 0,
      },
      {
        key: 'GROWTH_PREMIUM',
        label: language === 'zh' ? '成长溢价' : 'GROWTH PREMIUM',
        count: zoneCounts.GROWTH_PREMIUM || 0,
      },
      {
        key: 'OVEREXTENDED',
        label: language === 'zh' ? '估值偏高' : 'OVEREXTENDED',
        count: zoneCounts.OVEREXTENDED || 0,
      },
      {
        key: 'RIGHT_SIDE',
        label: language === 'zh' ? '🎯 右侧击球区' : '🎯 Right Side',
        count: zoneCounts.RIGHT_SIDE || 0,
      },
      {
        key: 'LEFT_SIDE',
        label: language === 'zh' ? '👀 左侧区域' : '👀 Left Side',
        count: zoneCounts.LEFT_SIDE || 0,
      },
    ];

    return list.filter((opt) => opt.key === 'ALL' || opt.count > 0);
  }, [zoneCounts, language]);

  // Load Equity Lab Forward-Return Scorecard for active jurisdiction
  useEffect(() => {
    const ctrl = new AbortController();
    fetchStockPickScorecardApi(activeCountry, false, ctrl.signal)
      .then((res) => setScorecard(res))
      .catch(() => {});
    return () => ctrl.abort();
  }, [activeCountry]);

  // Reset to page 1 when switching market, category, diversifier mode, or filter
  useEffect(() => {
    setCurrentPage(1);
  }, [activeCountry, activeCategory, activeZoneFilter, onlyTrueDiversifiers]);

  // Reset filter when switching category or country if current filter has 0 items
  useEffect(() => {
    if (activeZoneFilter !== 'ALL' && (zoneCounts[activeZoneFilter] || 0) === 0) {
      setActiveZoneFilter('ALL');
    }
  }, [activeCategory, activeCountry, zoneCounts, activeZoneFilter]);

  const filteredPool = useMemo(() => {
    const base = onlyTrueDiversifiers ? activePool.filter(isTrueDiversifier) : activePool;
    if (activeZoneFilter === 'ALL') return base;
    if (activeZoneFilter === 'SNIPER') {
      const exact = base.filter(
        (r) => r.action_status === 'IN_BUY_ZONE' && r.batting_zone === 'RIGHT_SIDE'
      );
      return exact.length > 0
        ? exact
        : base.filter((r) => r.action_status === 'IN_BUY_ZONE' || r.batting_zone === 'RIGHT_SIDE');
    }
    if (activeZoneFilter === 'RIGHT_SIDE') {
      return base.filter((r) => r.batting_zone === 'RIGHT_SIDE');
    }
    if (activeZoneFilter === 'LEFT_SIDE') {
      return base.filter((r) => r.batting_zone === 'LEFT_SIDE');
    }
    return base.filter((r) => r.action_status === activeZoneFilter);
  }, [activePool, activeZoneFilter, onlyTrueDiversifiers]);

  // Page size is 16 stocks (2x8 grid layout)
  const PAGE_SIZE = 16;
  const totalPages = Math.max(1, Math.ceil(filteredPool.length / PAGE_SIZE));
  const safePage = Math.min(Math.max(1, currentPage), totalPages);
  const startIndex = (safePage - 1) * PAGE_SIZE;
  const currentDisplayPool = filteredPool.slice(startIndex, startIndex + PAGE_SIZE);

  // PL-723.3: Periodic real-time price & DCF polling every 60 seconds
  useEffect(() => {
    const timer = setInterval(() => {
      if (!isRefreshing && onRefreshRecommendations) {
        onRefreshRecommendations(activeCategory, startIndex);
      }
    }, 60000);
    return () => clearInterval(timer);
  }, [activeCategory, startIndex, isRefreshing, onRefreshRecommendations]);

  const handleRefresh = async () => {
    setIsRefreshing(true);
    try {
      if (onRefreshRecommendations) {
        await onRefreshRecommendations(activeCategory, startIndex);
      }
    } catch (e) {
      console.warn("Failed to refresh recommendations:", e);
    } finally {
      setTimeout(() => setIsRefreshing(false), 300);
    }
  };

  const handleCaptureAndScorePicks = async () => {
    setBusyScorecard(true);
    try {
      await captureStockPickScorecardApi(activeCountry);
      const scored = await scoreStockPickScorecardApi(activeCountry);
      if (scored?.scorecard) {
        setScorecard(scored.scorecard);
      }
      setShowScorecardPanel(true);
    } catch (e) {
      console.warn('Failed to capture/score stock picks:', e);
    } finally {
      setBusyScorecard(false);
    }
  };

  // Helper to format ideal buy zone without any clipping/truncation
  const formatBuyZone = (rec: StockRecommendation): string => {
    if (
      typeof rec.key_metrics?.ideal_buy_range_min === 'number' &&
      typeof rec.key_metrics?.ideal_buy_range_max === 'number'
    ) {
      return `$${rec.key_metrics.ideal_buy_range_min.toFixed(2)} - $${rec.key_metrics.ideal_buy_range_max.toFixed(2)}`;
    }
    if (rec.key_metrics?.ideal_buy_range) {
      const cleaned = rec.key_metrics.ideal_buy_range.replace(/\s*(USD|CAD)\s*/gi, '').trim();
      return cleaned.startsWith('$') ? cleaned : `$${cleaned}`;
    }
    if (typeof rec.key_metrics?.dcf_fair_value === 'number') {
      const lower = (rec.key_metrics.dcf_fair_value * 0.8).toFixed(2);
      const upper = rec.key_metrics.dcf_fair_value.toFixed(2);
      return `$${lower} - $${upper}`;
    }
    return 'N/A';
  };

  return (
    <div className="space-y-6 mb-8">
      {/* Section Header */}
      <div className="space-y-4">
        {/* Row 1: Back Navigation, Title, Subtitle, Segmented Market Switcher & Page Status */}
        <div className="prism-section-head flex flex-col md:flex-row items-start md:items-center justify-between gap-3">
          <div className="flex items-center gap-3 flex-wrap">
            {onBackToMacro && (
              <button
                onClick={onBackToMacro}
                className="h-8 px-3 bg-surface hover:bg-surface-subtle border border-border-subtle hover:border-brand text-content-secondary hover:text-brand rounded text-xs font-medium transition-colors inline-flex items-center gap-1.5 cursor-pointer group shrink-0"
                title={t.backToMacro}
              >
                <ArrowLeft className="w-3.5 h-3.5 group-hover:-translate-x-0.5 transition-transform text-brand" />
                <span>{t.backToMacro}</span>
              </button>
            )}
            <div>
              <div className="flex items-center gap-2 mb-0.5 flex-wrap">
                <Sparkles className="w-4 h-4 text-brand shrink-0" />
                <h2 className="text-xl md:text-2xl font-semibold text-content-primary">
                  {t.recsTitle}
                </h2>
                {cycleStage && (
                  <span className="prism-badge-positive text-xs ml-1">
                    {cycleStage}
                  </span>
                )}
              </div>
              <p className="text-xs md:text-sm text-content-secondary">
                {t.recsSubtitle}
              </p>
            </div>
          </div>

          {/* Right side: Segmented Market Switcher & Pool Count */}
          <div className="flex flex-wrap items-center gap-2.5 self-start md:self-auto">
            {/* Segmented Market Switcher: US Market (32 Pool) vs CA Market (32 Pool) */}
            <div 
              className="flex items-center p-1 bg-surface-subtle border border-border-subtle rounded text-xs"
              role="group"
              aria-label="Market Jurisdiction Selector"
            >
              <button
                type="button"
                onClick={() => {
                  if (onSelectCountry) onSelectCountry('US');
                  setCurrentPage(1);
                }}
                className={`px-3 py-1.5 rounded text-xs font-medium transition-colors cursor-pointer flex items-center gap-1.5 ${
                  activeCountry === 'US'
                    ? 'bg-brand text-white'
                    : 'text-content-secondary hover:text-content-primary hover:bg-surface'
                }`}
              >
                <span className="font-mono">US</span>
                <span>{language === 'zh' ? '美股市场 (32只池)' : 'US Market (32 Pool)'}</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  if (onSelectCountry) onSelectCountry('CA');
                  setCurrentPage(1);
                }}
                className={`px-3 py-1.5 rounded text-xs font-medium transition-colors cursor-pointer flex items-center gap-1.5 ${
                  activeCountry === 'CA'
                    ? 'bg-brand text-white'
                    : 'text-content-secondary hover:text-content-primary hover:bg-surface'
                }`}
              >
                <span className="font-mono">CA</span>
                <span>{language === 'zh' ? '加股市场 (32只池)' : 'CA Market (32 Pool)'}</span>
              </button>
            </div>

            <span className="text-xs font-mono text-content-muted font-medium bg-surface-subtle px-3 py-1.5 rounded border border-border-subtle whitespace-nowrap">
              {totalPages > 1
                ? (language === 'zh'
                    ? `第 ${safePage} / ${totalPages} 页 (共 ${filteredPool.length} 标的)`
                    : `Page ${safePage} of ${totalPages} (${filteredPool.length} Pool)`)
                : (language === 'zh'
                    ? `全部 ${filteredPool.length} 标的 (单页全览)`
                    : `All ${filteredPool.length} Pool (Single Page)`)}
            </span>
          </div>
        </div>

        {/* Row 2: Single-Accent Editorial Category Ledger Tabs */}
        <div 
          className="flex items-center gap-6 border-b border-border-subtle overflow-x-auto"
          role="tablist"
          aria-label="Stock Recommendation Categories"
        >
          {/* 1. Sector Champions */}
          <button
            role="tab"
            aria-selected={activeCategory === 'SECTOR'}
            aria-controls="recommended-stocks-grid-panel"
            id="tab-category-sector"
            onClick={() => setActiveCategory('SECTOR')}
            className={`px-1 py-2.5 text-xs md:text-sm whitespace-nowrap transition-colors cursor-pointer border-b-2 -mb-[1px] flex items-center gap-2 ${
              activeCategory === 'SECTOR'
                ? 'border-brand text-content-primary font-semibold'
                : 'border-transparent text-content-muted hover:text-content-primary font-normal'
            }`}
          >
            <Award className={`w-4 h-4 shrink-0 ${activeCategory === 'SECTOR' ? 'text-brand' : ''}`} />
            <span>{t.catSectorChampions}</span>
            <span className={`text-xs font-mono px-1.5 py-0.5 rounded-sm ${
              activeCategory === 'SECTOR' ? 'prism-badge-brand' : 'text-content-muted bg-surface-subtle'
            }`}>
              {sectorStocks.length || 32}
            </span>
          </button>

          {/* 2. Core Market Leaders */}
          <button
            role="tab"
            aria-selected={activeCategory === 'OVERALL'}
            aria-controls="recommended-stocks-grid-panel"
            id="tab-category-overall"
            onClick={() => setActiveCategory('OVERALL')}
            className={`px-1 py-2.5 text-xs md:text-sm whitespace-nowrap transition-colors cursor-pointer border-b-2 -mb-[1px] flex items-center gap-2 ${
              activeCategory === 'OVERALL'
                ? 'border-brand text-content-primary font-semibold'
                : 'border-transparent text-content-muted hover:text-content-primary font-normal'
            }`}
          >
            <Compass className={`w-4 h-4 shrink-0 ${activeCategory === 'OVERALL' ? 'text-brand' : ''}`} />
            <span>{t.catMarketLeaders}</span>
            <span className={`text-xs font-mono px-1.5 py-0.5 rounded-sm ${
              activeCategory === 'OVERALL' ? 'prism-badge-brand' : 'text-content-muted bg-surface-subtle'
            }`}>
              {overallStocks.length || 32}
            </span>
          </button>

          {/* 3. Hidden Gold Nuggets */}
          <button
            role="tab"
            aria-selected={activeCategory === 'GOLD'}
            aria-controls="recommended-stocks-grid-panel"
            id="tab-category-gold"
            onClick={() => setActiveCategory('GOLD')}
            className={`px-1 py-2.5 text-xs md:text-sm whitespace-nowrap transition-colors cursor-pointer border-b-2 -mb-[1px] flex items-center gap-2 ${
              activeCategory === 'GOLD'
                ? 'border-brand text-content-primary font-semibold'
                : 'border-transparent text-content-muted hover:text-content-primary font-normal'
            }`}
          >
            <Coins className={`w-4 h-4 shrink-0 ${activeCategory === 'GOLD' ? 'text-brand' : ''}`} />
            <span>{t.catGoldNuggets}</span>
            <span className={`text-xs font-mono px-1.5 py-0.5 rounded-sm ${
              activeCategory === 'GOLD' ? 'prism-badge-brand' : 'text-content-muted bg-surface-subtle'
            }`}>
              {goldNuggetStocks.length || 32}
            </span>
          </button>
        </div>
      </div>

      {/* Category Strategy Description & Pagination/Refresh Bar */}
      <div className="bg-surface-subtle p-3.5 rounded text-xs text-content-secondary flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 border border-border-subtle">
        <div className="flex items-center gap-2 flex-wrap">
          {activeCategory === 'SECTOR' && (
            <>
              <span className="prism-badge-positive text-xs">{t.catSectorChampions}</span>
              <span className="text-xs text-content-secondary">{t.catSectorDesc}</span>
            </>
          )}
          {activeCategory === 'OVERALL' && (
            <>
              <span className="prism-badge-brand text-xs">{t.catMarketLeaders}</span>
              <span className="text-xs text-content-secondary">{t.catLeaderDesc}</span>
            </>
          )}
          {activeCategory === 'GOLD' && (
            <>
              <span className="prism-badge-warning text-xs">{t.catGoldNuggets}</span>
              <span className="text-xs text-content-secondary">{t.catGoldDesc}</span>
            </>
          )}
        </div>
        
        <div className="flex items-center gap-2 shrink-0 w-full sm:w-auto justify-end flex-wrap">
          {/* 2-page pagination controls for US (hidden when totalPages <= 1, e.g. CA) */}
          {totalPages > 1 && (
            <div className="flex items-center gap-1.5 mr-1" role="navigation" aria-label="Pagination">
              <button
                onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                disabled={safePage <= 1}
                className="h-8 px-2.5 bg-surface border border-border-subtle hover:border-brand rounded text-xs font-medium text-content-secondary hover:text-brand transition-colors inline-flex items-center gap-1 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                aria-label="Previous Page"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">{language === 'zh' ? '上一页' : 'Prev'}</span>
              </button>
              {Array.from({ length: totalPages }, (_, i) => i + 1).map((pageNum) => (
                <button
                  key={pageNum}
                  onClick={() => setCurrentPage(pageNum)}
                  className={`h-8 min-w-[32px] px-2.5 rounded text-xs font-mono font-medium transition-colors cursor-pointer ${
                    safePage === pageNum
                      ? 'bg-brand text-white'
                      : 'bg-surface border border-border-subtle text-content-secondary hover:border-brand hover:text-brand'
                  }`}
                >
                  {pageNum}
                </button>
              ))}
              <button
                onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                disabled={safePage >= totalPages}
                className="h-8 px-2.5 bg-surface border border-border-subtle hover:border-brand rounded text-xs font-medium text-content-secondary hover:text-brand transition-colors inline-flex items-center gap-1 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                aria-label="Next Page"
              >
                <span className="hidden sm:inline">{language === 'zh' ? '下一页' : 'Next'}</span>
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          <button
            onClick={handleRefresh}
            disabled={isRefreshing}
            className="h-8 px-3.5 bg-surface border border-border-subtle hover:border-brand rounded text-xs font-medium text-brand transition-colors inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            title={t.refreshRecommendations}
            aria-label={t.refreshRecommendations}
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isRefreshing ? 'animate-spin' : ''}`} />
            <span>
              {isRefreshing
                ? t.refreshingPicks
                : (language === 'zh' ? '刷新推荐排序' : 'Refresh Ranking')}
            </span>
          </button>
        </div>
      </div>

      {/* Quick Filter: Batting Zone & Action Status Selector */}
      <div 
        className="flex items-center gap-2 p-2.5 bg-surface border border-border-subtle rounded overflow-x-auto scrollbar-none"
        role="group"
        aria-label="Batting Zone Quick Filters"
      >
        <div className="flex items-center gap-1.5 text-xs font-medium text-content-muted px-2 shrink-0">
          <Filter className="w-3.5 h-3.5 text-brand" />
          <span>{language === 'zh' ? '击球区筛选:' : 'Filter Batting Zone:'}</span>
        </div>

        <div className="flex items-center gap-1.5 flex-nowrap overflow-x-auto">
          {filterOptions.map((opt) => {
            const isActive = activeZoneFilter === opt.key;
            return (
              <button
                key={opt.key}
                type="button"
                onClick={() => setActiveZoneFilter(opt.key)}
                className={`h-7 px-3 rounded text-xs font-medium transition-colors cursor-pointer whitespace-nowrap inline-flex items-center gap-1.5 shrink-0 ${
                  isActive
                    ? 'bg-brand text-white'
                    : 'bg-surface-subtle border border-border-subtle text-content-secondary hover:text-content-primary hover:bg-surface'
                }`}
              >
                <span>{opt.label}</span>
                <span className={`text-xs font-mono px-1.5 rounded-sm ${
                  isActive ? 'bg-white/20 text-white' : 'bg-surface border border-border-subtle text-content-muted'
                }`}>
                  {opt.count}
                </span>
              </button>
            );
          })}
        </div>

        <button
          type="button"
          onClick={() => setOnlyTrueDiversifiers((v) => !v)}
          className={`h-7 px-3 rounded text-xs font-medium transition-colors cursor-pointer whitespace-nowrap inline-flex items-center gap-1.5 shrink-0 ml-auto border ${
            onlyTrueDiversifiers
              ? 'bg-positive text-white border-positive'
              : 'bg-surface-subtle border-border-subtle text-content-primary hover:border-brand'
          }`}
          title={
            language === 'zh'
              ? '仅显示 1 年日收益与 ^NDX 相关性 < 0.55 的真分散低相关股票'
              : 'Filter strictly for 1Y ^NDX correlation < 0.55 true diversifiers'
          }
        >
          <ShieldCheck className="w-3.5 h-3.5" />
          <span>{language === 'zh' ? '真分散低相关 (<0.55)' : 'True Diversifiers Only'}</span>
          <span className="font-mono text-xs px-1.5 rounded-sm bg-surface text-content-primary border border-border-subtle">
            {trueDiversifierCount}
          </span>
        </button>
      </div>

      {/* Collapsible 30D / 90D / 180D Forward-Return Alpha Scorecard vs QQQ & SPY */}
      <div className="rounded border border-border-subtle bg-surface-subtle overflow-hidden">
        <div className="px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            onClick={() => setShowScorecardPanel((v) => !v)}
            className="flex items-center gap-2 text-xs font-semibold text-content-primary hover:text-brand cursor-pointer transition-colors"
          >
            <TrendingUp className="w-3.5 h-3.5 text-brand" />
            <BilingualHoverCard termKey="Sniper_Capture_Logic">
              <span>
                {language === 'zh'
                  ? '买点快照远期表现计分板 (30D / 90D / 180D 跑赢 QQQ & SPY)'
                  : 'Sniper Pick Forward-Return Alpha Scorecard (30D / 90D / 180D vs QQQ & SPY)'}
              </span>
            </BilingualHoverCard>
            <span className="prism-badge-neutral font-mono">
              {scorecard?.summary.total_picks ?? 0} {language === 'zh' ? '条快照' : 'Picks'}
            </span>
            <span className="font-mono text-content-muted">
              {showScorecardPanel ? '▲' : '▼'}
            </span>
          </button>

          <button
            type="button"
            onClick={handleCaptureAndScorePicks}
            disabled={busyScorecard}
            className="px-2.5 py-1 rounded bg-surface border border-border-subtle hover:border-brand text-xs font-medium text-content-primary flex items-center gap-1.5 cursor-pointer transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-3 h-3 text-brand ${busyScorecard ? 'animate-spin' : ''}`} />
            <span>{language === 'zh' ? '快照并打分当前买点' : 'Capture & Score Sniper Picks'}</span>
          </button>
        </div>

        {showScorecardPanel && (
          <div className="px-3.5 py-3 border-t border-border-subtle bg-surface space-y-3 text-xs">
            <div className="p-2.5 rounded bg-surface-subtle border border-border-subtle text-content-secondary font-editorial leading-relaxed">
              <strong className="text-content-primary font-semibold">
                {language === 'zh' ? '机制说明: ' : 'How It Works: '}
              </strong>
              {language === 'zh'
                ? '点击右上角「快照并打分当前买点」会锁定今日所有处于 IN_BUY_ZONE + RIGHT_SIDE 的狙击标的与当日 QQQ/SPY 基准价。30D/90D/180D 需满对应自然日后才永久结算，在此之前显示 Pending (已过去天数/目标天数)，并同步提供「实时跟踪 MtM」参考。'
                : 'Capture & Score snapshots today’s IN_BUY_ZONE + RIGHT_SIDE setups with live QQQ/SPY entry prices. Forward columns lock permanently after 30 / 90 / 180 calendar days elapse (showing Pending X/30d until mature), while Live MtM shows mark-to-market tracking immediately.'}
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {(['30d', '90d', '180d'] as const).map((hKey) => {
                const h = scorecard?.summary.horizons[hKey];
                return (
                  <div key={hKey} className="p-3 rounded border border-border-subtle bg-surface-subtle space-y-1">
                    <div className="flex items-center justify-between font-mono text-xs text-content-muted">
                      <span className="font-semibold text-content-primary uppercase">{hKey} HORIZON</span>
                      <span>{h?.scored_count ?? 0} {language === 'zh' ? '已结算' : 'scored'}</span>
                    </div>
                    <div className="flex items-baseline justify-between font-mono">
                      <span className="text-content-secondary">{language === 'zh' ? '平均收益:' : 'Avg Return:'}</span>
                      <span className="font-semibold text-content-primary">
                        {h?.avg_return_pct != null ? `${h.avg_return_pct >= 0 ? '+' : ''}${h.avg_return_pct}%` : '--'}
                      </span>
                    </div>
                    <div className="flex items-baseline justify-between font-mono">
                      <span className="text-content-secondary">{language === 'zh' ? '跑赢 QQQ:' : 'Alpha vs QQQ:'}</span>
                      <span className={h?.avg_alpha_vs_qqq_pct != null && h.avg_alpha_vs_qqq_pct >= 0 ? 'text-positive-text font-semibold' : 'text-content-primary font-semibold'}>
                        {h?.avg_alpha_vs_qqq_pct != null ? `${h.avg_alpha_vs_qqq_pct >= 0 ? '+' : ''}${h.avg_alpha_vs_qqq_pct}%` : '--'}
                      </span>
                    </div>
                    <div className="flex items-baseline justify-between font-mono">
                      <span className="text-content-secondary">{language === 'zh' ? '胜率 (SPY):' : 'Win vs SPY:'}</span>
                      <span className="text-content-primary">
                        {h?.win_rate_vs_spy_pct != null ? `${h.win_rate_vs_spy_pct}%` : '--'}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>

            {scorecard && scorecard.snapshots.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="border-b border-border-subtle text-content-muted uppercase font-mono">
                      <th className="py-1.5 pr-3">{language === 'zh' ? '日期' : 'Date'}</th>
                      <th className="py-1.5 pr-3">{language === 'zh' ? '标的' : 'Symbol'}</th>
                      <th className="py-1.5 pr-3">{language === 'zh' ? '买入价' : 'Entry'}</th>
                      <th className="py-1.5 pr-3">{language === 'zh' ? 'NDX 相关性' : '^NDX ρ'}</th>
                      <th className="py-1.5 pr-3">{language === 'zh' ? '实时 MtM / α' : 'Live MtM'}</th>
                      <th className="py-1.5 pr-3">30D α(QQQ)</th>
                      <th className="py-1.5 pr-3">90D α(QQQ)</th>
                      <th className="py-1.5 pr-3">180D α(QQQ)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {scorecard.snapshots.slice(0, 12).map((snap) => {
                      const dEl = snap.days_elapsed ?? 0;
                      return (
                      <tr key={snap.id} className="border-b border-border-subtle last:border-b-0">
                        <td className="py-1.5 pr-3 font-mono text-content-muted">{snap.pick_date}</td>
                        <td className="py-1.5 pr-3 font-mono font-semibold text-content-primary">{snap.symbol}</td>
                        <td className="py-1.5 pr-3 font-mono">${snap.entry_price.toFixed(2)} {snap.currency}</td>
                        <td className="py-1.5 pr-3 font-mono">
                          {snap.ndx_correlation_1y != null ? snap.ndx_correlation_1y.toFixed(2) : '--'}
                        </td>
                        <td className="py-1.5 pr-3 font-mono">
                          {snap.mtm_return_pct != null
                            ? `${snap.mtm_return_pct >= 0 ? '+' : ''}${snap.mtm_return_pct}%${snap.mtm_alpha_vs_qqq_pct != null ? ` (α ${snap.mtm_alpha_vs_qqq_pct >= 0 ? '+' : ''}${snap.mtm_alpha_vs_qqq_pct}%)` : ''}`
                            : '--'}
                        </td>
                        <td className="py-1.5 pr-3 font-mono">
                          {snap.alpha_vs_qqq_30d_pct != null ? `${snap.alpha_vs_qqq_30d_pct >= 0 ? '+' : ''}${snap.alpha_vs_qqq_30d_pct}%` : `Pending (${Math.min(dEl, 30)}/30d)`}
                        </td>
                        <td className="py-1.5 pr-3 font-mono">
                          {snap.alpha_vs_qqq_90d_pct != null ? `${snap.alpha_vs_qqq_90d_pct >= 0 ? '+' : ''}${snap.alpha_vs_qqq_90d_pct}%` : `Pending (${Math.min(dEl, 90)}/90d)`}
                        </td>
                        <td className="py-1.5 pr-3 font-mono">
                          {snap.alpha_vs_qqq_180d_pct != null ? `${snap.alpha_vs_qqq_180d_pct >= 0 ? '+' : ''}${snap.alpha_vs_qqq_180d_pct}%` : `Pending (${Math.min(dEl, 180)}/180d)`}
                        </td>
                      </tr>
                    );})}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="text-content-muted font-editorial">
                {language === 'zh'
                  ? '尚无已捕获的狙击买点快照。点击右上角「快照并打分当前买点」保存今日 IN_BUY_ZONE + RIGHT_SIDE 信号。'
                  : 'No sniper snapshots logged yet. Click Capture & Score Sniper Picks above to persist today’s IN_BUY_ZONE + RIGHT_SIDE signals.'}
              </div>
            )}
          </div>
        )}
      </div>

      {/* 2-Column x 8-Row (2x8) Wider Stock Cards Grid (Up to 16 Stocks) */}
      <div 
        id="recommended-stocks-grid-panel"
        role="region"
        aria-label="Stock Recommendation Grid"
        className="grid grid-cols-1 lg:grid-cols-2 gap-5"
      >
        {currentDisplayPool.length === 0 ? (
          <div className="prism-card p-12 text-center col-span-full border border-dashed border-border-subtle">
            <Filter className="w-8 h-8 text-content-muted mx-auto mb-2 opacity-60" />
            <h4 className="text-sm font-semibold text-content-primary mb-1">
              {language === 'zh' ? '当前筛选下无匹配标的' : 'No Stocks Match Selected Filter'}
            </h4>
            <p className="text-xs md:text-sm text-content-muted mb-4">
              {language === 'zh'
                ? `在当前板块中未找到处于「${formatStatusTag(activeZoneFilter, language)}」状态的标的。`
                : `No tickers currently in "${formatStatusTag(activeZoneFilter, language)}" status within this category.`}
            </p>
            <button
              type="button"
              onClick={() => setActiveZoneFilter('ALL')}
              className="px-3.5 py-1.5 bg-brand hover:bg-brand-hover text-white rounded text-xs font-medium transition-colors cursor-pointer"
            >
              {language === 'zh' ? '重置为全部标的' : 'Reset to All Stocks'}
            </button>
          </div>
        ) : (
          currentDisplayPool.map((rec) => {
          const isCa = rec.symbol.endsWith('.TO');
          const isStarred = watchlistSymbols.has(rec.symbol.toUpperCase());
          const buyZoneText = formatBuyZone(rec);

          return (
            <div
              key={rec.symbol}
              role="button"
              tabIndex={0}
              aria-label={`Select ${rec.company_name} (${rec.symbol})`}
              onClick={() => onSelectStock(rec.symbol)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onSelectStock(rec.symbol);
                }
              }}
              className="prism-card p-5 sm:p-6 flex flex-col justify-between group/card cursor-pointer hover:border-brand transition-colors"
            >
              <div>
                {/* Header Row: Symbol, Market, Taxonomy Badge & Star Watchlist Toggle */}
                <div className="flex items-center justify-between gap-3 mb-4 pb-3 border-b border-border-subtle">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="prism-badge-brand text-xs font-mono font-semibold">
                      {rec.symbol}
                    </span>
                    <span className="prism-badge-neutral text-xs">
                      {rec.market || (isCa ? 'TSX' : 'US')}
                    </span>
                    {(rec.taxonomy || rec.taxonomy_badge) && (
                      <span className={`text-xs ${
                        (rec.taxonomy?.taxonomy === 'TREE' || rec.taxonomy_badge?.includes('树') || rec.taxonomy_badge?.includes('Tree'))
                          ? 'prism-badge-positive'
                          : (rec.taxonomy?.taxonomy === 'GRAIN' || rec.taxonomy_badge?.includes('粮') || rec.taxonomy_badge?.includes('Grain'))
                          ? 'prism-badge-warning'
                          : 'prism-badge-brand'
                      }`}>
                        {language === 'zh'
                          ? (rec.taxonomy?.badge_zh || rec.taxonomy_badge)
                          : (rec.taxonomy?.badge_en || rec.taxonomy_badge)}
                      </span>
                    )}
                    {rec.macro_alignment_tag && (
                      <span className="hidden sm:inline-block prism-badge-neutral text-xs">
                        {rec.macro_alignment_tag}
                      </span>
                    )}

                    {/* Batting Zone Pill */}
                    {rec.batting_zone && (
                      <span className={`text-xs ${
                        rec.batting_zone === 'RIGHT_SIDE'
                          ? 'prism-badge-positive'
                          : 'prism-badge-neutral'
                      }`}>
                        {rec.batting_zone === 'RIGHT_SIDE'
                          ? (language === 'zh' ? '右侧击球区' : 'Right Side')
                          : (language === 'zh' ? '左侧观察' : 'Left Side')}
                      </span>
                    )}

                    {/* 1-Year ^NDX Diversifier Badge */}
                    {typeof rec.ndx_correlation_1y === 'number' && (
                      <span
                        className={`text-xs font-mono ${
                          rec.diversifier_tag === 'TRUE_DIVERSIFIER' || rec.ndx_correlation_1y < 0.55
                            ? 'prism-badge-positive'
                            : rec.diversifier_tag === 'HIGH_NDX_OVERLAP' || rec.ndx_correlation_1y >= 0.75
                            ? 'prism-badge-brand'
                            : 'prism-badge-neutral'
                        }`}
                      >
                        {language === 'zh'
                          ? `${rec.diversifier_badge_zh || (rec.ndx_correlation_1y < 0.55 ? '真分散低相关' : rec.ndx_correlation_1y >= 0.75 ? '高纳指重叠' : '中相关')} · ρ=${rec.ndx_correlation_1y.toFixed(2)}`
                          : `${rec.diversifier_badge_en || (rec.ndx_correlation_1y < 0.55 ? 'TRUE DIVERSIFIER' : rec.ndx_correlation_1y >= 0.75 ? 'HIGH NDX OVERLAP' : 'MODERATE CORR')} · ρ=${rec.ndx_correlation_1y.toFixed(2)}`}
                      </span>
                    )}

                    {/* Trend Temperature Badge (FREEZE / WARM / FLAT / HOT) */}
                    {rec.trend_temperature && (
                      <span className={`text-xs ${
                        rec.trend_temperature === 'HOT'
                          ? 'prism-badge-brand'
                          : rec.trend_temperature === 'WARM'
                          ? 'prism-badge-warning'
                          : 'prism-badge-neutral'
                      }`}>
                        {rec.trend_temperature}
                      </span>
                    )}
                  </div>

                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      if (onToggleWatchlist) {
                        const targetVal = typeof rec.key_metrics?.ideal_buy_range_max === 'number'
                          ? rec.key_metrics.ideal_buy_range_max
                          : (typeof rec.key_metrics?.dcf_fair_value === 'number' ? rec.key_metrics.dcf_fair_value : undefined);
                        onToggleWatchlist(rec.symbol, rec.company_name, targetVal);
                      }
                    }}
                    className={`h-7 px-3 rounded text-xs font-medium border transition-colors inline-flex items-center gap-1.5 cursor-pointer shrink-0 ${
                      isStarred
                        ? 'bg-warning-bg text-warning-text border-warning-border'
                        : 'bg-surface-subtle text-content-muted border-border-subtle hover:border-brand hover:text-brand'
                    }`}
                    title={isStarred ? t.starred : t.addStar}
                  >
                    <Star className={`w-3.5 h-3.5 ${isStarred ? 'fill-warning text-warning' : 'text-content-muted'}`} />
                    <span>{isStarred ? t.starred : t.addStar}</span>
                  </button>
                </div>

                {/* Company Name, Price & Score Row */}
                <div className="mb-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <h3 className="text-base sm:text-lg font-semibold text-content-primary group-hover/card:text-brand transition-colors line-clamp-1">
                        {rec.company_name}
                      </h3>
                      {rec.action_status && (
                        <div className="flex items-center gap-1.5 mt-1.5 flex-wrap">
                          <span className={`text-xs ${
                            rec.action_status.includes('BUY_ZONE')
                              ? 'prism-badge-positive'
                              : rec.action_status.includes('LEFT_SIDE')
                              ? 'prism-badge-warning'
                              : 'prism-badge-neutral'
                          }`}>
                            {formatStatusTag(rec.action_status, language)}
                          </span>
                          {rec.timing_path && rec.timing_path !== 'N/A' && (
                            <span className="text-xs font-mono text-content-muted">
                              · {formatStatusTag(rec.timing_path, language)}
                            </span>
                          )}
                          {rec.pilot_tranche_size && (
                            <span className="prism-badge-brand text-xs">
                              Pilot {rec.pilot_tranche_size}
                            </span>
                          )}
                        </div>
                      )}
                    </div>
                    <div className="flex items-center gap-2.5 shrink-0">
                      <div className="text-right font-mono">
                        <span className="text-lg sm:text-xl font-semibold text-content-primary">
                          ${rec.current_price}
                        </span>
                        <span className="text-xs text-content-muted ml-1">
                          {rec.currency}
                        </span>
                      </div>
                      <span className="prism-badge-positive text-xs font-semibold">
                        {Math.round(rec.total_recommendation_score * 100)}/100
                      </span>
                    </div>
                  </div>
                </div>

                {/* Macro Rationale Snippet */}
                {rec.why_recommend_rationale && (
                  <p className="mb-4 bg-surface-subtle p-3.5 rounded border border-border-subtle text-xs md:text-sm text-content-secondary line-clamp-2 leading-relaxed">
                    <strong className="font-semibold text-brand mr-1.5">
                      {language === 'zh' ? '选股逻辑：' : 'Thesis:'}
                    </strong>
                    <span>{rec.why_recommend_rationale}</span>
                  </p>
                )}

                {/* Key Metrics Hairline Ledger Rows (divide-y) */}
                <div className="divide-y divide-border-subtle border-t border-border-subtle text-xs mb-3">
                  <div className="py-2 flex items-baseline justify-between gap-2">
                    <span className="text-content-muted font-medium">
                      <BilingualHoverCard termKey="FCF">
                        {t.freeCashFlow}
                      </BilingualHoverCard>
                    </span>
                    <span className="font-mono font-semibold text-positive">
                      {rec.key_metrics?.free_cash_flow || (rec.key_metrics?.free_cash_flow_b ? `$${rec.key_metrics.free_cash_flow_b}B` : 'N/A')}
                    </span>
                  </div>

                  <div className="py-2 flex items-baseline justify-between gap-2">
                    <span className="text-content-muted font-medium">
                      <BilingualHoverCard termKey="PE">
                        {t.peRatio}
                      </BilingualHoverCard>
                    </span>
                    <span className="font-mono font-semibold text-brand">
                      {rec.key_metrics?.pe_ratio ? `${rec.key_metrics.pe_ratio}x` : 'N/A'}
                    </span>
                  </div>

                  <div className="py-2 flex items-baseline justify-between gap-2">
                    <span className="text-content-muted font-medium">
                      <BilingualHoverCard termKey="MoatRating">
                        {t.moatRating}
                      </BilingualHoverCard>
                    </span>
                    <span className="font-mono font-semibold text-content-primary">
                      {rec.key_metrics?.moat_rating || 'STANDARD'}
                    </span>
                  </div>

                  <div className="py-2 flex items-baseline justify-between gap-2">
                    <span className="text-warning-text font-semibold">
                      <BilingualHoverCard termKey="IdealBuyZone">
                        {t.buyZone}
                      </BilingualHoverCard>
                    </span>
                    <span
                      className="font-mono font-semibold text-warning-text whitespace-nowrap"
                      title={buyZoneText}
                    >
                      {buyZoneText}
                    </span>
                  </div>
                </div>
              </div>

              {/* Drill-down Footer Link */}
              <div className="pt-3 border-t border-border-subtle flex items-center justify-between text-xs">
                <span className="text-xs font-medium text-content-muted group-hover/card:text-brand transition-colors flex items-center gap-1.5">
                  <span>{t.drillDownAnalysis}</span>
                  {(rec.dcf_fair_value ?? rec.key_metrics?.dcf_fair_value) && (
                    <span className="text-content-secondary font-mono ml-1">
                      (DCF Fair: ${rec.dcf_fair_value ?? rec.key_metrics?.dcf_fair_value})
                    </span>
                  )}
                </span>
                <span className="text-brand inline-flex items-center gap-1 font-medium group-hover/card:translate-x-0.5 transition-transform">
                  <ChevronRight className="w-4 h-4" />
                </span>
              </div>
            </div>
          );
        })
      )}
      </div>

      {/* Bottom Pagination Bar for US (hidden when totalPages <= 1, e.g. CA) */}
      {totalPages > 1 && (
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pt-4 border-t border-border-subtle">
          <span className="text-xs font-mono text-content-muted">
            {language === 'zh'
              ? `第 ${safePage} / ${totalPages} 页 · 显示第 ${startIndex + 1}-${Math.min(startIndex + PAGE_SIZE, filteredPool.length)} 支标的 (共 ${filteredPool.length} 支)`
              : `Page ${safePage} of ${totalPages} · Showing ${startIndex + 1}-${Math.min(startIndex + PAGE_SIZE, filteredPool.length)} of ${filteredPool.length} Tickers`}
          </span>
          <div className="flex items-center gap-2">
            <button
              onClick={() => {
                setCurrentPage(p => Math.max(1, p - 1));
                window.scrollTo({ top: 0, behavior: 'smooth' });
              }}
              disabled={safePage <= 1}
              className="h-8 px-3 bg-surface border border-border-subtle hover:border-brand rounded text-xs font-medium text-content-secondary hover:text-brand transition-colors inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
              aria-label="Previous Page"
            >
              <ChevronLeft className="w-3.5 h-3.5" />
              <span>{language === 'zh' ? '上一页 (1-16)' : 'Previous (1-16)'}</span>
            </button>
            <button
              onClick={() => {
                setCurrentPage(p => Math.min(totalPages, p + 1));
                window.scrollTo({ top: 0, behavior: 'smooth' });
              }}
              disabled={safePage >= totalPages}
              className="h-8 px-3 bg-surface border border-border-subtle hover:border-brand rounded text-xs font-medium text-content-secondary hover:text-brand transition-colors inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
              aria-label="Next Page"
            >
              <span>{language === 'zh' ? '下一页 (17-32)' : 'Next (17-32)'}</span>
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
