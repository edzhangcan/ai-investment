import React, { useState, useEffect } from 'react';
import { useLanguage } from '../context/LanguageContext';
import { BilingualHoverCard } from './BilingualHoverCard';
import { FileText, TrendingUp, AlertTriangle, ShieldCheck, Database, FileDiff, ShieldAlert, Activity, CheckCircle2 } from 'lucide-react';
import { ProvenanceBadge } from './ProvenanceBadge';
import { EarningsQuality, DataProvenance } from '../types';
import { fetchSecTextMining } from '../api/client';

interface SecTextMiningViewerProps {
  symbol: string;
  earningsQuality?: EarningsQuality | null;
  provenance?: DataProvenance | null;
}

interface MiningTimelineEntry {
  year: string;
  similarity_score: number;
  severity: string;
  added_disclaimer: string;
  removed_disclaimer: string;
  keywords_trend: { keyword: string; count: number; trend: string }[];
}

interface MiningDataPayload {
  symbol: string;
  filing_repository: string;
  historical_years_parsed: number;
  summary_note: string;
  text_mining_timeline: MiningTimelineEntry[];
  source_mode?: string;
  provenance?: DataProvenance;
  earnings_quality?: EarningsQuality;
}

export const SecTextMiningViewer: React.FC<SecTextMiningViewerProps> = ({
  symbol,
  earningsQuality,
  provenance
}) => {
  const { language, t } = useLanguage();
  const [data, setData] = useState<MiningDataPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeYearIndex, setActiveYearIndex] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const fetchMiningData = async () => {
      setLoading(true);
      try {
        const json = await fetchSecTextMining(symbol, language, controller.signal);
        setData(json);
      } catch (e: any) {
        if (e.name === 'AbortError') return;
        console.warn("Text mining fetch error:", e);
      } finally {
        setLoading(false);
      }
    };
    fetchMiningData();

    return () => {
      controller.abort();
    };
  }, [symbol, language]);

  if (loading) {
    return (
      <div className="prism-card p-6 flex items-center justify-center min-h-[220px]">
        <div className="flex items-center gap-3 text-content-muted text-xs">
          <FileText className="w-5 h-5 animate-spin text-brand" />
          <span>Mining 5-Year Historical SEC 10-K & SEDAR+ Filings...</span>
        </div>
      </div>
    );
  }

  if (!data || data.text_mining_timeline.length === 0) return null;

  const currentEntry = data.text_mining_timeline[activeYearIndex] || data.text_mining_timeline[0];
  const effectiveProvenance = provenance || data.provenance;
  const effectiveEarningsQuality = earningsQuality || data.earnings_quality;
  const isFallback = effectiveProvenance?.source_mode === 'SIMULATED_FALLBACK';

  return (
    <div className="prism-card p-6 md:p-8 mb-8">
      {/* Header Bar */}
      <div className="prism-section-head flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div className="flex items-start gap-2.5">
          <FileDiff className="w-5 h-5 text-brand mt-1 shrink-0" />
          <div>
            <div className="flex items-center gap-2.5 mb-1 flex-wrap">
              <h3 className="text-xl font-semibold text-content-primary">
                <BilingualHoverCard termKey="SEC10K">
                  {t.secTitle}
                </BilingualHoverCard>
              </h3>
              <ProvenanceBadge provenance={effectiveProvenance} />
            </div>
            <p className="text-xs md:text-sm text-content-secondary">
              {t.secSubtitle}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <span className="text-xs font-mono text-content-secondary flex items-center gap-1.5 bg-surface-subtle px-3 py-1.5 rounded border border-border-subtle">
            <Database className="w-3.5 h-3.5 text-positive shrink-0" />
            <BilingualHoverCard termKey={data.filing_repository.includes("SEDAR") ? "SEDAR" : "SEC10K"}>
              {data.filing_repository}
            </BilingualHoverCard>
          </span>
        </div>
      </div>

      {/* Fallback Warning Callout Banner */}
      {isFallback && (
        <div className="mb-6 p-4 rounded bg-brand-bg border border-brand-border flex items-start gap-3 text-xs text-brand-text">
          <AlertTriangle className="w-5 h-5 text-brand shrink-0 mt-0.5" />
          <div className="space-y-1">
            <div className="font-semibold flex items-center gap-2">
              <span>{language === 'zh' ? '模拟降级模式警示 (Simulated Fallback)' : 'Simulated Fallback Warning'}</span>
              <span className="prism-badge-brand text-xs">UNLISTED / MOCK</span>
            </div>
            <p className="text-xs md:text-sm leading-relaxed text-content-primary">
              {effectiveProvenance?.warning_banner || (language === 'zh'
                ? '此标的缺少真实的 SEC EDGAR 10-K 或 SEDAR+ 年度 MD&A 归档文本，当前展示基于同业基准与动量特征生成的模拟 MD&A 风险警示，请勿作为单一审计依据。'
                : 'Live regulatory filings are unavailable for this ticker. Displaying dynamically calibrated heuristic MD&A risk shifts. Verify with audited statutory filings.')}
            </p>
          </div>
        </div>
      )}

      {/* Accounting Forensics & Earnings Quality Summary Bar */}
      {effectiveEarningsQuality && (
        <div className="mb-6 p-4 rounded bg-surface-subtle border border-border-subtle space-y-3">
          <div className="flex items-center justify-between flex-wrap gap-2 pb-2.5 border-b border-border-subtle">
            <div className="flex items-center gap-2">
              <Activity className="w-4 h-4 text-brand" />
              <span className="text-sm font-semibold text-content-primary">
                {language === 'zh' ? '会计法证与财报质量审计 (Earnings Quality Forensics)' : 'Accounting Forensics & Earnings Quality Audit'}
              </span>
            </div>
            <span className={`text-xs ${
              effectiveEarningsQuality.quality_rating === 'HIGH'
                ? 'prism-badge-positive'
                : effectiveEarningsQuality.quality_rating === 'MODERATE'
                ? 'prism-badge-warning'
                : 'prism-badge-brand'
            }`}>
              Rating: {effectiveEarningsQuality.quality_rating}
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
            <div className="p-3 rounded bg-surface border border-border-subtle">
              <span className="text-xs text-content-muted block mb-1">
                {language === 'zh' ? '现金转换率 (OCF / 净利润)' : 'Cash Conversion (OCF / NI)'}
              </span>
              <div className="flex items-baseline gap-2">
                <span className={`text-base font-semibold font-mono ${
                  effectiveEarningsQuality.cash_conversion_ratio >= 1.0
                    ? 'text-positive'
                    : effectiveEarningsQuality.cash_conversion_ratio >= 0.7
                    ? 'text-warning-text'
                    : 'text-negative'
                }`}>
                  {effectiveEarningsQuality.cash_conversion_ratio.toFixed(2)}x
                </span>
                <span className="text-xs text-content-muted">
                  {effectiveEarningsQuality.cash_conversion_ratio >= 1.0 ? '✓ High Quality' : 'Accrual Drag'}
                </span>
              </div>
            </div>

            <div className="p-3 rounded bg-surface border border-border-subtle">
              <span className="text-xs text-content-muted block mb-1">
                {language === 'zh' ? '斯隆应计比率 (Sloan Accruals)' : 'Sloan Accruals Ratio'}
              </span>
              <div className="flex items-baseline gap-2">
                <span className={`text-base font-semibold font-mono ${
                  Math.abs(effectiveEarningsQuality.sloan_accruals_ratio) <= 0.10
                    ? 'text-positive'
                    : Math.abs(effectiveEarningsQuality.sloan_accruals_ratio) <= 0.15
                    ? 'text-warning-text'
                    : 'text-negative'
                }`}>
                  {(effectiveEarningsQuality.sloan_accruals_ratio * 100).toFixed(1)}%
                </span>
                <span className="text-xs text-content-muted">
                  {Math.abs(effectiveEarningsQuality.sloan_accruals_ratio) <= 0.10 ? '✓ Low Accrual Risk' : 'Manipulative Risk'}
                </span>
              </div>
            </div>

            <div className="p-3 rounded bg-surface border border-border-subtle">
              <span className="text-xs text-content-muted block mb-1">
                {language === 'zh' ? '股权激励占 FCF 比重 (SBC / FCF)' : 'SBC % of Free Cash Flow'}
              </span>
              <div className="flex items-baseline gap-2">
                <span className={`text-base font-semibold font-mono ${
                  effectiveEarningsQuality.sbc_pct_of_fcf <= 0.20
                    ? 'text-positive'
                    : effectiveEarningsQuality.sbc_pct_of_fcf <= 0.40
                    ? 'text-warning-text'
                    : 'text-negative'
                }`}>
                  {(effectiveEarningsQuality.sbc_pct_of_fcf * 100).toFixed(1)}%
                </span>
                <span className="text-xs text-content-muted">
                  {effectiveEarningsQuality.sbc_pct_of_fcf > 0.35 ? 'Heavy Dilution' : '✓ Manageable'}
                </span>
              </div>
            </div>
          </div>

          {effectiveEarningsQuality.forensic_flags && effectiveEarningsQuality.forensic_flags.length > 0 && (
            <div className="flex flex-wrap gap-2 pt-1">
              {effectiveEarningsQuality.forensic_flags.map((flag, idx) => (
                <span
                  key={idx}
                  className="prism-badge-brand text-xs flex items-center gap-1"
                >
                  <ShieldAlert className="w-3 h-3" />
                  <span>{flag.replace(/_/g, ' ').toUpperCase()}</span>
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Summary Note Banner */}
      <div className="prism-surface-subtle p-4 mb-6 flex items-start gap-2.5">
        <ShieldCheck className="w-4 h-4 text-positive shrink-0 mt-1" />
        <p className="text-sm text-content-secondary leading-relaxed">{data.summary_note}</p>
      </div>

      {/* Timeline Selector Tabs */}
      <div className="flex items-center gap-4 mb-5 border-b border-border-subtle overflow-x-auto">
        {data.text_mining_timeline.map((entry, idx) => (
          <button
            key={entry.year}
            onClick={() => setActiveYearIndex(idx)}
            className={`px-1 py-2 text-xs md:text-sm inline-flex items-center gap-2 cursor-pointer shrink-0 border-b-2 -mb-[1px] transition-colors ${
              activeYearIndex === idx
                ? 'border-brand text-content-primary font-semibold'
                : 'border-transparent text-content-muted hover:text-content-primary font-normal'
            }`}
          >
            <span className="font-mono">{entry.year}</span>
            <span className="prism-badge-neutral text-xs">
              Similarity: {Math.round(entry.similarity_score * 100)}%
            </span>
          </button>
        ))}
      </div>

      {/* Timeline Detail Document Card */}
      <div className="prism-surface-subtle p-5">
        <div className="flex items-center justify-between mb-4 border-b border-border-subtle pb-3">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-content-primary">{t.comparisonPeriod}:</span>
            <span className="text-sm font-semibold text-positive font-mono">{currentEntry.year}</span>
          </div>
          <span className="prism-badge-warning text-xs">
            {currentEntry.severity}
          </span>
        </div>

        {/* Added vs Removed Disclaimers Archival Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
          {/* Added Disclaimer */}
          <div className="p-4 rounded bg-surface border border-brand-border">
            <div className="text-xs font-semibold text-brand-text mb-2 flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4 text-brand" />
              <span>{t.insertedDisclaimer}</span>
            </div>
            <p className="text-xs md:text-sm text-content-primary leading-relaxed">
              {currentEntry.added_disclaimer}
            </p>
          </div>

          {/* Removed Disclaimer */}
          <div className="p-4 rounded bg-surface border border-positive-border">
            <div className="text-xs font-semibold text-positive-text mb-2 flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-positive" />
              <span>{t.removedDisclaimer}</span>
            </div>
            <p className="text-xs md:text-sm text-content-secondary leading-relaxed">
              {currentEntry.removed_disclaimer}
            </p>
          </div>
        </div>

        {/* Extracted Keyword Trend Cloud */}
        <div>
          <div className="text-xs font-semibold text-content-muted mb-3 flex items-center gap-1.5">
            <TrendingUp className="w-3.5 h-3.5 text-brand" />
            <span>{t.extractedKeywordTrends}</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {currentEntry.keywords_trend.map((kw, idx) => (
              <div
                key={idx}
                className="bg-surface border border-border-subtle px-3 py-1.5 rounded text-xs flex items-center gap-2"
              >
                <span className="font-medium text-content-primary">{kw.keyword}</span>
                <span className="font-mono font-semibold text-brand">({kw.count}x)</span>
                <span className={`text-xs ${
                  kw.trend.startsWith('+')
                    ? 'prism-badge-negative'
                    : kw.trend.startsWith('-')
                    ? 'prism-badge-positive'
                    : 'prism-badge-neutral'
                }`}>
                  {kw.trend}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
