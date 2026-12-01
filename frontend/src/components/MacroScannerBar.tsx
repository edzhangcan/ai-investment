import React from 'react';
import { BilingualHoverCard } from './BilingualHoverCard';
import { useLanguage } from '../context/LanguageContext';
import { Compass, TrendingUp, AlertTriangle, Cpu, Info } from 'lucide-react';

interface MacroScannerBarProps {
  macroData: any;
}

export const MacroScannerBar: React.FC<MacroScannerBarProps> = ({ macroData }) => {
  const { t } = useLanguage();
  if (!macroData) return null;

  const isCA = macroData.country === "CA";
  const cycle = macroData.cycle_stage || "Overheat / Late Expansion";
  const centralBank = isCA
    ? (macroData.boc_sentiment || macroData.central_bank_sentiment || {})
    : (macroData.fed_sentiment || macroData.central_bank_sentiment || {});
  const overweights = macroData.recommended_overweights || [];
  const underweights = macroData.recommended_underweights || [];

  return (
    <div className="prism-card p-6 mb-6">
      <div className="prism-section-head flex flex-col lg:flex-row items-start lg:items-center justify-between gap-4">
        {/* Economic Cycle Header */}
        <div className="flex items-start gap-2.5">
          <Compass className="w-5 h-5 text-brand mt-1 shrink-0" />
          <div>
            <div className="text-xs text-content-muted font-medium flex items-center gap-2">
              <BilingualHoverCard termKey="MacroCycle">
                {t.macroTitle}
              </BilingualHoverCard>
              <span className="font-mono text-xs">{isCA ? 'CA' : 'US'}</span>
              <span className="prism-badge-positive text-xs">
                {t.liveMacroStream}
              </span>
            </div>
            <h2 className="text-lg font-semibold text-content-primary mt-0.5">
              {t.cycleStage}: <span className="text-positive">{cycle}</span> ({isCA ? 'Canada' : 'United States'})
            </h2>
          </div>
        </div>

        {/* Central Bank Sentiment */}
        <div className="flex items-center gap-2.5 prism-surface-subtle px-3.5 py-2.5 text-xs">
          <Cpu className="w-4 h-4 text-brand shrink-0" />
          <div>
            <span className="text-content-muted mr-1.5">
              <BilingualHoverCard termKey="FedSentiment">
                {isCA ? t.bocSentiment : t.fedSentiment}
              </BilingualHoverCard>:
            </span>
            <span className="font-semibold text-brand">{centralBank.tone || (isCA ? "Neutral / Wait-and-See" : "Hawkish")}</span>
          </div>
        </div>
      </div>

      {/* Summary Explanation */}
      <div className="mb-5 p-4 rounded bg-surface-subtle border border-border-subtle flex items-start gap-2.5">
        <Info className="w-4 h-4 text-brand shrink-0 mt-1" />
        <p className="text-sm text-content-secondary leading-relaxed">
          <strong className="font-semibold text-content-primary mr-1.5">{t.macroInsight}</strong>
          <span>{macroData.plain_explanation}</span>
        </p>
      </div>

      {/* Sector Rotation Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Recommended Overweight */}
        <div className="p-4 rounded bg-positive-bg border border-positive-border">
          <div className="flex items-center gap-2 text-xs font-semibold text-positive-text mb-2.5">
            <TrendingUp className="w-4 h-4" />
            <span>{t.overweightSectors}</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {overweights.map((sector: string, idx: number) => (
              <span key={idx} className="prism-badge-positive text-xs">
                {sector}
              </span>
            ))}
          </div>
        </div>

        {/* Recommended Underweight */}
        <div className="p-4 rounded bg-brand-bg border border-brand-border">
          <div className="flex items-center gap-2 text-xs font-semibold text-brand-text mb-2.5">
            <AlertTriangle className="w-4 h-4" />
            <span>{t.underweightSectors}</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {underweights.map((sector: string, idx: number) => (
              <span key={idx} className="prism-badge-brand text-xs">
                {sector}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
