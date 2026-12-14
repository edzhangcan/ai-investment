import React, { useState, lazy, Suspense } from 'react';
import {
  Search,
  RefreshCw,
  ShieldCheck,
  ShieldAlert,
  Sparkles,
  LineChart,
  Compass,
  Calculator,
  FileText,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  BookOpen,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { BilingualHoverCard } from './BilingualHoverCard';
import { GlossaryModal } from './GlossaryModal';
import { StockBucketBadge } from './StockBucketBadge';
import {
  CategorizedRecommendationsPayload,
  StockAnalysisResponse,
  StockBucket,
  StockTrackingItem,
} from '../types';

const RecommendedStocksGrid = lazy(() =>
  import('./RecommendedStocksGrid').then((m) => ({ default: m.RecommendedStocksGrid }))
);
const PricingChart = lazy(() => import('./PricingChart').then((m) => ({ default: m.PricingChart })));
const DebateArena = lazy(() => import('./DebateArena').then((m) => ({ default: m.DebateArena })));
const SecTextMiningViewer = lazy(() =>
  import('./SecTextMiningViewer').then((m) => ({ default: m.SecTextMiningViewer }))
);
const BacktestViewer = lazy(() => import('./BacktestViewer').then((m) => ({ default: m.BacktestViewer })));

export type EquityLabSubTab = 'screener' | 'deepdive';

interface EquityLabViewProps {
  subTab: EquityLabSubTab;
  onChangeSubTab: (sub: EquityLabSubTab) => void;
  // Screener props
  recommendations?: CategorizedRecommendationsPayload | null;
  loadingRecommendations: boolean;
  cycleStage?: string;
  selectedCountry: 'US' | 'CA';
  onSelectCountry: (c: 'US' | 'CA') => void;
  onRefreshRecommendations: (category: 'SECTOR' | 'OVERALL' | 'GOLD', offset: number) => Promise<void>;
  watchlistSymbols: Set<string>;
  onToggleWatchlist: (symbol: string, companyName: string, targetPrice?: number) => void;
  // Deep-dive props
  ticker: string;
  searchInput: string;
  onSearchInputChange: (val: string) => void;
  onSubmitSearch: (e: React.FormEvent) => void;
  onSelectStock: (symbol: string) => void;
  stockData: StockAnalysisResponse | null;
  loadingStock: boolean;
  stockBucketMap: Record<string, StockTrackingItem>;
  onRefreshStock: (sym: string, force?: boolean) => void;
  onWatchlistChange: () => Promise<void>;
  onOpenSizing: (sym: string) => void;
  onOpenExportMemo: () => void;
  onOpenSoulCheck: () => void;
  onOpenMacroRegime: () => void;
}

export const EquityLabView: React.FC<EquityLabViewProps> = ({
  subTab,
  onChangeSubTab,
  recommendations,
  loadingRecommendations,
  cycleStage,
  selectedCountry,
  onSelectCountry,
  onRefreshRecommendations,
  watchlistSymbols,
  onToggleWatchlist,
  ticker,
  searchInput,
  onSearchInputChange,
  onSubmitSearch,
  onSelectStock,
  stockData,
  loadingStock,
  stockBucketMap,
  onRefreshStock,
  onWatchlistChange,
  onOpenSizing,
  onOpenExportMemo,
  onOpenSoulCheck,
  onOpenMacroRegime,
}) => {
  const { t, language } = useLanguage();
  const isZh = language === 'zh';
  const [showDeepForensics, setShowDeepForensics] = useState<boolean>(false);
  const [showGlossary, setShowGlossary] = useState<boolean>(false);

  const symUpper = stockData?.stock?.symbol?.toUpperCase() || ticker.toUpperCase();
  const trackingItem = stockBucketMap[symUpper];
  const currentBucket: StockBucket = trackingItem?.bucket || 'REGULAR';
  const currPrice = Number(stockData?.stock?.current_price ?? stockData?.pricing?.current_price ?? 0);
  const topBearRisks = (stockData?.debate?.bear_argument?.key_points || []).slice(0, 3);

  return (
    <div className="space-y-5">
      {/* Sub-Navigation & Ticker Search Masthead */}
      <div className="prism-card p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3">
          <div className="inline-flex bg-surface-subtle p-1 rounded-[4px] border border-border-subtle text-xs">
            <button
              type="button"
              onClick={() => onChangeSubTab('screener')}
              className={`px-3.5 py-1.5 rounded-[4px] font-medium flex items-center gap-1.5 cursor-pointer transition-colors ${
                subTab === 'screener' ? 'bg-brand text-white' : 'text-content-secondary hover:text-content-primary'
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>{isZh ? '狙击选股池 (Sniper Screener)' : 'Sniper Screener'}</span>
            </button>
            <button
              type="button"
              onClick={() => onChangeSubTab('deepdive')}
              className={`px-3.5 py-1.5 rounded-[4px] font-medium flex items-center gap-1.5 cursor-pointer transition-colors ${
                subTab === 'deepdive' ? 'bg-brand text-white' : 'text-content-secondary hover:text-content-primary'
              }`}
            >
              <LineChart className="w-3.5 h-3.5" />
              <span>
                {isZh ? '个股深度研究' : 'Stock Deep-Dive'} ({ticker})
              </span>
            </button>
          </div>
          <span className="text-xs text-content-muted font-editorial">
            {subTab === 'screener'
              ? isZh
                ? '默认过滤买点区间 + 右侧动量确认的卫星个股机会'
                : 'Defaults to IN_BUY_ZONE + RIGHT_SIDE high-conviction setups'
              : isZh
                ? '估值中枢图表 + CIO 核心判决，高阶取证可按需展开'
                : 'Valuation chart & CIO verdict first; WACC heatmap, SEC mining & backtest inside Deep Forensics'}
          </span>
        </div>

        <form onSubmit={onSubmitSearch} className="flex items-center gap-2">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-content-muted absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchInput}
              onChange={(e) => onSearchInputChange(e.target.value)}
              placeholder={t.searchPlaceholder}
              className="pl-8 pr-3 h-8 w-56 sm:w-64 bg-surface-subtle border border-border-subtle focus:border-brand rounded-[4px] text-xs font-mono text-content-primary focus:outline-none"
            />
          </div>
          <button
            type="submit"
            className="h-8 px-3 bg-brand hover:bg-brand-hover text-white rounded-[4px] text-xs font-medium cursor-pointer shrink-0"
          >
            {isZh ? '研究标的' : 'Inspect'}
          </button>
          <button
            type="button"
            onClick={() => setShowGlossary(true)}
            className="h-8 px-3 bg-surface-subtle hover:border-brand border border-border-subtle text-content-primary rounded-[4px] text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer shrink-0"
          >
            <BookOpen className="w-3.5 h-3.5 text-brand" />
            <span>{isZh ? '选股与估值词典' : 'Lab Glossary'}</span>
          </button>
        </form>
      </div>

      {/* Sub-Tab 1: Sniper Screener */}
      {subTab === 'screener' && (
        <Suspense
          fallback={
            <div className="prism-card p-10 text-center text-xs text-content-muted font-mono">
              {isZh ? '正在加载狙击选股池...' : 'Loading Sniper Screener...'}
            </div>
          }
        >
          {loadingRecommendations && !recommendations ? (
            <div className="prism-card p-12 flex flex-col items-center justify-center gap-3 text-content-muted">
              <RefreshCw className="w-7 h-7 animate-spin text-brand" />
              <p className="text-xs font-mono">
                {isZh ? '正在筛选右击狙击个股候选...' : 'Scanning Right-Side Buy Zone candidates...'}
              </p>
            </div>
          ) : recommendations ? (
            <RecommendedStocksGrid
              recommendations={recommendations}
              onSelectStock={onSelectStock}
              watchlistSymbols={watchlistSymbols}
              onToggleWatchlist={onToggleWatchlist}
              cycleStage={cycleStage}
              onBackToMacro={onOpenMacroRegime}
              selectedCountry={selectedCountry}
              onSelectCountry={onSelectCountry}
              onRefreshRecommendations={onRefreshRecommendations}
              defaultZoneFilter="SNIPER"
            />
          ) : null}
        </Suspense>
      )}

      {/* Sub-Tab 2: Streamlined Stock Deep-Dive */}
      {subTab === 'deepdive' && (
        <Suspense
          fallback={
            <div className="prism-card p-10 text-center text-xs text-content-muted font-mono">
              {isZh ? '正在加载个股深度研究...' : 'Loading Stock Deep-Dive...'}
            </div>
          }
        >
          {loadingStock ? (
            <div className="prism-card p-12 flex flex-col items-center justify-center gap-3 text-content-muted">
              <RefreshCw className="w-7 h-7 animate-spin text-brand" />
              <p className="text-xs font-mono">
                {isZh ? `正在分析 ${ticker} 财务与估值模型...` : `Running live valuation & debate for ${ticker}...`}
              </p>
            </div>
          ) : stockData && stockData.stock && stockData.stock.is_valid === false ? (
            <div className="prism-card p-8 text-center max-w-2xl mx-auto border-negative space-y-3">
              <ShieldAlert className="w-7 h-7 text-brand mx-auto" />
              <h3 className="text-lg font-semibold text-content-primary font-mono">
                NO DATA FOUND FOR: ${ticker}
              </h3>
              <p className="text-xs text-content-secondary">
                {stockData.stock.error || `No active market feed for '${ticker}'.`}
              </p>
            </div>
          ) : stockData ? (
            <div className="space-y-5">
              {/* Ticker Header Card */}
              <div className="prism-card p-5 flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
                <div className="space-y-1.5">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-xl font-semibold text-content-primary">{stockData.stock.company_name}</span>
                    <span className="prism-badge-brand text-xs">
                      {stockData.stock.symbol} ({stockData.stock.market})
                    </span>
                    <StockBucketBadge
                      symbol={symUpper}
                      companyName={stockData.stock.company_name}
                      currentBucket={currentBucket}
                      currentPrice={currPrice}
                      buyInPrice={trackingItem?.buy_in_price ?? undefined}
                      buyInDate={trackingItem?.buy_in_date ?? undefined}
                      sharesHeld={trackingItem?.shares_held ?? undefined}
                      onBucketChange={onWatchlistChange}
                    />
                    <button
                      type="button"
                      onClick={onOpenExportMemo}
                      className="h-8 px-3 bg-surface border border-border-subtle hover:border-brand text-brand rounded text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer"
                    >
                      <FileText className="w-3.5 h-3.5" />
                      <span>{t.exportMemoBtn}</span>
                    </button>
                    <button
                      type="button"
                      onClick={onOpenSoulCheck}
                      className="h-8 px-3 bg-surface border border-border-subtle hover:border-positive text-positive rounded text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer"
                    >
                      <Compass className="w-3.5 h-3.5" />
                      <span>{isZh ? '投前自省' : 'Soul Check'}</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => onOpenSizing(symUpper)}
                      className="h-8 px-3 bg-surface border border-border-subtle hover:border-brand text-content-primary rounded text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer"
                    >
                      <Calculator className="w-3.5 h-3.5 text-positive" />
                      <span>{isZh ? '计算仓位' : 'Size Position'}</span>
                    </button>
                  </div>
                  <div className="text-xs font-mono text-content-muted flex items-center gap-3">
                    <span>{t.source}: {stockData.stock.source}</span>
                    <a
                      href={`https://finance.yahoo.com/quote/${encodeURIComponent(stockData.stock.symbol)}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-brand hover:underline"
                    >
                      <span>Yahoo Finance</span>
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  </div>
                </div>

                <div className="flex items-center gap-6 font-mono tabular-nums">
                  <div>
                    <div className="text-xs text-content-muted font-sans">{t.currentMarketPrice}</div>
                    <div className="text-xl font-semibold text-content-primary">
                      ${stockData.stock.current_price} <span className="text-xs text-content-muted">{stockData.stock.currency}</span>
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-content-muted font-sans">{t.peRatio}</div>
                    <div className="text-base font-semibold text-brand">
                      {stockData.stock.pe_ratio ? `${stockData.stock.pe_ratio}x` : 'N/A'}
                    </div>
                  </div>
                </div>
              </div>

              {/* Primary Valuation Chart */}
              <PricingChart pricingData={stockData.pricing} stockData={stockData.stock} />

              {/* Concise CIO Verdict & Top 3 Bear Risks */}
              <div className="prism-card p-5 grid grid-cols-1 lg:grid-cols-12 gap-5">
                <div className="lg:col-span-7 space-y-2.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <ShieldCheck className="w-4 h-4 text-positive" />
                    <h3 className="text-sm font-semibold text-content-primary font-editorial">
                      {isZh ? 'CIO 核心投资判决' : 'CIO Investment Verdict'}
                    </h3>
                    {stockData.debate?.cio_verdict?.verdict && (
                      <span className="prism-badge-positive font-mono">{stockData.debate.cio_verdict.verdict}</span>
                    )}
                    {stockData.debate?.cio_verdict?.recommended_buy_bracket && (
                      <span className="prism-badge-neutral font-mono">
                        {isZh ? '买点区间: ' : 'Buy Bracket: '}{stockData.debate.cio_verdict.recommended_buy_bracket}
                      </span>
                    )}
                  </div>
                  <p className="text-xs md:text-sm text-content-secondary leading-relaxed font-editorial">
                    {stockData.debate?.cio_verdict?.judge_summary ||
                      stockData.pricing?.timing_advice ||
                      (isZh ? '暂无进一步判决摘要。' : 'No executive verdict summary available.')}
                  </p>
                  {stockData.debate?.cio_verdict?.falsification_price_level && (
                    <div className="text-xs font-mono text-brand">
                      {isZh ? '证伪止损参考位: ' : 'Falsification Trigger: '}
                      ${stockData.debate.cio_verdict.falsification_price_level}{' '}
                      {stockData.debate.cio_verdict.falsification_trigger_condition
                        ? `— ${stockData.debate.cio_verdict.falsification_trigger_condition}`
                        : ''}
                    </div>
                  )}
                </div>

                <div className="lg:col-span-5 pt-4 lg:pt-0 lg:pl-5 border-t lg:border-t-0 lg:border-l border-border-subtle space-y-2">
                  <div className="flex items-center gap-2 text-xs font-semibold text-brand">
                    <ShieldAlert className="w-4 h-4" />
                    <span>{isZh ? '前 3 大空头风险点 (Top 3 Bear Risks)' : 'Top 3 Bear Risks'}</span>
                  </div>
                  {topBearRisks.length > 0 ? (
                    <ul className="space-y-1.5 text-xs text-content-secondary font-editorial">
                      {topBearRisks.map((pt, idx) => (
                        <li key={idx} className="flex items-start gap-2 leading-relaxed">
                          <span className="font-mono text-brand font-semibold">{idx + 1}.</span>
                          <span>{pt}</span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-xs text-content-muted">
                      {stockData.debate?.bear_argument?.downside_risk || (isZh ? '暂无显著下行风险记录' : 'No key bear catalysts listed')}
                    </p>
                  )}
                </div>
              </div>

              {/* Collapsible Deep Forensics Accordion */}
              <div className="prism-card overflow-hidden">
                <button
                  type="button"
                  onClick={() => setShowDeepForensics((prev) => !prev)}
                  className="w-full px-5 py-3.5 bg-surface-subtle hover:bg-surface-hover flex items-center justify-between gap-3 text-left cursor-pointer transition-colors"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-content-primary font-editorial">
                      {isZh ? '高阶取证档案 (Deep Forensics)' : 'Deep Forensics'}
                    </span>
                    <span className="text-xs text-content-muted font-mono">
                      {isZh
                        ? '多智能体多空辩论 · SEC 财报文本挖掘 · 5年历史回测 · 护城河评估'
                        : 'Bull/Bear Debate · SEC Text Mining · 5Y Static Backtest · FCF & Moat'}
                    </span>
                  </div>
                  {showDeepForensics ? (
                    <ChevronUp className="w-4 h-4 text-content-secondary shrink-0" />
                  ) : (
                    <ChevronDown className="w-4 h-4 text-content-secondary shrink-0" />
                  )}
                </button>

                {showDeepForensics && (
                  <div className="p-5 space-y-6 border-t border-border-subtle">
                    <DebateArena
                      debateData={stockData.debate}
                      stock={stockData.stock}
                      pricing={stockData.pricing}
                      onRefreshDebate={(force) => onRefreshStock(stockData.stock.symbol, force ?? true)}
                      isHolding={currentBucket === 'HOLDING'}
                      buyInPrice={trackingItem?.buy_in_price}
                    />
                    <SecTextMiningViewer
                      symbol={stockData.stock.symbol}
                      earningsQuality={stockData.pricing?.earnings_quality}
                      provenance={stockData.pricing?.provenance}
                    />
                    <BacktestViewer symbol={stockData.stock.symbol} />
                    <div className="prism-surface-subtle p-4 grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                      <div>
                        <span className="text-content-muted block mb-1">
                          <BilingualHoverCard termKey="FCF">{t.fcfQualityAssessment}</BilingualHoverCard>:
                        </span>
                        <span className="font-semibold text-sm text-positive">{stockData.fundamentals.fcf_quality}</span>
                      </div>
                      <div>
                        <span className="text-content-muted block mb-1">
                          <BilingualHoverCard termKey="MoatRating">{t.moatRating}</BilingualHoverCard>:
                        </span>
                        <span className="font-semibold text-sm text-brand">{stockData.fundamentals.moat_rating}</span>
                      </div>
                      <div>
                        <span className="text-content-muted block mb-1">
                          <BilingualHoverCard termKey="GuidanceShift">{t.guidanceShiftDeltas}</BilingualHoverCard>:
                        </span>
                        <span className="font-semibold text-sm text-warning-text">
                          {stockData.fundamentals.guidance_shift_deltas?.[0]?.added_disclaimer || 'N/A'}
                        </span>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          ) : null}
        </Suspense>
      )}

      <GlossaryModal
        isOpen={showGlossary}
        onClose={() => setShowGlossary(false)}
        titleEn="Equity Lab & Sniper Scorecard Glossary"
        titleZh="个股研究室与狙击计分板核心指标词典"
        subtitleEn="Definitions covering Intrinsic DCF, Margin of Safety, Batting Zones, ^NDX Correlation, and Forward Alpha tracking."
        subtitleZh="涵盖内在 DCF 估值、安全边际、右侧击球区、纳指相关性 (^NDX ρ) 与快照计分板结算原理。"
        termKeys={['DCF', 'IdealBuyZone', 'ReverseDCF', 'FCF', 'BattingZone', 'TrendTemperature', 'Alpha', 'Sniper_Capture_Logic', 'FalsificationTrigger']}
        isZh={isZh}
      />
    </div>
  );
};
