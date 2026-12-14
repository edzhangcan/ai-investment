import React from 'react';
import { AlertTriangle, ShieldCheck, TrendingUp } from 'lucide-react';
import { KellyResult } from '../../types';

export interface SizingSummary {
  valid: boolean;
  recommendedShares: number;
  positionDollars: number;
  positionWeightPct: number;
  riskBudgetDollars: number;
  actualMaxLossDollars: number;
  actualAccountLossPct: number;
  stopDistPct: number;
  upsideDistPct: number;
  rewardToRisk: number;
  cappedByMaxPosition: boolean;
}

export interface SizingTicketPanelProps {
  loadedSymbol: string;
  currency: string;
  entryPrice: number;
  stopPrice: number;
  targetPrice: number;
  riskPerTradePct: number;
  maxPositionCapPct: number;
  sizing: SizingSummary;
  kellyData: KellyResult | null;
  setKellyOpen: (open: boolean) => void;
  setIsBuyInOpen: (open: boolean) => void;
  handleSaveWatchlistTarget: () => void;
  onSelectStock: (symbol: string) => void;
  isZh: boolean;
}

export const SizingTicketPanel: React.FC<SizingTicketPanelProps> = ({
  loadedSymbol,
  currency,
  entryPrice,
  stopPrice,
  targetPrice,
  riskPerTradePct,
  maxPositionCapPct,
  sizing,
  kellyData,
  setKellyOpen,
  setIsBuyInOpen,
  handleSaveWatchlistTarget,
  onSelectStock,
  isZh,
}) => (
        <div className="lg:col-span-5 prism-card p-6 flex flex-col justify-between space-y-5">
          <div className="space-y-4">
            <div className="prism-section-head flex items-center justify-between gap-2">
              <h2 className="text-base font-semibold text-content-primary font-editorial">
                {isZh ? '可执行交易执行单' : 'Plain-Language Order Ticket'}
              </h2>
              <button
                type="button"
                onClick={() => onSelectStock(loadedSymbol)}
                className="prism-badge-neutral font-mono hover:border-brand cursor-pointer"
              >
                ${loadedSymbol} ↗
              </button>
            </div>

            {!sizing.valid ? (
              <div className="p-4 rounded bg-warning-bg border border-warning-border text-xs text-warning-text flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>
                  {isZh
                    ? '止损价必须严格低于买入价（大于 0），才能为您计算安全买股数。'
                    : 'Stop-loss price must be lower than entry price to calculate risk-capped share count.'}
                </span>
              </div>
            ) : (
              <>
                <div className="p-5 rounded bg-positive-bg border border-positive-border space-y-2">
                  <div className="text-xs font-medium text-positive-text uppercase tracking-wider">
                    {isZh ? '建议安全买入股数' : 'Recommended Order Size'}
                  </div>
                  <div className="text-3xl font-semibold font-mono text-positive-text">
                    {sizing.recommendedShares} {isZh ? '股' : 'Shares'}
                  </div>
                  <div className="text-xs font-mono text-content-primary">
                    {isZh ? '总投入金额' : 'Order Cost'}: <strong>${sizing.positionDollars.toLocaleString(undefined, { maximumFractionDigits: 2 })} {currency}</strong> ({sizing.positionWeightPct.toFixed(1)}% {isZh ? '总资金' : 'of Account'})
                  </div>
                  <div className="text-xs text-content-secondary pt-1">
                    {sizing.cappedByMaxPosition
                      ? isZh
                        ? `已触发单票 ${maxPositionCapPct}% 上限封顶保护（防止单只股票过重）`
                        : `Capped cleanly by your ${maxPositionCapPct}% single-stock limit.`
                      : isZh
                      ? `由 ${riskPerTradePct}% 最大止损风险预算精确反推`
                      : `Sized directly by your ${riskPerTradePct}% stop-loss risk budget.`}
                  </div>
                </div>

                {/* Plain-Language Downside Survival Box */}
                <div className="p-4 rounded bg-surface-subtle border border-border-subtle space-y-1.5 text-xs">
                  <div className="font-semibold text-content-primary flex items-center gap-1.5">
                    <ShieldCheck className="w-4 h-4 text-positive" />
                    <span>{isZh ? '看错止损防爆仓检查' : 'Worst-Case Survival Check'}</span>
                  </div>
                  <p className="text-content-secondary font-editorial leading-relaxed">
                    {isZh ? (
                      <>
                        若 <strong>${loadedSymbol}</strong> 跌至止损位 <strong className="font-mono">${stopPrice.toFixed(2)}</strong>（-{sizing.stopDistPct.toFixed(1)}%），您的实际最大亏损严格锁定在{' '}
                        <strong className="font-mono text-negative">-${sizing.actualMaxLossDollars.toFixed(0)}</strong>（占总账户{' '}
                        <strong className="font-mono">{sizing.actualAccountLossPct.toFixed(2)}%</strong>），即便连续看错 5 次，账户仍保有{' '}
                        <strong className="font-mono">{(100 - sizing.actualAccountLossPct * 5).toFixed(1)}%</strong> 本金。
                      </>
                    ) : (
                      <>
                        If <strong>${loadedSymbol}</strong> hits your stop at <strong className="font-mono">${stopPrice.toFixed(2)}</strong> (-{sizing.stopDistPct.toFixed(1)}%), your loss is capped at{' '}
                        <strong className="font-mono text-negative">-${sizing.actualMaxLossDollars.toFixed(0)}</strong> (<strong className="font-mono">{sizing.actualAccountLossPct.toFixed(2)}%</strong> of account). Even 5 losing trades in a row preserve{' '}
                        <strong className="font-mono">{(100 - sizing.actualAccountLossPct * 5).toFixed(1)}%</strong> of capital.
                      </>
                    )}
                  </p>
                </div>

                {/* Visual Reward-to-Risk Ratio Bar */}
                <div className="p-4 rounded bg-surface-subtle border border-border-subtle space-y-2 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-content-primary flex items-center gap-1.5">
                      <TrendingUp className="w-4 h-4 text-brand" />
                      <span>{isZh ? '盈亏赔率比 (Reward : Risk)' : 'Reward : Risk Payoff Ratio'}</span>
                    </span>
                    <span
                      className={`font-mono ${
                        sizing.rewardToRisk >= 2
                          ? 'prism-badge-positive'
                          : sizing.rewardToRisk >= 1.5
                          ? 'prism-badge-warning'
                          : 'prism-badge-negative'
                      }`}
                    >
                      {sizing.rewardToRisk.toFixed(2)} : 1
                    </span>
                  </div>
                  <div className="flex items-center justify-between font-mono text-content-muted">
                    <span>Stop: -{sizing.stopDistPct.toFixed(1)}% (-${(entryPrice - stopPrice).toFixed(2)})</span>
                    <span>Target: +{sizing.upsideDistPct.toFixed(1)}% (+${Math.max(0, targetPrice - entryPrice).toFixed(2)})</span>
                  </div>
                  <div className="h-2 w-full bg-surface border border-border-subtle rounded-full overflow-hidden flex">
                    <div
                      className="bg-negative h-full"
                      style={{
                        width: `${Math.max(10, Math.min(75, (sizing.stopDistPct / Math.max(1, sizing.stopDistPct + sizing.upsideDistPct)) * 100))}%`,
                      }}
                    />
                    <div className="bg-positive h-full flex-1" />
                  </div>
                  {sizing.rewardToRisk < 1.5 && (
                    <p className="text-brand font-medium pt-0.5 font-editorial">
                      {isZh ? '赔率偏低 (< 1.5:1)：建议耐心等待更好回调价格再入场。' : 'Payoff < 1.5:1 — consider waiting for a deeper pullback entry.'}
                    </p>
                  )}
                </div>
              </>
            )}

            {/* Action Buttons */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-1">
              <button
                type="button"
                disabled={!sizing.valid || sizing.recommendedShares <= 0}
                onClick={() => setIsBuyInOpen(true)}
                className="py-2.5 px-3 rounded-[4px] bg-brand hover:bg-brand-hover text-white text-xs font-semibold cursor-pointer transition-colors disabled:opacity-40"
              >
                {isZh ? `记录买入 ${sizing.recommendedShares} 股至持仓` : `Log ${sizing.recommendedShares} Shares to Holdings`}
              </button>
              <button
                type="button"
                disabled={!sizing.valid}
                onClick={handleSaveWatchlistTarget}
                className="py-2.5 px-3 rounded-[4px] bg-surface border border-border-subtle hover:border-brand text-content-primary text-xs font-semibold cursor-pointer transition-colors disabled:opacity-40"
              >
                {isZh ? '保存买入目标至自选股' : 'Save Target to Watchlist'}
              </button>
            </div>
          </div>

          {/* Optional Collapsed Quant Disclosure */}
          <details
            onToggle={(e) => setKellyOpen((e.target as HTMLDetailsElement).open)}
            className="pt-3 border-t border-border-subtle text-xs text-content-muted"
          >
            <summary className="cursor-pointer font-medium hover:text-content-primary select-none">
              {isZh ? '选看：进阶凯利公式数学参考 (Quarter-Kelly Reference)' : 'Optional: View Quarter-Kelly Mathematical Reference'}
            </summary>
            <div className="mt-2 p-3 rounded bg-surface-subtle border border-border-subtle font-mono space-y-1 text-content-secondary">
              {kellyData ? (
                <>
                  <div>Payoff Ratio (b): {kellyData.payoff_ratio_b}x</div>
                  <div>Quarter-Kelly (f/4 @ 55% win): {kellyData.quarter_kelly_pct}%</div>
                  <div>Recommended Finite Cap: {kellyData.recommended_weight_pct}%</div>
                </>
              ) : (
                <div>Calculating reference...</div>
              )}
            </div>
          </details>
        </div>
);
