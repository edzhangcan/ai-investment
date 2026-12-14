import React, { Suspense, lazy, useState, useEffect, useMemo, useCallback, useRef } from 'react';
import {
  ArrowLeft,
  Calculator,
  CheckCircle2,
  DollarSign,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  TrendingUp,
  AlertTriangle,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import {
  fetchWatchlistApi,
  fetchStockAnalysis,
  setStockBucketApi,
  calculateKellySizeApi,
  fetchLiveFxRateApi,
} from '../api/client';
import { StockTrackingItem, KellyResult } from '../types';
const BuyInHoldingModal = lazy(() => import('./BuyInHoldingModal').then((m) => ({ default: m.BuyInHoldingModal })));

interface PositionSizingViewProps {
  initialTicker?: string;
  onSelectStock: (symbol: string) => void;
  onBackToResearch: () => void;
  onWatchlistChange?: () => void;
}

const CAPITAL_STORAGE_KEY = 'prism_sizing_capital_v1';

/**
 * Beginner-Friendly Full-Page Position Sizing & Risk Planner (`PL-738.4`).
 * Replaces the complicated 4-tab Kelly/Monte Carlo modal with an intuitive 3-step trade sizer
 * + whole-portfolio concentration & market-drop sleep check.
 */
export const PositionSizingView: React.FC<PositionSizingViewProps> = ({
  initialTicker = 'NVDA',
  onSelectStock,
  onBackToResearch,
  onWatchlistChange,
}) => {
  const { language } = useLanguage();
  const isZh = language === 'zh';

  // Step 1: Account Capital
  const [accountCapital, setAccountCapital] = useState<number>(() => {
    if (typeof window !== 'undefined') {
      const saved = parseFloat(window.localStorage.getItem(CAPITAL_STORAGE_KEY) || '');
      if (!isNaN(saved) && saved >= 500) return saved;
    }
    return 25000;
  });
  const [currency, setCurrency] = useState<'USD' | 'CAD'>('CAD');
  const [tickerCurrency, setTickerCurrency] = useState<'USD' | 'CAD'>(() =>
    initialTicker.toUpperCase().endsWith('.TO') || initialTicker.toUpperCase().endsWith('.V') ? 'CAD' : 'USD'
  );
  const [fxRateUsdcad, setFxRateUsdcad] = useState<number>(1.368);

  // Step 2: Ticker & Price Anchor
  const [tickerInput, setTickerInput] = useState<string>(initialTicker.toUpperCase());
  const [loadedSymbol, setLoadedSymbol] = useState<string>(initialTicker.toUpperCase());
  const [companyName, setCompanyName] = useState<string>('');
  const [entryPrice, setEntryPrice] = useState<number>(135);
  const [stopPrice, setStopPrice] = useState<number>(124.2);
  const [suggested200Floor, setSuggested200Floor] = useState<number | null>(null);
  const [targetPrice, setTargetPrice] = useState<number>(165);
  const [loadingQuote, setLoadingQuote] = useState<boolean>(false);

  // Step 3: Risk Comfort & Max Position Cap
  const [riskPerTradePct, setRiskPerTradePct] = useState<0.5 | 1.0 | 2.0>(1.0);
  const [maxPositionCapPct, setMaxPositionCapPct] = useState<number>(10);

  // Portfolio Guardrail & Sleep Test
  const [trackedStocks, setTrackedStocks] = useState<StockTrackingItem[]>([]);
  const [monthlyExpense, setMonthlyExpense] = useState<number>(3500);
  const [crashDropPct, setCrashDropPct] = useState<15 | 25 | 40>(25);

  // Actions & Optional Kelly Reference
  const [isBuyInOpen, setIsBuyInOpen] = useState(false);
  const [saveToast, setSaveToast] = useState<string | null>(null);
  const [kellyOpen, setKellyOpen] = useState(false);
  const [kellyData, setKellyData] = useState<KellyResult | null>(null);
  const quoteAbortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (typeof window !== 'undefined' && accountCapital > 0) {
      window.localStorage.setItem(CAPITAL_STORAGE_KEY, String(accountCapital));
    }
  }, [accountCapital]);

  const loadTickerQuote = useCallback(
    async (sym: string) => {
      const clean = sym.trim().toUpperCase();
      if (!clean) return;
      quoteAbortRef.current?.abort();
      const ctrl = new AbortController();
      quoteAbortRef.current = ctrl;
      setLoadingQuote(true);
      try {
        const res = await fetchStockAnalysis(clean, language, ctrl.signal);
        const px = Number(res?.stock?.current_price ?? res?.pricing?.current_price ?? 0);
        if (px > 0) {
          setLoadedSymbol(clean);
          setCompanyName(res?.stock?.company_name || clean);
          setTickerCurrency(clean.endsWith('.TO') || clean.endsWith('.V') ? 'CAD' : 'USD');
          setEntryPrice(Number(px.toFixed(2)));

          const sma200 = Number((res as any)?.stock?.two_hundred_day_sma || 0);
          const floor = sma200 > 0 ? Number((sma200 * 0.97).toFixed(2)) : null;
          setSuggested200Floor(floor);

          // Use 200D floor if reasonable (3%–18% below entry); otherwise default -8% standard stop
          if (floor && floor < px * 0.97 && floor >= px * 0.82) {
            setStopPrice(floor);
          } else {
            setStopPrice(Number((px * 0.92).toFixed(2)));
          }

          const dcf = Number(res?.pricing?.dcf_fair_value || 0);
          setTargetPrice(dcf > px * 1.05 ? Number(dcf.toFixed(2)) : Number((px * 1.2).toFixed(2)));
        }
      } catch (e: any) {
        if (e?.name === 'AbortError') return;
        console.warn('Could not load live stock quote:', e);
      } finally {
        setLoadingQuote(false);
      }
    },
    [language]
  );

  useEffect(() => {
    fetchWatchlistApi('ALL')
      .then((list) => setTrackedStocks(list))
      .catch(() => {});
    fetchLiveFxRateApi(true, false)
      .then((fx) => {
        if (fx && Number(fx.rate) > 0.5) setFxRateUsdcad(Number(fx.rate));
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    const cleanInit = (initialTicker || 'NVDA').toUpperCase();
    setTickerInput(cleanInit);
    loadTickerQuote(cleanInit);
    return () => {
      quoteAbortRef.current?.abort();
    };
  }, [initialTicker, loadTickerQuote]);

  // Deterministic Beginner Sizing Calculation
  const sizing = useMemo(() => {
    const validInputs = entryPrice > 0 && stopPrice > 0 && stopPrice < entryPrice && accountCapital > 0;
    if (!validInputs) {
      return {
        valid: false,
        recommendedShares: 0,
        positionDollars: 0,
        positionWeightPct: 0,
        riskBudgetDollars: (accountCapital * riskPerTradePct) / 100,
        actualMaxLossDollars: 0,
        actualAccountLossPct: 0,
        stopDistPct: 0,
        upsideDistPct: 0,
        rewardToRisk: 0,
        cappedByMaxPosition: false,
      };
    }

    const fxToBase =
      tickerCurrency === currency
        ? 1.0
        : tickerCurrency === 'USD' && currency === 'CAD'
        ? fxRateUsdcad
        : 1.0 / Math.max(0.01, fxRateUsdcad);

    const riskBudgetDollars = accountCapital * (riskPerTradePct / 100);
    const riskPerShareNative = entryPrice - stopPrice;
    const riskPerShareInBase = riskPerShareNative * fxToBase;
    const entryInBase = entryPrice * fxToBase;
    const sharesRisk = Math.floor(riskBudgetDollars / riskPerShareInBase);
    const capDollars = accountCapital * (maxPositionCapPct / 100);
    const sharesCap = Math.floor(capDollars / entryInBase);

    const recommendedShares = Math.max(0, Math.min(sharesRisk, sharesCap));
    const cappedByMaxPosition = sharesCap < sharesRisk;
    const positionDollars = recommendedShares * entryInBase;
    const positionWeightPct = (positionDollars / accountCapital) * 100;
    const actualMaxLossDollars = recommendedShares * riskPerShareInBase;
    const actualAccountLossPct = (actualMaxLossDollars / accountCapital) * 100;
    const stopDistPct = (riskPerShareNative / entryPrice) * 100;
    const rewardPerShare = Math.max(0, targetPrice - entryPrice);
    const upsideDistPct = (rewardPerShare / entryPrice) * 100;
    const rewardToRisk = riskPerShareNative > 0 ? rewardPerShare / riskPerShareNative : 0;

    return {
      valid: true,
      recommendedShares,
      positionDollars,
      positionWeightPct,
      riskBudgetDollars,
      actualMaxLossDollars,
      actualAccountLossPct,
      stopDistPct,
      upsideDistPct,
      rewardToRisk,
      cappedByMaxPosition,
    };
  }, [accountCapital, entryPrice, stopPrice, targetPrice, riskPerTradePct, maxPositionCapPct, currency, tickerCurrency, fxRateUsdcad]);

  // Debounced (300ms) + AbortController Quarter-Kelly reference
  useEffect(() => {
    if (!kellyOpen || !sizing.valid) return;
    const ctrl = new AbortController();
    const timer = window.setTimeout(() => {
      calculateKellySizeApi(
        {
          win_prob: 0.55,
          upside_pct: Math.max(1, sizing.upsideDistPct || 20),
          stop_loss_pct: Math.max(0.5, sizing.stopDistPct || 8),
          kelly_fraction: 0.25,
          max_cap_pct: maxPositionCapPct,
        },
        ctrl.signal
      )
        .then((d) => {
          if (!ctrl.signal.aborted) setKellyData(d);
        })
        .catch(() => {});
    }, 300);
    return () => {
      window.clearTimeout(timer);
      ctrl.abort();
    };
  }, [kellyOpen, sizing.valid, sizing.upsideDistPct, sizing.stopDistPct, maxPositionCapPct]);

  const holdings = useMemo(() => trackedStocks.filter((s) => s.bucket === 'HOLDING'), [trackedStocks]);
  const totalHoldingsDollars = holdings.reduce((sum, h) => {
    const symU = String(h.symbol || '').toUpperCase().trim();
    const hCurr = symU.endsWith('.TO') || symU.endsWith('.V') ? 'CAD' : 'USD';
    const fxMult =
      hCurr === currency ? 1.0 : hCurr === 'USD' && currency === 'CAD' ? fxRateUsdcad : 1.0 / Math.max(0.01, fxRateUsdcad);
    const rawVal = h.total_value ?? (h.shares_held || 0) * (h.current_price || h.buy_in_price || 0);
    return sum + rawVal * fxMult;
  }, 0);
  const holdingsSharePct = accountCapital > 0 ? Math.min(100, (totalHoldingsDollars / accountCapital) * 100) : 0;
  const remainingCashDollars = Math.max(0, accountCapital - totalHoldingsDollars - sizing.positionDollars);
  const cashRunwayMonths = monthlyExpense > 0 ? remainingCashDollars / monthlyExpense : 0;
  const simulatedCrashDip = ((totalHoldingsDollars + sizing.positionDollars) * crashDropPct) / 100;

  const handleSaveWatchlistTarget = async () => {
    try {
      await setStockBucketApi({
        symbol: loadedSymbol,
        company_name: companyName || loadedSymbol,
        bucket: 'WATCHLIST',
        target_buy_price: entryPrice,
        target_sell_price: targetPrice > entryPrice ? targetPrice : undefined,
        portfolio_allocation_pct: Math.min(10, Math.max(1, Number(sizing.positionWeightPct.toFixed(1)) || 3)),
      });
      if (onWatchlistChange) onWatchlistChange();
      setSaveToast(
        isZh
          ? `已将 $${loadedSymbol} 目标买入价 $${entryPrice.toFixed(2)} 保存至自选股`
          : `Saved $${loadedSymbol} target buy $${entryPrice.toFixed(2)} to Watchlist.`
      );
      setTimeout(() => setSaveToast(null), 3500);
    } catch {
      setSaveToast(isZh ? '保存自选股失败' : 'Failed to save to Watchlist.');
    }
  };

  return (
    <div className="space-y-6">
      {/* Masthead */}
      <div className="prism-card p-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b-2 border-border-ink pb-4">
          <div className="flex items-start gap-3">
            <div className="p-2.5 rounded-[4px] bg-positive-bg text-positive border border-positive-border shrink-0">
              <Calculator className="w-5 h-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl md:text-2xl font-semibold text-content-primary font-editorial">
                  {isZh ? '仓位管理与风险预算规划 (新手友好版)' : 'Position Sizing & Risk Planner'}
                </h1>
                <span className="prism-badge-positive font-mono">3-Step Risk-First</span>
              </div>
              <p className="text-xs md:text-sm text-content-secondary font-editorial mt-1">
                {isZh
                  ? '不用懂复杂量化公式：先决定“万一我看错最多能接受亏多少钱”，再反推出严格安全的购买股数。'
                  : 'Skip complex quant math: pick your account size, entry/stop price, and max acceptable loss — get your exact whole-share order.'}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onBackToResearch}
            className="px-3.5 py-1.5 rounded-[4px] bg-surface border border-border-subtle hover:border-border-ink text-xs font-medium text-content-secondary hover:text-content-primary flex items-center gap-1.5 cursor-pointer transition-colors shrink-0"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>{isZh ? '返回投研主视图' : 'Back to Research'}</span>
          </button>
        </div>
      </div>

      {saveToast && (
        <div className="prism-badge-positive p-3.5 rounded-[4px] border text-xs font-semibold flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{saveToast}</span>
        </div>
      )}

      {/* Section 1: 3-Step Risk-First Single-Trade Sizer */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left 7 Cols: 3 Intuitive Steps */}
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

        {/* Right 5 Cols: Plain-Language Trade Execution Ticket */}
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
      </div>

      {/* Section 2: Whole-Portfolio Guardrail & Market Crash Sleep Check */}
      <div className="prism-card p-6 space-y-5">
        <div className="prism-section-head flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-positive" />
            <h2 className="text-base font-semibold text-content-primary font-editorial">
              {isZh ? '全局仓位安全带与暴跌安睡测试' : 'Portfolio Concentration Guardrail & Crash Sleep Check'}
            </h2>
          </div>
          <span className="prism-badge-neutral font-mono">{holdings.length} Active Holdings</span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-content-secondary">
                {isZh ? '当前已持有个股占总资金比例' : 'Tracked Individual Stock Exposure'}
              </span>
              <span className="font-mono font-semibold text-content-primary">
                ${totalHoldingsDollars.toLocaleString(undefined, { maximumFractionDigits: 0 })} ({holdingsSharePct.toFixed(1)}%)
              </span>
            </div>
            <div className="h-2.5 w-full bg-surface-subtle border border-border-subtle rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full ${holdingsSharePct > 35 ? 'bg-warning' : 'bg-positive'}`}
                style={{ width: `${Math.min(100, holdingsSharePct)}%` }}
              />
            </div>
            <p className="text-xs text-content-muted font-editorial leading-relaxed">
              {isZh
                ? `若遵循 80/20 稳健核心-卫星框架，建议将高波动个股合计控制在总资金的 20%–35% 以内，其余配置于宽基指数或短期国债现金护盾。`
                : `Following a disciplined Core-Satellite framework keeps individual stock picks buffered by broad index ETFs or T-Bill reserves.`}
            </p>
          </div>

          <div className="p-4 rounded bg-surface-subtle border border-border-subtle space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="text-content-secondary font-medium">{isZh ? '每月家庭支出 ($):' : 'Monthly Living Cost ($):'}</span>
                <input
                  type="number"
                  step="250"
                  min="250"
                  value={monthlyExpense}
                  onChange={(e) => setMonthlyExpense(Math.max(250, Number(e.target.value)))}
                  className="w-24 bg-surface border border-border-subtle rounded-[4px] px-2 py-1 font-mono text-content-primary"
                />
              </div>
              <div className="flex items-center gap-1 font-mono">
                {([15, 25, 40] as const).map((dd) => (
                  <button
                    key={dd}
                    type="button"
                    onClick={() => setCrashDropPct(dd)}
                    className={`px-2 py-1 rounded-[4px] border cursor-pointer ${
                      crashDropPct === dd ? 'bg-brand text-white border-brand' : 'bg-surface border-border-subtle text-content-secondary'
                    }`}
                  >
                    -{dd}%
                  </button>
                ))}
              </div>
            </div>

            <p className="text-content-secondary font-editorial leading-relaxed">
              {isZh ? (
                <>
                  假设市场突发 <strong className="font-mono text-negative">-{crashDropPct}%</strong> 暴跌，您的股票持仓加本次拟买仓位账面将暂时浮亏{' '}
                  <strong className="font-mono text-negative">-${simulatedCrashDip.toLocaleString(undefined, { maximumFractionDigits: 0 })}</strong>；剩余未占用现金储备可支撑约{' '}
                  <strong className="font-mono text-positive">{cashRunwayMonths.toFixed(1)} 个月</strong> 家庭开支，确保您不必在底部割肉。
                </>
              ) : (
                <>
                  If the market drops <strong className="font-mono text-negative">-{crashDropPct}%</strong>, existing holdings + this new order face a temporary{' '}
                  <strong className="font-mono text-negative">-${simulatedCrashDip.toLocaleString(undefined, { maximumFractionDigits: 0 })}</strong> paper dip while your unallocated reserve covers{' '}
                  <strong className="font-mono text-positive">{cashRunwayMonths.toFixed(1)} months</strong> of living expenses.
                </>
              )}
            </p>
          </div>
        </div>
      </div>

      {isBuyInOpen && (
        <Suspense fallback={null}>
          <BuyInHoldingModal
            isOpen={isBuyInOpen}
            onClose={() => setIsBuyInOpen(false)}
            symbol={loadedSymbol}
            companyName={companyName || loadedSymbol}
            currentPrice={entryPrice}
            initialShares={sizing.recommendedShares > 0 ? sizing.recommendedShares : undefined}
            onSuccess={() => {
              fetchWatchlistApi('ALL').then((list) => setTrackedStocks(list)).catch(() => {});
              if (onWatchlistChange) onWatchlistChange();
              setSaveToast(
                isZh
                  ? `已将 ${sizing.recommendedShares} 股 $${loadedSymbol} 写入真实持仓。`
                  : `Logged ${sizing.recommendedShares} shares of $${loadedSymbol} to Holdings.`
              );
              setTimeout(() => setSaveToast(null), 4000);
            }}
          />
        </Suspense>
      )}
    </div>
  );
};
