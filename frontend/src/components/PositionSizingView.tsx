import React, { Suspense, lazy, useState, useEffect, useMemo, useCallback, useRef } from 'react';
import {
  ArrowLeft,
  Calculator,
  CheckCircle2,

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
import { SizingInputsPanel } from './equity/SizingInputsPanel';
import { SizingTicketPanel } from './equity/SizingTicketPanel';
import { SleepTestGuardrailPanel } from './equity/SleepTestGuardrailPanel';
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
        <SizingInputsPanel
          currency={currency}
          setCurrency={setCurrency}
          accountCapital={accountCapital}
          setAccountCapital={setAccountCapital}
          trackedStocks={trackedStocks}
          tickerInput={tickerInput}
          setTickerInput={setTickerInput}
          loadingQuote={loadingQuote}
          loadTickerQuote={loadTickerQuote}
          entryPrice={entryPrice}
          setEntryPrice={setEntryPrice}
          stopPrice={stopPrice}
          setStopPrice={setStopPrice}
          targetPrice={targetPrice}
          setTargetPrice={setTargetPrice}
          tickerCurrency={tickerCurrency}
          fxRateUsdcad={fxRateUsdcad}
          suggested200Floor={suggested200Floor}
          riskPerTradePct={riskPerTradePct}
          setRiskPerTradePct={setRiskPerTradePct}
          maxPositionCapPct={maxPositionCapPct}
          setMaxPositionCapPct={setMaxPositionCapPct}
          isZh={isZh}
        />

        <SizingTicketPanel
          loadedSymbol={loadedSymbol}
          currency={currency}
          entryPrice={entryPrice}
          stopPrice={stopPrice}
          targetPrice={targetPrice}
          riskPerTradePct={riskPerTradePct}
          maxPositionCapPct={maxPositionCapPct}
          sizing={sizing}
          kellyData={kellyData}
          setKellyOpen={setKellyOpen}
          setIsBuyInOpen={setIsBuyInOpen}
          handleSaveWatchlistTarget={handleSaveWatchlistTarget}
          onSelectStock={onSelectStock}
          isZh={isZh}
        />
      </div>
      <SleepTestGuardrailPanel
        holdings={holdings}
        totalHoldingsDollars={totalHoldingsDollars}
        holdingsSharePct={holdingsSharePct}
        monthlyExpense={monthlyExpense}
        setMonthlyExpense={setMonthlyExpense}
        crashDropPct={crashDropPct}
        setCrashDropPct={setCrashDropPct}
        simulatedCrashDip={simulatedCrashDip}
        cashRunwayMonths={cashRunwayMonths}
        isZh={isZh}
      />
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
