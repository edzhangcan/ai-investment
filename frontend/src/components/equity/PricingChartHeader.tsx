import React from 'react';
import { Activity, AlertTriangle, CheckCircle2, Layers, Sliders, Target, TrendingUp } from 'lucide-react';
import { BilingualHoverCard } from '../BilingualHoverCard';
import { ProvenanceBadge } from '../ProvenanceBadge';
import { useLanguage } from '../../context/LanguageContext';

export interface PricingChartHeaderProps {
  pricingData: any;
  reverseDcf?: any;
  taxonomy: any;
  dcfApplicable: boolean;
  buyMin: number;
  buyMax: number;
  dcfFairValue: number;
  currentPrice: number;
  fiftySma: number;
  twoHundredSma: number;
  currency: string;
  volume: number | null | undefined;
  avgVolume: number | null | undefined;
  volumePace: number | null;
  shareholderYield: number;
  timeframe: '1M' | '3M' | '6M' | '1Y' | '5Y';
  setTimeframe: (tf: '1M' | '3M' | '6M' | '1Y' | '5Y') => void;
  show50D: boolean;
  setShow50D: (v: boolean) => void;
  show200D: boolean;
  setShow200D: (v: boolean) => void;
  showDCF: boolean;
  setShowDCF: (v: boolean) => void;
  isLog: boolean;
  setIsLog: (v: boolean) => void;
}

