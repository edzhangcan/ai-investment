import React, { useState, useEffect, useCallback } from 'react';
import {
  Clock,
  ShieldCheck,
  RefreshCw,
  Layers,
  BookOpen,
  CheckCircle2,
  XCircle,
  PauseCircle,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { BilingualHoverCard } from './BilingualHoverCard';
import {
  TooBusyTrackSelector,
  TooBusyVerdictAndTimeline,
  TooBusyKeySignalsChecklist,
} from './too-busy/TooBusyBeginnerSections';
import { TooBusyCrossBorderAndMatrix } from './too-busy/TooBusyCrossBorderAndMatrix';
import { TooBusyRebalanceAndBacktest } from './too-busy/TooBusyRebalanceAndBacktest';
import {
  fetchTooBusyRegimeApi,
  fetchTooBusyCrossBorderDuetApi,
  calculateTooBusyTicketApi,
  fetchTooBusyBacktestApi,
} from '../api/client';
import {
  TooBusyRegimeResponse,
  TooBusyRebalanceResponse,
  TooBusyBacktestResponse,
  TooBusyCrossBorderDuet,
  TooBusyStrategyMode,
  TooBusyRebalancePayload,
} from '../types';

export const TOO_BUSY_STORAGE_KEY = 'too_busy_portfolio_state_v1';
const AUTO_POLL_MS = 60_000;

export const getStoredTooBusyState = (): TooBusyRebalancePayload => {
  const defaults: TooBusyRebalancePayload = {
    strategy_mode: 'TOO_BUSY_LONG_ONLY',
    market: 'US',
    account_type: 'ROTH_IRA',
    has_usd_subaccount: true,
    cash_balance: 1500,
    current_long_shares: 60,
    current_short_shares: 0,
    current_cash_etf_shares: 20,
    hysteresis_pct: 10,
    opened_intraday_today: false,
  };
  if (typeof window === 'undefined') return defaults;
  try {
    const raw = window.localStorage.getItem(TOO_BUSY_STORAGE_KEY);
    if (!raw) return defaults;
    return { ...defaults, ...JSON.parse(raw) };
  } catch {
    return defaults;
  }
};

/**
 * Top-level orchestrator for Standalone "Too Busy" 10-Minute EOD Index Navigation (Tab 5).
 * Manages live market polling, on-demand cache-busted refresh, beginner Plain-Talk state,
 * and composes modular beginner, cross-border, rebalance, and backtest cards.
 */
export const TooBusyView: React.FC = () => {
  const { language } = useLanguage();
  const isZh = language === 'zh';
  const initialStored = getStoredTooBusyState();

  const [strategyMode, setStrategyMode] = useState<TooBusyStrategyMode>(initialStored.strategy_mode);
  const [market, setMarket] = useState<'US' | 'CA'>(initialStored.market);
  const [horizon, setHorizon] = useState<'16Y_POST_2010' | '40Y_FULL_1986' | '5Y_RECENT'>('16Y_POST_2010');
  const [plainTalkOn, setPlainTalkOn] = useState<boolean>(true);
  const [refreshingLive, setRefreshingLive] = useState<boolean>(false);

  const [regimeData, setRegimeData] = useState<TooBusyRegimeResponse | null>(null);
  const [ticketData, setTicketData] = useState<TooBusyRebalanceResponse | null>(null);
  const [backtestData, setBacktestData] = useState<TooBusyBacktestResponse | null>(null);
  const [duetData, setDuetData] = useState<TooBusyCrossBorderDuet | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [calcLoading, setCalcLoading] = useState<boolean>(false);

  // Small-Account (<$10K) Rebalance Calculator Form State
  const [accountType, setAccountType] = useState<'ROTH_IRA' | 'TFSA' | 'RRSP' | 'TAXABLE'>(initialStored.account_type);
  const [hasUsdSubaccount] = useState<boolean>(initialStored.has_usd_subaccount);
  const [cashBalance, setCashBalance] = useState<string>(String(initialStored.cash_balance));
  const [longShares, setLongShares] = useState<string>(String(initialStored.current_long_shares));
  const [shortShares, setShortShares] = useState<string>(String(initialStored.current_short_shares));
  const [cashEtfShares, setCashEtfShares] = useState<string>(String(initialStored.current_cash_etf_shares));
  const [hysteresisPct, setHysteresisPct] = useState<string>(String(initialStored.hysteresis_pct));
  const [openedIntradayToday] = useState<boolean>(initialStored.opened_intraday_today);

  // Cross-Border Two-Account Barbell Calculator State
  const [usdCapInput, setUsdCapInput] = useState<string>('4000');
  const [cadCapInput, setCadCapInput] = useState<string>('4000');
  const [duetLoading, setDuetLoading] = useState<boolean>(false);
  const [selectedSubId, setSelectedSubId] = useState<string | null>(null);
  const [simulatedSubId, setSimulatedSubId] = useState<string | null>(null);

  const buildPayload = useCallback(
    (forceRefresh = false): TooBusyRebalancePayload => ({
      strategy_mode: strategyMode,
      market,
      account_type: accountType,
      has_usd_subaccount: hasUsdSubaccount,
      cash_balance: Math.max(0, parseFloat(cashBalance) || 0),
      current_long_shares: Math.max(0, parseInt(longShares, 10) || 0),
      current_short_shares: Math.max(0, parseInt(shortShares, 10) || 0),
      current_cash_etf_shares: Math.max(0, parseInt(cashEtfShares, 10) || 0),
      hysteresis_pct: Math.max(0, parseFloat(hysteresisPct) || 10),
      opened_intraday_today: openedIntradayToday,
      lang: language,
      use_live: true,
      force_refresh: forceRefresh,
    }),
    [strategyMode, market, accountType, hasUsdSubaccount, cashBalance, longShares, shortShares, cashEtfShares, hysteresisPct, openedIntradayToday, language]
  );

  useEffect(() => {
    try {
      window.localStorage.setItem(TOO_BUSY_STORAGE_KEY, JSON.stringify(buildPayload()));
    } catch {
      // Ignore storage quota errors
    }
  }, [buildPayload]);

  const loadAll = useCallback(
    async (forceRefresh = false) => {
      if (forceRefresh) {
        setRefreshingLive(true);
      } else if (!regimeData) {
        setLoading(true);
      }

      try {
        // 1. Fetch /regime first and update top strategy + S1-S7 cards immediately
        const reg = await fetchTooBusyRegimeApi(strategyMode, market, language, forceRefresh);
        setRegimeData(reg);
        setSimulatedSubId(null);

        // 2. Reuse the warmed backend cache (force_refresh=false) for secondary panels so mode switches never stall
        const payload = buildPayload(false);
        const usdVal = Math.max(0, parseFloat(usdCapInput) || 0);
        const cadVal = Math.max(0, parseFloat(cadCapInput) || 0);

        const [btRes, tktRes, duetRes] = await Promise.allSettled([
          fetchTooBusyBacktestApi(horizon, strategyMode, payload.hysteresis_pct, language, false),
          calculateTooBusyTicketApi(payload),
          fetchTooBusyCrossBorderDuetApi(usdVal, cadVal, language, false),
        ]);
        if (btRes.status === 'fulfilled') setBacktestData(btRes.value);
        if (tktRes.status === 'fulfilled') setTicketData(tktRes.value);
        if (duetRes.status === 'fulfilled') setDuetData(duetRes.value);
      } catch (err) {
        console.error('TooBusyView load error:', err);
      } finally {
        setLoading(false);
        setRefreshingLive(false);
      }
    },
    [strategyMode, market, horizon, language, usdCapInput, cadCapInput, buildPayload]
  );

  // Switch strategyMode / market / horizon / language using warm cache for instant (<50ms) UI response
  useEffect(() => {
    loadAll(false);
  }, [strategyMode, market, horizon, language]);

  const handleSimulateSubStrategy = async (subId: string, simLongPct: number, simShortPct: number) => {
    setSelectedSubId(subId);
    setSimulatedSubId(subId);
    setCalcLoading(true);
    try {
      const payload: TooBusyRebalancePayload = {
        ...buildPayload(false),
        override_target_long_pct: simLongPct,
        override_target_short_pct: simShortPct,
      };
      const tkt = await calculateTooBusyTicketApi(payload);
      setTicketData(tkt);
    } catch (err) {
      console.error('Sub-strategy ticket simulation error:', err);
    } finally {
      setCalcLoading(false);
    }
  };

  const handleResetSimulation = async () => {
    setSimulatedSubId(null);
    setCalcLoading(true);
    try {
      const tkt = await calculateTooBusyTicketApi(buildPayload(false));
      setTicketData(tkt);
    } catch (err) {
      console.error('Reset simulation error:', err);
    } finally {
      setCalcLoading(false);
    }
  };

  // Keep live market data fresh every 60s and whenever the user focuses/returns to the tab (even across overnight sessions)
  useEffect(() => {
    const handleVisibilityOrFocus = () => {
      if (document.visibilityState === 'visible') {
        loadAll(true);
      }
    };
    const id = window.setInterval(handleVisibilityOrFocus, AUTO_POLL_MS);
    window.addEventListener('focus', handleVisibilityOrFocus);
    document.addEventListener('visibilitychange', handleVisibilityOrFocus);
    return () => {
      window.clearInterval(id);
      window.removeEventListener('focus', handleVisibilityOrFocus);
      document.removeEventListener('visibilitychange', handleVisibilityOrFocus);
    };
  }, [loadAll]);

  const handleRecalculateTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    setCalcLoading(true);
    try {
      const tkt = await calculateTooBusyTicketApi(buildPayload(true));
      setTicketData(tkt);
    } catch (err) {
      console.error('Ticket recalculate error:', err);
    } finally {
      setCalcLoading(false);
    }
  };

  const handleRecalculateDuet = async (e: React.FormEvent) => {
    e.preventDefault();
    setDuetLoading(true);
    try {
      const usdVal = Math.max(0, parseFloat(usdCapInput) || 0);
      const cadVal = Math.max(0, parseFloat(cadCapInput) || 0);
      const res = await fetchTooBusyCrossBorderDuetApi(usdVal, cadVal, language, true);
      setDuetData(res);
    } catch (err) {
      console.error('Cross-border duet recalculate error:', err);
    } finally {
      setDuetLoading(false);
    }
  };

  if (loading && !regimeData) {
    return (
      <div className="prism-card p-10 flex flex-col items-center justify-center gap-3 text-content-muted">
        <RefreshCw className="w-6 h-6 animate-spin text-brand" />
        <p className="text-xs font-medium">
          {isZh ? '正在实时拉取今日 ^NDX 价格并计算尾盘 (15:50 EST) 信号...' : 'Fetching live ^NDX market quote and computing 15:50 EST EOD signals...'}
        </p>
      </div>
    );
  }

  if (!regimeData) return null;

  const { vehicles, features, data_freshness, beginner_decision_guide, equivalent_etf_matrix } = regimeData;

  return (
    <div className="space-y-6">
      {/* Section 1: Top Live Freshness Header, Plain-Talk Toggle & Risk Track Selector */}
      <div className="prism-card p-6">
        <div className="prism-section-head space-y-4">
          {/* Top Control Strip: Identity, Live Sync & Settings Toggles */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="prism-badge-brand text-xs flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5" />
                <span>{isZh ? '尾盘看板 · 每日10分钟助手' : 'EOD Kanban · 10-Min EOD Assistant'}</span>
              </span>

              {data_freshness && (
                <span
                  className={`text-xs flex items-center gap-1.5 ${
                    data_freshness.is_live_intraday ? 'prism-badge-positive' : 'prism-badge-warning'
                  }`}
                >
                  <span aria-hidden="true">●</span>
                  <span>
                    {data_freshness.is_live_intraday ? (isZh ? '实时行情已同步' : 'LIVE YAHOO ^NDX') : (isZh ? '离线模拟基准' : 'OFFLINE FALLBACK')} · {data_freshness.last_updated_est}
                  </span>
                </span>
              )}

              <button
                type="button"
                onClick={() => loadAll(true)}
                disabled={refreshingLive}
                className="px-2.5 py-1 rounded bg-surface-subtle hover:bg-surface-hover border border-border-subtle text-xs font-medium text-content-primary flex items-center gap-1.5 cursor-pointer transition-colors"
              >
                <RefreshCw className={`w-3 h-3 text-brand ${refreshingLive ? 'animate-spin' : ''}`} />
                <span>{refreshingLive ? (isZh ? '刷新中...' : 'Refreshing...') : (isZh ? '立即刷新实时行情' : 'Refresh Live Prices')}</span>
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-2.5 shrink-0">
              <button
                type="button"
                onClick={() => setPlainTalkOn((prev) => !prev)}
                className={`px-3 py-1.5 rounded text-xs font-medium border flex items-center gap-1.5 cursor-pointer transition-colors ${
                  plainTalkOn
                    ? 'bg-positive text-white border-positive'
                    : 'bg-surface-subtle text-content-secondary border-border-subtle hover:text-content-primary'
                }`}
              >
                <BookOpen className="w-3.5 h-3.5" />
                <span>
                  {isZh
                    ? `新手大白话+生活比喻: ${plainTalkOn ? '已开启' : '已关闭'}`
                    : `Beginner Plain-Talk Guide: ${plainTalkOn ? 'ON' : 'OFF'}`}
                </span>
              </button>

              <div className="flex items-center bg-surface-subtle p-1 rounded border border-border-subtle text-xs font-mono">
                {(['US', 'CA'] as const).map((mkt) => (
                  <button
                    key={mkt}
                    type="button"
                    onClick={() => setMarket(mkt)}
                    className={`px-3 py-1.5 rounded font-medium cursor-pointer transition-colors ${
                      market === mkt ? 'bg-brand text-white' : 'text-content-secondary hover:text-content-primary'
                    }`}
                  >
                    {mkt === 'US' ? 'US (TQQQ / SQQQ / SGOV)' : 'CA (HQU.TO / HQD.TO / CASH.TO)'}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Full-Width Daily 15:50 EST Index Navigator Headline, Signal Basis & Live NQ=F Strip */}
          <div className="w-full space-y-2.5">
            <h2 className="text-xl md:text-2xl font-semibold text-content-primary flex flex-wrap items-center gap-2">
              <BilingualHoverCard termKey="EOD_1550_Window">
                <span>
                  {isZh
                    ? '每日 15:50 尾盘指数导航系统 (今日现价 → 明天持仓)'
                    : 'Daily 15:50 EST Index Navigator (Today Live Check → Tomorrow Ride)'}
                </span>
              </BilingualHoverCard>
            </h2>
            <p className="text-xs md:text-sm text-content-secondary leading-relaxed">
              {isZh ? data_freshness?.signal_basis_zh : data_freshness?.signal_basis_en}
            </p>
            {regimeData.after_hours_futures && Math.abs(regimeData.after_hours_futures.futures_change_pct) >= 0.25 && (
              <div
                className={`w-full px-3.5 py-2.5 rounded border text-xs font-medium flex flex-wrap items-center gap-2.5 ${
                  regimeData.after_hours_futures.squeeze_warning_active
                    ? 'bg-warning-bg border-warning-border text-warning-text'
                    : 'bg-positive-bg border-positive-border text-positive-text'
                }`}
              >
                <BilingualHoverCard termKey="NQ_Futures">
                  <span className="prism-badge-brand text-xs">
                    NQ=F LIVE
                  </span>
                </BilingualHoverCard>
                <span>
                  {isZh ? regimeData.after_hours_futures.warning_zh : regimeData.after_hours_futures.warning_en}
                </span>
              </div>
            )}
          </div>
        </div>

        <TooBusyTrackSelector
          strategyMode={strategyMode}
          onSelectMode={setStrategyMode}
          guide={beginner_decision_guide}
          isZh={isZh}
        />
      </div>

      {/* Section 2: Unmistakable Action Verdict + 3:50 PM Timeline + 4 Key Signals */}
      <TooBusyVerdictAndTimeline
        guide={beginner_decision_guide}
        asOfDate={regimeData.as_of_date}
        executionClock={regimeData.execution_clock}
        vehicles={vehicles}
        targetLongPct={regimeData.target_long_pct}
        targetShortPct={regimeData.target_short_pct}
        targetCashPct={regimeData.target_cash_pct}
        plainTalkOn={plainTalkOn}
        isZh={isZh}
      />

      <TooBusyKeySignalsChecklist
        signals={beginner_decision_guide?.key_signals_checklist || []}
        plainTalkOn={plainTalkOn}
        isZh={isZh}
      />

      {/* Section 3: Portfolio Target Cards & Underlying ^NDX Signal Telemetry */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-7 prism-card p-6 flex flex-col justify-between">
          <div>
            <div className="prism-section-head flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-content-primary">
                {isZh ? '今日 15:50 EST 尾盘目标仓位指令' : "Today's 15:50 EST Target Portfolio Allocation"}
              </h3>
              <span className="prism-badge-brand text-xs">
                {isZh ? regimeData.regime_label_zh : regimeData.regime_label_en}
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 my-4">
              <div className="p-4 rounded bg-positive-bg border border-positive-border">
                <div className="text-xs font-medium text-positive-text mb-1">
                  <BilingualHoverCard termKey="TQQQ_ETF">
                    <span>{isZh ? `进攻多头 (${vehicles.long_etf})` : `Growth Long (${vehicles.long_etf})`}</span>
                  </BilingualHoverCard>
                </div>
                <div className="text-3xl font-semibold text-positive-text font-mono">
                  {regimeData.target_long_pct}%
                </div>
                <div className="text-xs text-content-secondary mt-1 font-mono">
                  {vehicles.long_etf}: ${regimeData.live_etf_prices[vehicles.long_etf]?.toFixed(2)} ({vehicles.leverage}x)
                </div>
              </div>

              <div className="p-4 rounded bg-surface-subtle border border-border-strong">
                <div className="text-xs font-medium text-content-primary mb-1">
                  <BilingualHoverCard termKey="SGOV_TBill">
                    <span>{isZh ? `国债现金护盾 (${vehicles.cash_etf})` : `T-Bill Cash Shield (${vehicles.cash_etf})`}</span>
                  </BilingualHoverCard>
                </div>
                <div className="text-3xl font-semibold text-content-primary font-mono">
                  {regimeData.target_cash_pct}%
                </div>
                <div className="text-xs text-content-muted mt-1 font-mono">
                  {vehicles.cash_etf}: ${regimeData.live_etf_prices[vehicles.cash_etf]?.toFixed(2)} (~4.5% Yield)
                </div>
              </div>

              <div className={`p-4 rounded border ${
                regimeData.target_short_pct > 0
                  ? 'bg-brand-bg border-brand-border'
                  : 'bg-surface-subtle border-border-subtle'
              }`}>
                <div className={`text-xs font-medium mb-1 ${regimeData.target_short_pct > 0 ? 'text-brand-text' : 'text-content-muted'}`}>
                  <BilingualHoverCard termKey="SQQQ_ETF">
                    <span>{isZh ? `反向做空 (${vehicles.short_etf})` : `Inverse Short (${vehicles.short_etf})`}</span>
                  </BilingualHoverCard>
                </div>
                <div className={`text-3xl font-semibold font-mono ${regimeData.target_short_pct > 0 ? 'text-brand-text' : 'text-content-secondary'}`}>
                  {regimeData.target_short_pct}%
                </div>
                <div className="text-xs text-content-muted mt-1 font-mono">
                  {strategyMode !== 'TOO_BUSY_DUAL'
                    ? (isZh ? `双工模式今日: ${regimeData.would_allocate_short_pct || 0}%` : `Dual Mode: ${regimeData.would_allocate_short_pct || 0}%`)
                    : `${vehicles.short_etf}: $${regimeData.live_etf_prices[vehicles.short_etf]?.toFixed(2)}`}
                </div>
              </div>
            </div>
          </div>

          <div className="p-3 rounded bg-surface-subtle border border-border-subtle text-xs text-content-secondary flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-positive shrink-0" />
            <BilingualHoverCard termKey="PDT_Exemption">
              <span>{isZh ? regimeData.pdt_exemption_note_zh : regimeData.pdt_exemption_note_en}</span>
            </BilingualHoverCard>
          </div>
        </div>

        <div className="lg:col-span-5 prism-card p-6">
          <div className="prism-section-head flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-content-primary">
              <BilingualHoverCard termKey="NDXIndex">
                <span>{isZh ? '底层无杠杆纳指100 (^NDX) 核心指标' : 'Underlying Nasdaq-100 (^NDX) Telemetry'}</span>
              </BilingualHoverCard>
            </h3>
            <div className="flex items-center gap-2">
              <span className="text-sm font-semibold font-mono text-content-primary">
                ^NDX: {features.current_close.toLocaleString()}
              </span>
              <span
                className={`text-xs ${
                  features.roc_1_pct >= 0 ? 'prism-badge-positive' : 'prism-badge-negative'
                }`}
              >
                {features.roc_1_pct >= 0 ? `+${features.roc_1_pct}%` : `${features.roc_1_pct}%`}
                {features.previous_close ? ` (vs ${features.previous_close.toLocaleString()})` : ''}
              </span>
            </div>
          </div>

          <div className="divide-y divide-border-subtle text-xs">
            <div className="prism-ledger-row flex items-center justify-between gap-2">
              <div className="text-content-secondary font-medium">
                <BilingualHoverCard termKey="SMA50_Trend"><span>50D SMA / Extension</span></BilingualHoverCard>
              </div>
              <div className="font-mono font-medium text-content-primary">
                {features.sma_50.toLocaleString()} ({features.ext_50_pct >= 0 ? `+${features.ext_50_pct}%` : `${features.ext_50_pct}%`})
              </div>
            </div>
            <div className="prism-ledger-row flex items-center justify-between gap-2">
              <div className="text-content-secondary font-medium">
                <BilingualHoverCard termKey="SMA250_Trend"><span>250D SMA / Extension</span></BilingualHoverCard>
              </div>
              <div className="font-mono font-medium text-content-primary">
                {features.sma_250.toLocaleString()} ({features.ext_250_pct >= 0 ? `+${features.ext_250_pct}%` : `${features.ext_250_pct}%`})
              </div>
            </div>
            <div className="prism-ledger-row flex items-center justify-between gap-2">
              <div className="text-content-secondary font-medium">
                <BilingualHoverCard termKey="Velocity_ROC"><span>Velocity ROC(10D) / dROC(5D)</span></BilingualHoverCard>
              </div>
              <div className="font-mono font-medium text-content-primary">
                {features.roc_10_pct >= 0 ? `+${features.roc_10_pct}%` : `${features.roc_10_pct}%`} / Δ {features.d_roc_5_pct >= 0 ? `+${features.d_roc_5_pct}%` : `${features.d_roc_5_pct}%`}
              </div>
            </div>
            <div className="prism-ledger-row flex items-center justify-between gap-2">
              <div className="text-content-secondary font-medium">
                <BilingualHoverCard termKey="Wilder_RSI"><span>Wilder RSI(5) / RSI(10)</span></BilingualHoverCard>
              </div>
              <div className="font-mono font-medium text-content-primary">
                {features.rsi_5.toFixed(1)} / {features.rsi_10.toFixed(1)}
              </div>
            </div>
            {features.ema_10 !== undefined && features.rvol_10_pct !== undefined && (
              <div className="pt-2.5 flex items-center justify-between gap-2">
                <div className="text-content-secondary font-medium flex flex-wrap items-center gap-1.5">
                  <BilingualHoverCard termKey="EMA10_Trend">
                    <span>{isZh ? '10日均线' : '10D EMA'}</span>
                  </BilingualHoverCard>
                  <span>/</span>
                  <BilingualHoverCard termKey="RVol10_Gate">
                    <span>{isZh ? '10日波动率 (<=52%门禁)' : '10D Realized Vol (<=52% Gate)'}</span>
                  </BilingualHoverCard>
                </div>
                <div className="font-mono font-medium flex items-center gap-2">
                  <span className="text-content-primary">${features.ema_10.toLocaleString()}</span>
                  <span className={features.rvol_10_pct <= 52.0 ? 'prism-badge-positive' : 'prism-badge-warning'}>
                    RVol {features.rvol_10_pct.toFixed(1)}%
                  </span>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Section 4: Sub-Strategies S1-S7 Breakdown (Interactive with Top Strategy & Rebalance Calculator) */}
      <div className="prism-card p-6 space-y-4">
        <div className="prism-section-head flex flex-col lg:flex-row lg:items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Layers className="w-4 h-4 text-brand" />
              <h3 className="text-base font-semibold text-content-primary">
                {isZh ? '核心 7 大子规则联动归因与沙盘推演 (S1–S7)' : 'Interactive Sub-Strategy Attribution Breakdown (S1–S7)'}
              </h3>
              <span className="prism-badge-neutral text-xs">
                {market} · {strategyMode === 'TOO_BUSY_DUAL'
                  ? (isZh ? `激进双向 (${vehicles.leverage}x ${vehicles.long_etf}/${vehicles.short_etf})` : `Dual Attack (${vehicles.leverage}x ${vehicles.long_etf}/${vehicles.short_etf})`)
                  : strategyMode === 'CORE_1X'
                    ? (isZh ? `1倍无杠杆 (${vehicles.long_etf}/${vehicles.cash_etf})` : `1x Core (${vehicles.long_etf}/${vehicles.cash_etf})`)
                    : (isZh ? `稳健长多护盾 (${vehicles.leverage}x ${vehicles.long_etf}/${vehicles.cash_etf})` : `Long-Only Shield (${vehicles.leverage}x ${vehicles.long_etf}/${vehicles.cash_etf})`)}
              </span>
            </div>
            <p className="text-xs text-content-muted mt-1">
              {isZh
                ? '点击任意子规则卡片可查看距离明日触发还差多少点，或一键将该规则代入下方 <$10K 调仓计算器进行沙盘预演。'
                : 'Click any S1–S7 card to inspect its exact next-session trigger distance or simulate its allocation in the <$10K Rebalance Calculator below.'}
            </p>
          </div>

          {/* Live Attribution Formula Pill linking S1-S7 directly to the Top Strategy Target */}
          <div className="p-3 rounded bg-surface-subtle border border-border-subtle text-xs font-mono flex flex-wrap items-center gap-2">
            <span className="font-semibold text-content-secondary">
              {isZh ? '实时归因公式:' : 'Live Attribution:'}
            </span>
            <span className="prism-badge-positive text-xs">
              Long (S1–S4) = {regimeData.target_long_pct}% {vehicles.long_etf}
            </span>
            {strategyMode === 'TOO_BUSY_DUAL' ? (
              <>
                <span>+</span>
                <span className="prism-badge-brand text-xs">
                  Short (S6–S7) = {regimeData.target_short_pct}% {vehicles.short_etf}
                </span>
              </>
            ) : (
              <span className="prism-badge-warning text-xs">
                {isZh ? '做空已关闭 (S6–S7 Off)' : 'Shorts Disabled (S6–S7 Off)'}
              </span>
            )}
            <span>→</span>
            <span className="prism-badge-neutral text-xs font-semibold text-content-primary">
              Shield = {regimeData.target_cash_pct}% {vehicles.cash_etf}
            </span>
          </div>
        </div>

        {/* Interactive Selected Rule Inspector & Applicable Strategy Summary Bar */}
        {(() => {
          const inspectedSub = selectedSubId
            ? regimeData.sub_strategies.find((s) => s.id === selectedSubId) || null
            : null;
          const applicableSubs = regimeData.sub_strategies.filter(
            (s) => s.status === 'ACTIVE' || s.status === 'ACTIVE_TRIM'
          );

          if (!inspectedSub) {
            return (
              <div className="p-3.5 rounded bg-surface-subtle border border-border-subtle flex flex-wrap items-center justify-between gap-3 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="prism-badge-positive text-xs font-semibold">
                    {isZh ? '今日适用策略' : 'APPLICABLE TODAY'}
                  </span>
                  {applicableSubs.length > 0 ? (
                    applicableSubs.map((sub) => (
                      <button
                        key={sub.id}
                        type="button"
                        onClick={() => setSelectedSubId(sub.id)}
                        className="px-2.5 py-1 rounded bg-surface border border-positive-border text-positive-text font-medium hover:bg-positive-bg cursor-pointer transition-colors"
                      >
                        {sub.id}: {isZh ? sub.name_zh : sub.name_en} ({sub.effect_label})
                      </button>
                    ))
                  ) : (
                    <span className="text-content-secondary font-medium">
                      {isZh
                        ? `纯国债避险护盾 (${regimeData.target_cash_pct}% ${vehicles.cash_etf}) — 今日暂无激活子策略`
                        : `100% T-Bill Shield (${regimeData.target_cash_pct}% ${vehicles.cash_etf}) — No Attack Rule Triggered`}
                    </span>
                  )}
                </div>
                <span className="text-content-muted">
                  {isZh ? '点击下方任意规则卡片可展开触发距离与沙盒模拟' : 'Click any card below to inspect trigger distance or simulate'}
                </span>
              </div>
            );
          }

          const isShortRule = inspectedSub.id === 'S6' || inspectedSub.id === 'S7';
          const simWeight = inspectedSub.potential_weight_pct || 40;
          const simLong = isShortRule ? 0 : simWeight;
          const simShort = isShortRule ? simWeight : 0;

          return (
            <div className="p-4 rounded bg-surface-subtle border border-border-strong flex flex-col lg:flex-row lg:items-center justify-between gap-3">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="prism-badge-brand text-xs">
                    {isZh ? `正在查看规则: ${inspectedSub.id}` : `INSPECTING RULE: ${inspectedSub.id}`}
                  </span>
                  <span className="text-xs font-semibold text-content-primary">
                    {isZh ? inspectedSub.name_zh : inspectedSub.name_en}
                  </span>
                  {simulatedSubId === inspectedSub.id && (
                    <span className="prism-badge-warning text-xs">
                      {isZh ? '下方调仓单正在预演此规则' : 'SIMULATING IN REBALANCE TICKET BELOW'}
                    </span>
                  )}
                </div>
                <p className="text-xs md:text-sm text-content-secondary leading-relaxed">
                  {isZh ? (inspectedSub.next_trigger_zh || inspectedSub.why_status_zh) : (inspectedSub.next_trigger_en || inspectedSub.why_status_en)}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 shrink-0">
                {isShortRule && strategyMode !== 'TOO_BUSY_DUAL' && (
                  <button
                    type="button"
                    onClick={() => setStrategyMode('TOO_BUSY_DUAL')}
                    className="px-3 py-1.5 rounded bg-surface hover:bg-surface-hover border border-brand-border text-brand-text text-xs font-medium cursor-pointer transition-colors"
                  >
                    {isZh ? '切换顶部至激进双工模式 (开启 SQQQ/HQD)' : 'Switch Top Strategy to Dual Mode'}
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => handleSimulateSubStrategy(inspectedSub.id, simLong, simShort)}
                  className="px-3.5 py-1.5 rounded bg-brand hover:bg-brand-hover text-white text-xs font-medium cursor-pointer transition-colors"
                >
                  {isZh
                    ? `在下方调仓器预演 ${inspectedSub.id} (${isShortRule ? `${simShort}% ${vehicles.short_etf}` : `${simLong}% ${vehicles.long_etf}`})`
                    : `Simulate ${inspectedSub.id} (${isShortRule ? `${simShort}% ${vehicles.short_etf}` : `${simLong}% ${vehicles.long_etf}`}) in Ticket`}
                </button>
                {simulatedSubId && (
                  <button
                    type="button"
                    onClick={handleResetSimulation}
                    className="px-3 py-1.5 rounded bg-surface border border-border-subtle hover:border-border-strong text-xs font-medium text-content-primary cursor-pointer transition-colors"
                  >
                    {isZh ? `恢复今日真实信号 (${regimeData.target_cash_pct}% ${vehicles.cash_etf})` : `Reset to Live Signal (${regimeData.target_cash_pct}% ${vehicles.cash_etf})`}
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setSelectedSubId(null)}
                  className="px-2.5 py-1.5 rounded bg-surface border border-border-subtle hover:border-border-strong text-xs text-content-secondary hover:text-content-primary cursor-pointer transition-colors"
                >
                  {isZh ? '收起' : 'Close'}
                </button>
              </div>
            </div>
          );
        })()}

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
          {regimeData.sub_strategies.map((sub) => {
            const tone = sub.tag_tone || (sub.status === 'ACTIVE' ? 'GREEN' : sub.status === 'DISABLED_IN_LONG_ONLY' ? 'AMBER' : 'MUTED');
            const isSelected = selectedSubId === sub.id;
            const isApplicable = sub.status === 'ACTIVE' || sub.status === 'ACTIVE_TRIM';
            const cardToneClass: Record<string, string> = {
              GREEN: 'bg-positive-bg border-2 border-positive',
              ROSE: 'bg-brand-bg border-2 border-brand',
              SKY: 'bg-positive-bg border-2 border-positive',
              AMBER: 'bg-surface-subtle border border-dashed border-border-strong hover:border-brand opacity-85 hover:opacity-100',
              MUTED: 'bg-surface border border-border-subtle hover:border-border-strong opacity-80 hover:opacity-100',
            };
            const badgeToneClass: Record<string, string> = {
              GREEN: 'prism-badge-positive',
              ROSE: 'prism-badge-brand',
              SKY: 'prism-badge-positive',
              AMBER: 'prism-badge-warning',
              MUTED: 'prism-badge-neutral',
            };
            const badgeText = (isZh ? sub.tag_label_zh : sub.tag_label_en) || sub.status;
            const BadgeIcon = tone === 'GREEN' || tone === 'ROSE'
              ? CheckCircle2
              : tone === 'SKY' || tone === 'AMBER'
                ? ShieldCheck
                : sub.status === 'DISABLED_IN_LONG_ONLY'
                  ? XCircle
                  : PauseCircle;

            return (
              <div
                key={sub.id}
                role="button"
                tabIndex={0}
                onClick={() => setSelectedSubId((prev) => (prev === sub.id ? null : sub.id))}
                onKeyDown={(e) => e.key === 'Enter' && setSelectedSubId((prev) => (prev === sub.id ? null : sub.id))}
                className={`p-4 rounded flex flex-col justify-between transition-colors cursor-pointer ${
                  isSelected
                    ? 'ring-2 ring-brand border-2 border-brand bg-brand-bg/50'
                    : isApplicable
                      ? (cardToneClass[tone] || 'bg-positive-bg border-2 border-positive')
                      : (cardToneClass[tone] || cardToneClass.MUTED)
                }`}
              >
                <div>
                  <div className="flex items-center justify-between gap-2 mb-2">
                    <div className="flex items-center gap-1.5">
                      <span className="prism-badge-neutral text-xs font-semibold text-content-primary">
                        {sub.id}
                      </span>
                      {(sub.mode_badge_en || sub.mode_badge_zh) && (
                        <span className="text-xs font-mono text-content-muted">
                          {isZh ? sub.mode_badge_zh : sub.mode_badge_en}
                        </span>
                      )}
                    </div>
                    <span
                      className={`text-xs flex items-center gap-1 ${
                        badgeToneClass[tone] || badgeToneClass.MUTED
                      }`}
                    >
                      <BadgeIcon className="w-3 h-3 shrink-0" />
                      <span>{badgeText}</span>
                    </span>
                  </div>
                  <h4 className="text-sm font-semibold text-content-primary mb-1">
                    {sub.term_key ? (
                      <BilingualHoverCard termKey={sub.term_key}>
                        <span>{isZh ? sub.name_zh : sub.name_en}</span>
                      </BilingualHoverCard>
                    ) : (
                      <span>{isZh ? sub.name_zh : sub.name_en}</span>
                    )}
                  </h4>
                  {(sub.status_human_en || sub.status_human_zh) && (
                    <div className="text-xs font-medium text-brand-text mb-1.5">
                      {isZh ? sub.status_human_zh : sub.status_human_en}
                    </div>
                  )}
                  <p className="text-xs text-content-secondary leading-relaxed mb-2.5">
                    {isZh ? (sub.why_status_zh || sub.rule_zh) : (sub.why_status_en || sub.rule_en)}
                  </p>
                  {(sub.next_trigger_en || sub.next_trigger_zh) && (
                    <div className="p-2.5 rounded bg-surface-subtle border border-border-subtle text-xs text-content-primary mb-2 leading-relaxed">
                      {isZh ? sub.next_trigger_zh : sub.next_trigger_en}
                    </div>
                  )}
                  {plainTalkOn && (sub.analogy_en || sub.analogy_zh) && (
                    <p className="p-2.5 rounded bg-surface border border-border-subtle text-xs text-content-muted mb-2 leading-relaxed">
                      <strong className="text-content-primary font-semibold">{isZh ? '比喻: ' : 'Analogy: '}</strong>
                      {isZh ? sub.analogy_zh : sub.analogy_en}
                    </p>
                  )}
                </div>
                <div className="pt-2.5 border-t border-border-subtle space-y-1">
                  <div className="text-xs font-mono text-content-muted">{sub.telemetry}</div>
                  <div className="text-xs font-semibold text-brand font-mono flex items-center justify-between">
                    <span>{sub.effect_label}</span>
                    <span className="underline">
                      {isZh ? '点击推演 →' : 'Inspect / Sim →'}
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Section 5: Cross-Border Barbell Calculator & 5-Family ETF Matrix */}
      <TooBusyCrossBorderAndMatrix
        duetData={duetData || regimeData.cross_border_duet}
        etfMatrix={equivalent_etf_matrix}
        usdCapInput={usdCapInput}
        cadCapInput={cadCapInput}
        onChangeUsdCap={setUsdCapInput}
        onChangeCadCap={setCadCapInput}
        onSubmitDuet={handleRecalculateDuet}
        duetLoading={duetLoading}
        isZh={isZh}
      />

      {/* Section 6: <$10K Rebalance Ticket Calculator & Multi-Decade Backtest */}
      <TooBusyRebalanceAndBacktest
        vehicles={vehicles}
        accountType={accountType}
        onChangeAccountType={setAccountType}
        cashBalance={cashBalance}
        onChangeCashBalance={setCashBalance}
        longShares={longShares}
        onChangeLongShares={setLongShares}
        shortShares={shortShares}
        onChangeShortShares={setShortShares}
        cashEtfShares={cashEtfShares}
        onChangeCashEtfShares={setCashEtfShares}
        hysteresisPct={hysteresisPct}
        onChangeHysteresisPct={setHysteresisPct}
        onSubmitTicket={handleRecalculateTicket}
        calcLoading={calcLoading}
        ticketData={ticketData}
        horizon={horizon}
        onChangeHorizon={setHorizon}
        backtestData={backtestData}
        isZh={isZh}
      />
    </div>
  );
};
