import React from 'react';
import { StockTrackingItem } from '../../types';
import { DollarSign, RefreshCw, Search } from 'lucide-react';

export interface SizingInputsPanelProps {
  currency: 'USD' | 'CAD';
  setCurrency: (c: 'USD' | 'CAD') => void;
  accountCapital: number;
  setAccountCapital: (v: number) => void;
  trackedStocks: StockTrackingItem[];
  tickerInput: string;
  setTickerInput: (v: string) => void;
  loadingQuote: boolean;
  loadTickerQuote: (sym: string) => void;
  entryPrice: number;
  setEntryPrice: (v: number) => void;
  stopPrice: number;
  setStopPrice: (v: number) => void;
  targetPrice: number;
  setTargetPrice: (v: number) => void;
  tickerCurrency: 'USD' | 'CAD';
  fxRateUsdcad: number;
  suggested200Floor: number | null;
  riskPerTradePct: 0.5 | 1.0 | 2.0;
  setRiskPerTradePct: (v: 0.5 | 1.0 | 2.0) => void;
  maxPositionCapPct: number;
  setMaxPositionCapPct: (v: number) => void;
  isZh: boolean;
}

export const SizingInputsPanel: React.FC<SizingInputsPanelProps> = ({
  currency,
  setCurrency,
  accountCapital,
  setAccountCapital,
  trackedStocks,
  tickerInput,
  setTickerInput,
  loadingQuote,
  loadTickerQuote,
  entryPrice,
  setEntryPrice,
  stopPrice,
  setStopPrice,
  targetPrice,
  setTargetPrice,
  tickerCurrency: _tickerCurrency,
  fxRateUsdcad: _fxRateUsdcad,
  suggested200Floor,
  riskPerTradePct,
  setRiskPerTradePct,
  maxPositionCapPct,
  setMaxPositionCapPct,
  isZh,
}) => (
        <div className="lg:col-span-7 prism-card p-6 space-y-6">
          {/* Step 1: Account Capital */}
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-content-primary font-editorial flex items-center gap-2">
                <span className="prism-badge-brand font-mono">Step 1</span>
                <span>{isZh ? '您的总投资账户规模' : 'Your Total Account Size'}</span>
              </h2>
              <div className="flex items-center p-1 bg-surface-subtle border border-border-subtle rounded-[4px] text-xs font-mono">
                {(['USD', 'CAD'] as const).map((curr) => (
                  <button
                    key={curr}
                    type="button"
                    onClick={() => setCurrency(curr)}
                    className={`px-2.5 py-1 rounded-[4px] font-semibold cursor-pointer transition-colors ${
                      currency === curr ? 'bg-brand text-white' : 'text-content-muted'
                    }`}
                  >
                    {curr}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <div className="relative w-48">
                <DollarSign className="w-4 h-4 text-positive absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="number"
                  min="500"
                  step="500"
                  value={accountCapital}
                  onChange={(e) => setAccountCapital(Math.max(500, Number(e.target.value)))}
                  className="w-full bg-surface border border-border-subtle focus:border-brand rounded-[4px] pl-8 pr-3 py-2 text-sm font-mono font-semibold text-content-primary focus:outline-none"
                />
              </div>
              <div className="flex flex-wrap gap-1.5">
                {[5000, 10000, 25000, 50000, 100000, 250000].map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => setAccountCapital(preset)}
                    className={`px-2.5 py-1.5 rounded-[4px] text-xs font-mono font-semibold border cursor-pointer transition-colors ${
                      accountCapital === preset
                        ? 'prism-badge-positive'
                        : 'bg-surface-subtle text-content-secondary border-border-subtle hover:border-border-ink'
                    }`}
                  >
                    ${preset / 1000}k
                  </button>
                ))}
              </div>
            </div>
          </div>

          <hr className="border-border-subtle" />

          {/* Step 2: Pick Stock, Entry Price & Stop-Loss */}
          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-content-primary font-editorial flex items-center gap-2">
              <span className="prism-badge-brand font-mono">Step 2</span>
              <span>{isZh ? '选择股票与设定止损底线' : 'Pick Stock, Entry Price & Stop-Loss'}</span>
            </h2>

            <div className="flex flex-wrap items-center gap-2">
              {trackedStocks.length > 0 && (
                <select
                  value=""
                  onChange={(e) => {
                    if (e.target.value) {
                      setTickerInput(e.target.value);
                      loadTickerQuote(e.target.value);
                    }
                  }}
                  className="bg-surface border border-border-subtle rounded-[4px] px-3 py-2 text-xs text-content-primary cursor-pointer"
                >
                  <option value="">{isZh ? '从自选/持仓快速选择...' : 'Pick from Watchlist / Holdings...'}</option>
                  {trackedStocks.map((st) => (
                    <option key={st.symbol} value={st.symbol}>
                      ${st.symbol} — {st.company_name}
                    </option>
                  ))}
                </select>
              )}

              <div className="flex items-center gap-1.5">
                <input
                  type="text"
                  value={tickerInput}
                  onChange={(e) => setTickerInput(e.target.value.toUpperCase())}
                  onKeyDown={(e) => e.key === 'Enter' && loadTickerQuote(tickerInput)}
                  placeholder="NVDA, SHOP.TO..."
                  className="w-32 bg-surface border border-border-subtle focus:border-brand rounded-[4px] px-3 py-2 text-xs font-mono font-semibold text-content-primary focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => loadTickerQuote(tickerInput)}
                  disabled={loadingQuote}
                  className="px-3 py-2 rounded-[4px] bg-surface-subtle border border-border-subtle hover:border-brand text-xs font-medium text-content-primary flex items-center gap-1.5 cursor-pointer"
                >
                  {loadingQuote ? <RefreshCw className="w-3.5 h-3.5 animate-spin text-brand" /> : <Search className="w-3.5 h-3.5 text-brand" />}
                  <span>{isZh ? '同步现价与均线' : 'Load Live Quote'}</span>
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1">
              <div>
                <label className="block text-xs font-medium text-content-secondary mb-1">
                  {isZh ? `计划买入价 (${currency})` : `Entry Price (${currency})`}
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  value={entryPrice}
                  onChange={(e) => setEntryPrice(Math.max(0, parseFloat(e.target.value) || 0))}
                  className="w-full bg-surface border border-border-subtle focus:border-brand rounded-[4px] px-3 py-2 text-sm font-mono font-semibold text-content-primary focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-content-secondary mb-1">
                  {isZh ? `看错离场止损价 (${currency})` : `Stop-Loss Price (${currency})`}
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  value={stopPrice}
                  onChange={(e) => setStopPrice(Math.max(0, parseFloat(e.target.value) || 0))}
                  className="w-full bg-surface border border-border-subtle focus:border-brand rounded-[4px] px-3 py-2 text-sm font-mono font-semibold text-negative focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-content-secondary mb-1">
                  {isZh ? `预期目标价 (${currency})` : `Target Exit Price (${currency})`}
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  value={targetPrice}
                  onChange={(e) => setTargetPrice(Math.max(0, parseFloat(e.target.value) || 0))}
                  className="w-full bg-surface border border-border-subtle focus:border-brand rounded-[4px] px-3 py-2 text-sm font-mono font-semibold text-positive focus:outline-none"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-1.5 text-xs">
              <span className="text-content-muted mr-1">{isZh ? '快捷止损:' : 'Stop Presets:'}</span>
              {[
                { label: isZh ? '-5% 紧凑止损' : '-5% Tight', pct: 0.95 },
                { label: isZh ? '-8% 标准纪律' : '-8% Standard', pct: 0.92 },
                { label: isZh ? '-12% 宽松波动' : '-12% Wide', pct: 0.88 },
              ].map((st) => (
                <button
                  key={st.pct}
                  type="button"
                  onClick={() => entryPrice > 0 && setStopPrice(Number((entryPrice * st.pct).toFixed(2)))}
                  className="px-2.5 py-1 rounded-[4px] bg-surface-subtle border border-border-subtle hover:border-brand text-content-secondary cursor-pointer font-mono"
                >
                  {st.label}
                </button>
              ))}
              {suggested200Floor && suggested200Floor < entryPrice && (
                <button
                  type="button"
                  onClick={() => setStopPrice(suggested200Floor)}
                  className="px-2.5 py-1 rounded-[4px] bg-brand-bg border border-brand-border text-brand font-mono cursor-pointer"
                >
                  200D Floor (${suggested200Floor})
                </button>
              )}
            </div>
          </div>

          <hr className="border-border-subtle" />

          {/* Step 3: Max Acceptable Portfolio Loss & Position Cap */}
          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-content-primary font-editorial flex items-center gap-2">
              <span className="prism-badge-brand font-mono">Step 3</span>
              <span>{isZh ? '这笔交易看错时，总账户最多允许亏损多少？' : 'Max Portfolio Loss If This Trade Fails'}</span>
            </h2>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {([
                {
                  pct: 0.5 as const,
                  titleEn: 'Cautious (0.5%)',
                  titleZh: '谨慎防守 (0.5%)',
                  descEn: 'Ultra-gentle sleeping comfort',
                  descZh: '波动极小，适合试水建仓',
                },
                {
                  pct: 1.0 as const,
                  titleEn: 'Standard (1.0%)',
                  titleZh: '标准纪律 (1.0% · 推荐)',
                  descEn: 'Classic 1% risk-per-trade rule',
                  descZh: '机构经典 1% 风险守则',
                },
                {
                  pct: 2.0 as const,
                  titleEn: 'Conviction (2.0%)',
                  titleZh: '高把握度 (2.0%)',
                  descEn: 'Higher stake on top setups',
                  descZh: '仅用于极高确定性机会',
                },
              ]).map((opt) => {
                const maxUsd = ((accountCapital * opt.pct) / 100).toLocaleString(undefined, { maximumFractionDigits: 0 });
                const selected = riskPerTradePct === opt.pct;
                return (
                  <button
                    key={opt.pct}
                    type="button"
                    onClick={() => setRiskPerTradePct(opt.pct)}
                    className={`p-3.5 rounded-[6px] border text-left cursor-pointer transition-colors ${
                      selected
                        ? 'bg-brand-bg border-brand'
                        : 'bg-surface-subtle border-border-subtle hover:border-border-ink'
                    }`}
                  >
                    <div className="text-xs font-semibold text-content-primary">{isZh ? opt.titleZh : opt.titleEn}</div>
                    <div className="text-base font-mono font-semibold text-brand mt-1">Max -${maxUsd}</div>
                    <div className="text-xs text-content-muted mt-0.5 font-editorial">{isZh ? opt.descZh : opt.descEn}</div>
                  </button>
                );
              })}
            </div>

            <div className="flex flex-wrap items-center gap-2 pt-1 text-xs">
              <span className="text-content-muted">{isZh ? '单股仓位封顶保护:' : 'Single-Stock Max Cap:'}</span>
              {[
                { cap: 4, label: isZh ? '4% 卫星小仓' : '4% Satellite Cap' },
                { cap: 10, label: isZh ? '10% 标准上限' : '10% Standard Cap' },
                { cap: 15, label: isZh ? '15% 重仓上限' : '15% High Cap' },
                { cap: 20, label: isZh ? '20% 极限集中' : '20% Max' },
              ].map((c) => (
                <button
                  key={c.cap}
                  type="button"
                  onClick={() => setMaxPositionCapPct(c.cap)}
                  className={`px-2.5 py-1 rounded-[4px] font-mono border cursor-pointer transition-colors ${
                    maxPositionCapPct === c.cap
                      ? 'bg-brand text-white border-brand'
                      : 'bg-surface-subtle border-border-subtle text-content-secondary'
                  }`}
                >
                  {c.label}
                </button>
              ))}
            </div>
          </div>
        </div>
);
