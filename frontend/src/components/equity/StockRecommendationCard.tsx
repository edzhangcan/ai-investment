import React from 'react';
import { ChevronRight, Star } from 'lucide-react';
import { StockRecommendation } from '../../types';
import { BilingualHoverCard } from '../BilingualHoverCard';
import { useLanguage } from '../../context/LanguageContext';
import { formatStatusTag } from '../../utils/formatters';

export interface StockRecommendationCardProps {
  rec: StockRecommendation;
  isStarred: boolean;
  buyZoneText: string;
  onSelectStock: (symbol: string) => void;
  onToggleWatchlist?: (symbol: string, companyName: string, targetPrice?: number) => void;
}

export const StockRecommendationCard: React.FC<StockRecommendationCardProps> = ({
  rec,
  isStarred,
  buyZoneText,
  onSelectStock,
  onToggleWatchlist,
}) => {
  const { t, language } = useLanguage();
  const isCa = rec.symbol.endsWith('.TO');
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
};
