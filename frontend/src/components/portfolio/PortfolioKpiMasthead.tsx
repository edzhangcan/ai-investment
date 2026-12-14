import React from 'react';
import { ArrowLeft, Bell, Briefcase, RefreshCw, Sliders } from 'lucide-react';
import { ValuationAlertSettings, StockTrackingItem } from '../../types';
import { useLanguage } from '../../context/LanguageContext';

export interface PortfolioKpiMastheadProps {
  fxRateCad: number;
  fxProvenance: string;
  portfolioTotalValue: number;
  portfolioPnlDollar: number;
  portfolioPnlPct: number;
  holdings: StockTrackingItem[];
  holdingsAtRisk: number;
  rightSideBuyReady: number;
  watchlistCount: number;
  displayedOppsCount: number;
  valSettings: ValuationAlertSettings;
  isSyncing: boolean;
  onSyncTargets: () => void;
  onBackToResearch: () => void;
  onOpenValuationSettings: () => void;
  onOpenDiscord: () => void;
  isZh: boolean;
}

export const PortfolioKpiMasthead: React.FC<PortfolioKpiMastheadProps> = ({
  fxRateCad,
  fxProvenance,
  portfolioTotalValue,
  portfolioPnlDollar,
  portfolioPnlPct,
  holdings,
  holdingsAtRisk,
  rightSideBuyReady,
  watchlistCount,
  displayedOppsCount,
  valSettings,
  isSyncing,
  onSyncTargets: handleSyncTargets,
  onBackToResearch,
  onOpenValuationSettings,
  onOpenDiscord,
  isZh,
}) => {
  const { t } = useLanguage();
  return (
    <>
      {/* Masthead */}
      <div className="prism-card p-6">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b-2 border-border-ink">
          <div className="flex items-start gap-3">
            <div className="p-2.5 rounded-[4px] bg-warning-bg text-warning border border-warning-border shrink-0">
              <Briefcase className="w-5 h-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl md:text-2xl font-semibold text-content-primary font-editorial">
                  {t.watchlistTitle}
                </h1>
                <span className="prism-badge-neutral font-mono">
                  {isZh ? '三桶持仓台账' : '3-Bucket Ledger'}
                </span>
              </div>
              <p className="text-xs md:text-sm text-content-secondary font-editorial mt-1">
                {isZh
                  ? '全屏管理持仓盈亏、自选股距离买点进度、以及行内买卖提醒覆盖价，无需反复切换弹窗。'
                  : 'Full-width command ledger for active holdings P&L, watchlist distance-to-buy bars, and inline per-ticker price alert thresholds.'}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={onBackToResearch}
              className="px-3 py-1.5 rounded-[4px] bg-surface border border-border-subtle hover:border-border-ink text-xs font-medium text-content-secondary hover:text-content-primary flex items-center gap-1.5 cursor-pointer transition-colors"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>{isZh ? '返回投研主视图' : 'Back to Research'}</span>
            </button>
            <button
              type="button"
              onClick={handleSyncTargets}
              disabled={isSyncing}
              className="px-3 py-1.5 rounded-[4px] bg-surface-subtle hover:bg-surface-hover border border-border-subtle text-xs font-medium text-brand flex items-center gap-1.5 cursor-pointer transition-colors disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${isSyncing ? 'animate-spin' : ''}`} />
              <span>{isSyncing ? (isZh ? '同步中...' : 'Syncing...') : isZh ? '同步 95% 买入上限' : 'Sync 95% Ceilings'}</span>
            </button>
            <button
              type="button"
              onClick={onOpenValuationSettings}
              className="px-3 py-1.5 rounded-[4px] bg-surface border border-border-subtle hover:border-brand text-xs font-medium text-content-primary flex items-center gap-1.5 cursor-pointer transition-colors"
            >
              <Sliders className="w-3.5 h-3.5 text-brand" />
              <span className="font-mono">{valSettings.global_mos_pct}% MoS</span>
            </button>
            <button
              type="button"
              onClick={onOpenDiscord}
              className="px-3 py-1.5 rounded-[4px] bg-brand hover:bg-brand-hover text-white text-xs font-medium flex items-center gap-1.5 cursor-pointer transition-colors"
            >
              <Bell className="w-3.5 h-3.5" />
              <span>{t.discordButtonTitle}</span>
            </button>
          </div>
        </div>

        {/* 4-Card KPI Masthead */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-4">
          <div className="p-4 rounded bg-surface-subtle border border-border-subtle">
            <div className="flex items-center justify-between gap-1 text-xs text-content-muted font-medium">
              <span>{isZh ? '已追踪持仓总市值 (CAD)' : 'Tracked Portfolio Value (CAD)'}</span>
              <span className="font-mono text-content-muted">1 USD={fxRateCad.toFixed(3)} · {fxProvenance === 'FALLBACK_ESTIMATE' ? 'EST' : 'LIVE'}</span>
            </div>
            <div className="text-xl font-semibold font-mono text-content-primary mt-1">
              C${portfolioTotalValue.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div className={`text-xs font-mono mt-1 ${portfolioPnlDollar >= 0 ? 'text-positive' : 'text-negative'}`}>
              {portfolioPnlDollar >= 0 ? '+' : ''}C${portfolioPnlDollar.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ({portfolioPnlPct >= 0 ? '+' : ''}{portfolioPnlPct.toFixed(2)}%)
            </div>
          </div>

          <div className="p-4 rounded bg-surface-subtle border border-border-subtle">
            <div className="text-xs text-content-muted font-medium">
              {isZh ? '持仓风控保护盾' : 'Holdings Exit Guardrail'}
            </div>
            <div className="text-xl font-semibold font-mono text-content-primary mt-1">
              {holdings.length - holdingsAtRisk} / {holdings.length} {isZh ? '健康' : 'Safe'}
            </div>
            <div className={`text-xs mt-1 ${holdingsAtRisk > 0 ? 'text-brand font-semibold' : 'text-positive'}`}>
              {holdingsAtRisk > 0
                ? isZh
                  ? `${holdingsAtRisk} 只持仓接近或跌破证伪底线`
                  : `${holdingsAtRisk} near or below 200D floor`
                : isZh
                ? '全部持仓处于安全边际之上'
                : 'All holdings above exit floor'}
            </div>
          </div>

          <div className="p-4 rounded bg-surface-subtle border border-border-subtle">
            <div className="text-xs text-content-muted font-medium">
              {isZh ? '自选股右侧买点雷达' : 'Watchlist Right-Side Ready'}
            </div>
            <div className="text-xl font-semibold font-mono text-positive mt-1">
              {rightSideBuyReady} / {watchlistCount}
            </div>
            <div className="text-xs text-content-secondary mt-1">
              {isZh ? '满足价格 ≤ 买入线且处于右侧击球区' : 'At target price + Right-Side momentum'}
            </div>
          </div>

          <div className="p-4 rounded bg-surface-subtle border border-border-subtle">
            <div className="text-xs text-content-muted font-medium">
              {isZh ? '常规池深折扣挖掘' : 'Deep-Value Discoveries'}
            </div>
            <div className="text-xl font-semibold font-mono text-brand mt-1">
              {displayedOppsCount}
            </div>
            <div className="text-xs text-content-secondary mt-1">
              {isZh ? '当前折价 ≥10% 且未纳入自选股' : '≥10% below Buy Ceiling (Untracked)'}
            </div>
          </div>
        </div>
      </div>

    </>
  );
};
