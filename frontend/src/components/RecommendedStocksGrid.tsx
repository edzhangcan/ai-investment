import React, { useState, useEffect, useMemo } from 'react';
import { StockRecommendation, CategorizedRecommendationsPayload, StockPickScorecardResponse } from '../types';
import { SniperScorecardStrip } from './equity/SniperScorecardStrip';
import { StockRecommendationCard } from './equity/StockRecommendationCard';
import {
  fetchStockPickScorecardApi,
  captureStockPickScorecardApi,
  scoreStockPickScorecardApi,
} from '../api/client';
import { useLanguage } from '../context/LanguageContext';
import { ChevronLeft, ChevronRight, Filter } from 'lucide-react';
import { RecommendedFilterBar } from './equity/RecommendedFilterBar';
import { formatStatusTag } from '../utils/formatters';
import { useVisibilityPolling } from '../hooks/useVisibilityPolling';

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
  const { language } = useLanguage();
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

  useVisibilityPolling(
    () => {
      if (!isRefreshing && onRefreshRecommendations) {
        onRefreshRecommendations(activeCategory, startIndex);
      }
    },
    60000,
    { enabled: Boolean(onRefreshRecommendations), onResumeCooldownMs: 30000 }
  );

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
      <RecommendedFilterBar
        cycleStage={cycleStage}
        activeCountry={activeCountry}
        onSelectCountry={onSelectCountry}
        onBackToMacro={onBackToMacro}
        activeCategory={activeCategory}
        setActiveCategory={setActiveCategory}
        sectorCount={sectorStocks.length || 32}
        overallCount={overallStocks.length || 32}
        goldCount={goldNuggetStocks.length || 32}
        totalPages={totalPages}
        safePage={safePage}
        setCurrentPage={setCurrentPage}
        isRefreshing={isRefreshing}
        onRefresh={handleRefresh}
        activeZoneFilter={activeZoneFilter}
        setActiveZoneFilter={setActiveZoneFilter}
        filterOptions={filterOptions}
        filteredPoolCount={filteredPool.length}
        onlyTrueDiversifiers={onlyTrueDiversifiers}
        setOnlyTrueDiversifiers={setOnlyTrueDiversifiers}
        trueDiversifierCount={trueDiversifierCount}
      />

      <SniperScorecardStrip
        scorecard={scorecard}
        showScorecardPanel={showScorecardPanel}
        setShowScorecardPanel={setShowScorecardPanel}
        busyScorecard={busyScorecard}
        onCaptureAndScore={handleCaptureAndScorePicks}
      />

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
          currentDisplayPool.map((rec) => (
            <StockRecommendationCard
              key={rec.symbol}
              rec={rec}
              isStarred={watchlistSymbols.has(rec.symbol.toUpperCase())}
              buyZoneText={formatBuyZone(rec)}
              onSelectStock={onSelectStock}
              onToggleWatchlist={onToggleWatchlist}
            />
          ))
        )}
      </div>

      {/* Bottom Pagination Bar for US      )}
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