export const PricingChartHeader: React.FC<PricingChartHeaderProps> = ({
  pricingData,
  reverseDcf,
  taxonomy,
  dcfApplicable,
  buyMin,
  buyMax,
  dcfFairValue,
  currentPrice,
  fiftySma,
  twoHundredSma,
  currency,
  volume,
  avgVolume,
  volumePace,
  shareholderYield,
  timeframe,
  setTimeframe,
  show50D,
  setShow50D,
  show200D,
  setShow200D,
  showDCF,
  setShowDCF,
  isLog,
  setIsLog,
}) => {
  const { t, language } = useLanguage();
  const formatVol = (v?: number | null) => {
    if (!v || v <= 0) return 'N/A';
    if (v >= 1e9) return `${(v / 1e9).toFixed(2)}B`;
    if (v >= 1e6) return `${(v / 1e6).toFixed(2)}M`;
    if (v >= 1e3) return `${(v / 1e3).toFixed(1)}K`;
    return v.toLocaleString();
  };
  return (
    <>
      {/* Top Header: Identity, Provenance, Taxonomy & Valuation Anchors */}
      <div className="prism-section-head flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs text-content-muted font-medium flex-wrap">
            <Target className="w-4 h-4 text-positive" />
            <span className="text-base font-semibold text-content-primary">{t.pricingOverlay}</span>
            <ProvenanceBadge provenance={pricingData.provenance} />
            {taxonomy && (
              <span className={`text-xs ${
                taxonomy.taxonomy === 'TREE'
                  ? 'prism-badge-positive'
                  : taxonomy.taxonomy === 'GRAIN'
                  ? 'prism-badge-warning'
                  : 'prism-badge-brand'
              }`}>
                {language === 'zh' ? taxonomy.badge_zh : taxonomy.badge_en}
              </span>
            )}
          </div>
          <p className="text-xs text-content-muted mt-1">
            {t.chartSubtitleHelp}
          </p>
        </div>

        {/* Right Side: Ideal Buy Range & Fair Value Anchors */}
        <div className="flex items-center gap-3 flex-wrap">
          <div className="text-left md:text-right">
            <div className="text-base font-semibold text-content-primary">
              {dcfApplicable ? (
                <>
                  <span className="text-xs font-medium text-content-muted">{t.idealBuyRange}: </span>
                  <span className="text-positive font-mono">${buyMin} – ${buyMax} {currency}</span>
                </>
              ) : (
                <span className="text-brand-text flex items-center gap-1.5 text-xs font-medium">
                  <AlertTriangle className="w-4 h-4" />
                  {language === 'zh' ? '种菜股：无基本面安全边际买入区间' : 'Vegetable Stock: No Fundamental DCF Buy Zone'}
                </span>
              )}
            </div>
            {dcfApplicable && (
              <div className="text-xs font-medium text-content-secondary flex items-center md:justify-end gap-1.5 mt-0.5">
                <span>
                  <BilingualHoverCard termKey="DCF">
                    {t.fairValue}
                  </BilingualHoverCard>:
                </span>
                <span className="font-semibold text-warning-text font-mono">${dcfFairValue} {currency}</span>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Trading Volume & Liquidity Telemetry Bar */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4 prism-surface-subtle p-3.5 text-xs">
        {/* Today's Volume */}
        <div className="flex flex-col">
          <span className="text-xs text-content-muted font-medium flex items-center gap-1">
            <BilingualHoverCard termKey="Volume">
              {t.volumeLabel}
            </BilingualHoverCard>
          </span>
          <span className="text-sm font-semibold text-content-primary font-mono mt-0.5">
            {formatVol(volume)}
          </span>
        </div>

        {/* 3M Average Volume */}
        <div className="flex flex-col">
          <span className="text-xs text-content-muted font-medium flex items-center gap-1">
            <BilingualHoverCard termKey="AvgVolume">
              {t.avgVolumeLabel}
            </BilingualHoverCard>
          </span>
          <span className="text-sm font-semibold text-content-secondary font-mono mt-0.5">
            {formatVol(avgVolume)}
          </span>
        </div>

        {/* Volume Pace Ratio */}
        <div className="flex flex-col">
          <span className="text-xs text-content-muted font-medium flex items-center gap-1">
            <span>{t.volumePaceRatioLabel}</span>
          </span>
          <span className="text-sm font-semibold font-mono mt-0.5 text-content-primary">
            {volumePace ? `${volumePace.toFixed(2)}x` : '1.00x'}
          </span>
        </div>

        {/* Liquidity Pace Status Badge */}
        <div className="flex flex-col justify-center">
          <span className="text-xs text-content-muted font-medium mb-1">
            {language === 'zh' ? '流动性状态' : 'Liquidity Status'}
          </span>
          <div className="inline-flex items-center gap-1.5 self-start">
            {volumePace && volumePace >= 1.25 ? (
              <span className="prism-badge-positive inline-flex items-center gap-1 text-xs">
                <TrendingUp className="w-3 h-3" />
                <span>{t.volumePaceElevated}</span>
              </span>
            ) : volumePace && volumePace < 0.75 ? (
              <span className="prism-badge-warning inline-flex items-center gap-1 text-xs">
                <AlertTriangle className="w-3 h-3" />
                <span>{t.volumePaceLight}</span>
              </span>
            ) : (
              <span className="prism-badge-neutral inline-flex items-center gap-1 text-xs">
                <Activity className="w-3 h-3" />
                <span>{t.volumePaceNormal}</span>
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Chart Diagram Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2.5 mb-3 prism-surface-subtle p-2.5 text-xs">
        <div className="flex items-center gap-2 flex-wrap">
          <div className="flex bg-surface p-0.5 rounded border border-border-subtle text-xs">
            {(['1M', '3M', '6M', '1Y', '5Y'] as const).map((tf) => (
              <button
                key={tf}
                onClick={() => setTimeframe(tf)}
                className={`h-7 px-2.5 rounded font-mono font-medium transition-colors inline-flex items-center cursor-pointer ${
                  timeframe === tf
                    ? 'bg-brand text-white'
                    : 'text-content-secondary hover:text-content-primary hover:bg-surface-subtle'
                }`}
              >
                {tf}
              </button>
            ))}
          </div>

          <button
            onClick={() => setIsLog(!isLog)}
            className={`h-7 px-2.5 rounded font-medium text-xs border transition-colors inline-flex items-center gap-1 cursor-pointer ${
              isLog
                ? 'bg-brand text-white border-brand'
                : 'bg-surface text-content-secondary border-border-subtle hover:text-content-primary'
            }`}
            title="Toggle between Logarithmic Scale and Linear Scale"
          >
            <TrendingUp className="w-3.5 h-3.5" />
            <span>{isLog ? t.logScaleLabel : t.linearScaleLabel}</span>
          </button>
        </div>

        <div className="flex items-center gap-3 flex-wrap">
          <div className="flex items-center gap-2.5 flex-wrap">
            <span className="text-content-muted font-medium flex items-center gap-1">
              <Sliders className="w-3.5 h-3.5 text-brand" />
              <span>Overlays:</span>
            </span>

            <label className="flex items-center gap-1.5 cursor-pointer text-content-secondary font-medium hover:text-content-primary">
              <input
                type="checkbox"
                checked={show50D}
                onChange={(e) => setShow50D(e.target.checked)}
                className="accent-brand rounded"
              />
              <span>
                <BilingualHoverCard termKey="SMA50">
                  50D SMA
                </BilingualHoverCard> (${fiftySma})
              </span>
            </label>

            <label className="flex items-center gap-1.5 cursor-pointer text-content-secondary font-medium hover:text-content-primary">
              <input
                type="checkbox"
                checked={show200D}
                onChange={(e) => setShow200D(e.target.checked)}
                className="accent-brand rounded"
              />
              <span>
                <BilingualHoverCard termKey="SMA200">
                  200D SMA
                </BilingualHoverCard> (${twoHundredSma})
              </span>
            </label>

            {dcfApplicable && (
              <label className="flex items-center gap-1.5 cursor-pointer text-warning-text font-medium">
                <input
                  type="checkbox"
                  checked={showDCF}
                  onChange={(e) => setShowDCF(e.target.checked)}
                  className="accent-warning rounded"
                />
                <span>
                  <BilingualHoverCard termKey="DCF">
                    DCF Fair Value
                  </BilingualHoverCard> (${dcfFairValue})
                </span>
              </label>
            )}
          </div>

          <div className="flex items-center gap-2.5">
            <div className="prism-badge-positive flex items-center gap-1.5 text-xs">
              <Layers className="w-3.5 h-3.5" />
              <span>{t.shareholderYieldLabel}: <span className="font-mono font-semibold">{shareholderYield}%</span></span>
            </div>

            <div className="text-content-secondary font-medium text-xs">
              <span className="font-semibold text-content-primary font-mono">${currentPrice} {currency}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Prosperity Trap Warning Banner */}
      {reverseDcf?.is_prosperity_trap && (
        <div className="mb-3 p-3.5 rounded bg-warning-bg border border-warning-border flex items-start gap-2.5 text-xs text-warning-text">
          <AlertTriangle className="w-4 h-4 text-warning shrink-0 mt-0.5" />
          <p className="leading-relaxed">
            <strong className="font-semibold mr-1">
              {language === 'zh' ? '景气度陷阱预警 (Prosperity Trap):' : 'Prosperity Trap Warning:'}
            </strong>
            {reverseDcf.prosperity_trap_note || t.prosperityTrapAlert}
          </p>
        </div>
      )}

      {/* Action Advice Callout */}
      <div className={`p-3.5 mb-4 flex items-start sm:items-center gap-3 text-xs rounded border ${
        pricingData.action_status.includes('LEFT_SIDE') || pricingData.action_status.includes('左侧')
          ? 'bg-warning-bg border-warning-border text-warning-text'
          : pricingData.action_status.includes('BUY_ZONE') || pricingData.action_status.includes('买入区间')
          ? 'bg-positive-bg border-positive-border text-positive-text'
          : 'bg-surface-subtle border-border-subtle text-content-secondary'
      }`}>
        {pricingData.action_status.includes('LEFT_SIDE') || pricingData.action_status.includes('左侧') ? (
          <AlertTriangle className="w-4 h-4 text-warning shrink-0 mt-0.5 sm:mt-0" />
        ) : (
          <CheckCircle2 className="w-4 h-4 text-positive shrink-0 mt-0.5 sm:mt-0" />
        )}
        <div className="flex-1">
          <div className="flex items-center gap-2 flex-wrap mb-1">
            <span className="font-semibold">{pricingData.action_status ? pricingData.action_status.replace(/[-_]/g, ' ') : ''}</span>
            {pricingData.batting_zone && (
              <span className={`text-xs ${
                pricingData.batting_zone === 'RIGHT_SIDE' ? 'prism-badge-positive' : 'prism-badge-warning'
              }`}>
                {pricingData.batting_zone === 'RIGHT_SIDE'
                  ? (language === 'zh' ? '右侧击球区' : 'Right Side')
                  : (language === 'zh' ? '左侧观察' : 'Left Side')}
              </span>
            )}
            {pricingData.trend_temperature && (
              <span className={`text-xs ${
                pricingData.trend_temperature === 'HOT'
                  ? 'prism-badge-brand'
                  : pricingData.trend_temperature === 'WARM'
                  ? 'prism-badge-warning'
                  : 'prism-badge-neutral'
              }`}>
                {pricingData.trend_temperature}
              </span>
            )}
            {pricingData.timing_path && pricingData.timing_path !== 'N/A' && (
              <span className="prism-badge-neutral text-xs">
                {pricingData.timing_path.replace(/[-_]/g, ' ')}
              </span>
            )}
            {pricingData.pilot_tranche_size && (
              <span className="prism-badge-brand text-xs">
                Pilot: {pricingData.pilot_tranche_size}
              </span>
            )}
            {pricingData.ret_5d_pct !== undefined && pricingData.ret_5d_pct !== 0 && (
              <span className={`font-mono text-xs font-semibold ${
                pricingData.ret_5d_pct >= 0 ? 'text-positive' : 'text-negative'
              }`}>
                5D: {pricingData.ret_5d_pct > 0 ? `+${pricingData.ret_5d_pct.toFixed(1)}%` : `${pricingData.ret_5d_pct.toFixed(1)}%`}
              </span>
            )}
          </div>
          <p className="text-xs md:text-sm leading-relaxed">{pricingData.timing_advice}</p>
        </div>
      </div>

    </>
  );
};
