import React from 'react';
import { ArrowLeft, Award, ChevronLeft, ChevronRight, Coins, Compass, Filter, RefreshCw, ShieldCheck, Sparkles } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';

export interface RecommendedFilterBarProps {
  cycleStage?: string;
  activeCountry: 'US' | 'CA';
  onSelectCountry?: (country: 'US' | 'CA') => void;
  onBackToMacro?: () => void;
  activeCategory: 'SECTOR' | 'OVERALL' | 'GOLD';
  setActiveCategory: (cat: 'SECTOR' | 'OVERALL' | 'GOLD') => void;
  sectorCount: number;
  overallCount: number;
  goldCount: number;
  totalPages: number;
  safePage: number;
  setCurrentPage: React.Dispatch<React.SetStateAction<number>>;
  isRefreshing: boolean;
  onRefresh: () => void;
  activeZoneFilter: string;
  setActiveZoneFilter: (z: string) => void;
  filterOptions: { key: string; label: string; count: number }[];
  filteredPoolCount: number;
  onlyTrueDiversifiers: boolean;
  setOnlyTrueDiversifiers: React.Dispatch<React.SetStateAction<boolean>>;
  trueDiversifierCount: number;
}

export const RecommendedFilterBar: React.FC<RecommendedFilterBarProps> = ({
  cycleStage,
  activeCountry,
  onSelectCountry,
  onBackToMacro,
  activeCategory,
  setActiveCategory,
  sectorCount,
  overallCount,
  goldCount,
  totalPages,
  safePage,
  setCurrentPage,
  isRefreshing,
  onRefresh: handleRefresh,
  activeZoneFilter,
  setActiveZoneFilter,
  filterOptions,
  filteredPoolCount,
  onlyTrueDiversifiers,
  setOnlyTrueDiversifiers,
  trueDiversifierCount,
}) => {
  const { t, language } = useLanguage();
  return (
    <>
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
                    ? `第 ${safePage} / ${totalPages} 页 (共 ${filteredPoolCount} 标的)`
                    : `Page ${safePage} of ${totalPages} (${filteredPoolCount} Pool)`)
                : (language === 'zh'
                    ? `全部 ${filteredPoolCount} 标的 (单页全览)`
                    : `All ${filteredPoolCount} Pool (Single Page)`)}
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
              {sectorCount}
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
              {overallCount}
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
              {goldCount}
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

    </>
  );
};
