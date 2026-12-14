import React, { useState, useEffect, useCallback, useRef } from 'react';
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
  TooBusyTimelineExplainer,
  TooBusyKeySignalsChecklist,
} from './too-busy/TooBusyBeginnerSections';
import { TooBusyMetricsGlossary } from './too-busy/TooBusyMetricsGlossary';
import { TooBusyEtfMatrixFooter } from './too-busy/TooBusyEtfMatrix';
import {
  TooBusyRebalanceTicketCard,
  TooBusyBacktestAuditorCard,
} from './too-busy/TooBusyRebalanceAndBacktest';
import {
  fetchTooBusyRegimeApi,
  calculateTooBusyTicketApi,
  fetchTooBusyBacktestApi,
} from '../api/client';
import {
  QuantStrategyProfile,
  TooBusyRegimeResponse,
  TooBusyRebalanceResponse,
  TooBusyBacktestResponse,
  TooBusyStrategyMode,
  TooBusyVolThrottleMode,
  TooBusyProfitLockMode,
  TooBusyRebalancePayload,
} from '../types';
import { QuantStrategySwitcher, getQuantProfileTickers } from './QuantStrategySwitcher';

export const TOO_BUSY_STORAGE_KEY = 'too_busy_portfolio_state_v1';
const AUTO_POLL_MS = 60_000;

export const getStoredTooBusyState = (): TooBusyRebalancePayload => {
  const defaults: TooBusyRebalancePayload = {
    strategy_profile: 'PRISM_SHIELD_2X',
    strategy_mode: 'TOO_BUSY_LONG_ONLY',
    vol_throttle_mode: 'OFF',
    profit_lock_mode: 'BALANCED',
    event_guardrail_enabled: true,
    market: 'US',
    account_type: 'ROTH_IRA',
    has_usd_subaccount: true,
    cash_balance: 0,
    current_long_shares: 0,
    current_short_shares: 0,
    current_gold_shares: 0,
    current_cash_etf_shares: 0,
    hysteresis_pct: 25,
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
 * and composes modular beginner, metrics glossary, rebalance, backtest, and ETF matrix cards.
 */
interface TooBusyViewProps {
  activeStrategy?: QuantStrategyProfile;
  onChangeStrategy?: (strategy: QuantStrategyProfile) => void;
}

export const TooBusyView: React.FC<TooBusyViewProps> = ({
  activeStrategy: controlledStrategy,
  onChangeStrategy,
}) => {
  const { language } = useLanguage();
  const isZh = language === 'zh';
  const initialStored = getStoredTooBusyState();

  const [internalStrategy, setInternalStrategy] = useState<QuantStrategyProfile>(
    initialStored.strategy_profile || 'PRISM_SHIELD_2X'
  );
  const activeStrategy = controlledStrategy ?? internalStrategy;
  const [cadUnhedged, setCadUnhedged] = useState<boolean>(false);

  const [strategyMode, setStrategyMode] = useState<TooBusyStrategyMode>(initialStored.strategy_mode);
  const [volThrottleMode, setVolThrottleMode] = useState<TooBusyVolThrottleMode>(initialStored.vol_throttle_mode || 'OFF');
  const [profitLockMode, setProfitLockMode] = useState<TooBusyProfitLockMode>(initialStored.profit_lock_mode || 'OFF');
  const [eventGuardrailEnabled, setEventGuardrailEnabled] = useState<boolean>(initialStored.event_guardrail_enabled ?? true);
  const [market, setMarket] = useState<'US' | 'CA'>(() => {
    if (typeof window !== 'undefined') {
      const shared = window.localStorage.getItem('prism_market_pref_v1');
      if (shared === 'CA' || shared === 'US') return shared;
    }
    return initialStored.market;
  });

  useEffect(() => {
    try {
      window.localStorage.setItem('prism_market_pref_v1', market);
    } catch {
      // ignore
    }
  }, [market]);
  const [horizon, setHorizon] = useState<'16Y_POST_2010' | '40Y_FULL_1986' | '5Y_RECENT'>('16Y_POST_2010');
  const [plainTalkOn, setPlainTalkOn] = useState<boolean>(true);
  const [refreshingLive, setRefreshingLive] = useState<boolean>(false);

  const [regimeData, setRegimeData] = useState<TooBusyRegimeResponse | null>(null);
  const [ticketData, setTicketData] = useState<TooBusyRebalanceResponse | null>(null);
  const [backtestData, setBacktestData] = useState<TooBusyBacktestResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [calcLoading, setCalcLoading] = useState<boolean>(false);

  // EOD Whole-Share Rebalance Calculator Form State
  const [accountType, setAccountType] = useState<'ROTH_IRA' | 'TFSA' | 'RRSP' | 'TAXABLE'>(initialStored.account_type);
  const [hasUsdSubaccount] = useState<boolean>(initialStored.has_usd_subaccount);
  const [cashBalance, setCashBalance] = useState<string>(String(initialStored.cash_balance));
  const [longShares, setLongShares] = useState<string>(String(initialStored.current_long_shares));
  const [shortShares, setShortShares] = useState<string>(String(initialStored.current_short_shares));
  const [goldShares, setGoldShares] = useState<string>(String(initialStored.current_gold_shares ?? 0));
  const [cashEtfShares, setCashEtfShares] = useState<string>(String(initialStored.current_cash_etf_shares));
  const [hysteresisPct, setHysteresisPct] = useState<string>(String(initialStored.hysteresis_pct));
  const [avgLongEntryPrice, setAvgLongEntryPrice] = useState<string>(initialStored.avg_long_entry_price ? String(initialStored.avg_long_entry_price) : '');
  const [openedIntradayToday] = useState<boolean>(initialStored.opened_intraday_today);

  const [selectedSubId, setSelectedSubId] = useState<string | null>(null);
  const [simulatedSubId, setSimulatedSubId] = useState<string | null>(null);

  const applyStrategyDefaults = useCallback((next: QuantStrategyProfile) => {
    if (next === 'PRISM_SHIELD_2X') {
      setStrategyMode('TOO_BUSY_LONG_ONLY');
      setHysteresisPct('25');
      setProfitLockMode('BALANCED');
    } else if (next === 'TOO_BUSY_3X_GROWTH') {
      setStrategyMode('TOO_BUSY_LONG_ONLY');
      setHysteresisPct('15');
      setProfitLockMode('BALANCED');
    } else {
      setStrategyMode('CORE_1X');
      setHysteresisPct('20');
      setProfitLockMode('BALANCED');
    }
  }, []);

  useEffect(() => {
    if (controlledStrategy) {
      applyStrategyDefaults(controlledStrategy);
    }
  }, [controlledStrategy, applyStrategyDefaults]);

  const handleSelectQuantStrategy = useCallback(
    (next: QuantStrategyProfile) => {
      if (onChangeStrategy) onChangeStrategy(next);
      else setInternalStrategy(next);
      applyStrategyDefaults(next);
    },
    [onChangeStrategy, applyStrategyDefaults]
  );

  const buildPayload = useCallback(
    (forceRefresh = false): TooBusyRebalancePayload => ({
      strategy_profile: activeStrategy,
      strategy_mode: strategyMode,
      vol_throttle_mode: volThrottleMode,
      profit_lock_mode: profitLockMode,
      event_guardrail_enabled: eventGuardrailEnabled,
      avg_long_entry_price: parseFloat(avgLongEntryPrice) > 0 ? parseFloat(avgLongEntryPrice) : null,
      market,
      account_type: accountType,
      has_usd_subaccount: hasUsdSubaccount,
      cash_balance: Math.max(0, parseFloat(cashBalance) || 0),
      current_long_shares: Math.max(0, parseInt(longShares, 10) || 0),
      current_short_shares: Math.max(0, parseInt(shortShares, 10) || 0),
      current_gold_shares: Math.max(0, parseInt(goldShares, 10) || 0),
      current_cash_etf_shares: Math.max(0, parseInt(cashEtfShares, 10) || 0),
      hysteresis_pct: (() => { const v = parseFloat(hysteresisPct); return Number.isFinite(v) && v >= 0 ? v : 10; })(),
      opened_intraday_today: openedIntradayToday,
      lang: language,
      use_live: true,
      force_refresh: forceRefresh,
    }),
    [activeStrategy, strategyMode, volThrottleMode, profitLockMode, eventGuardrailEnabled, avgLongEntryPrice, market, accountType, hasUsdSubaccount, cashBalance, longShares, shortShares, goldShares, cashEtfShares, hysteresisPct, openedIntradayToday, language]
  );

  useEffect(() => {
    try {
      window.localStorage.setItem(TOO_BUSY_STORAGE_KEY, JSON.stringify(buildPayload()));
    } catch {
      // Ignore storage quota errors
    }
  }, [buildPayload]);

  const requestSeqRef = useRef(0);
  const lastFetchAtRef = useRef(0);

  const loadAll = useCallback(
    async (forceRefresh = false) => {
      const reqId = ++requestSeqRef.current;
      lastFetchAtRef.current = Date.now();
      if (forceRefresh) {
        setRefreshingLive(true);
      } else if (!regimeData) {
        setLoading(true);
      }

      try {
        // 1. Fetch /regime first and update top strategy + S1-S7 cards immediately
        const reg = await fetchTooBusyRegimeApi(strategyMode, market, language, forceRefresh, undefined, volThrottleMode, eventGuardrailEnabled, profitLockMode, activeStrategy);
        if (reqId !== requestSeqRef.current) return;
        setRegimeData(reg);
        setSimulatedSubId(null);

        // 2. Reuse the warmed backend cache (force_refresh=false) for secondary panels so mode switches never stall
        const payload = buildPayload(false);

        const [btRes, tktRes] = await Promise.allSettled([
          fetchTooBusyBacktestApi(horizon, strategyMode, payload.hysteresis_pct, language, false, undefined, volThrottleMode, profitLockMode, activeStrategy, cadUnhedged),
          calculateTooBusyTicketApi(payload),
        ]);
        if (reqId !== requestSeqRef.current) return;
        if (btRes.status === 'fulfilled') setBacktestData(btRes.value);
        if (tktRes.status === 'fulfilled') setTicketData(tktRes.value);
      } catch (err) {
        if (reqId === requestSeqRef.current) {
          console.error('TooBusyView load error:', err);
        }
      } finally {
        if (reqId === requestSeqRef.current) {
          setLoading(false);
          setRefreshingLive(false);
        }
      }
    },
    [activeStrategy, cadUnhedged, strategyMode, volThrottleMode, profitLockMode, eventGuardrailEnabled, market, horizon, language, buildPayload]
  );

  // Switch strategyMode / market / horizon / language using warm cache for instant (<50ms) UI response
  useEffect(() => {
    loadAll(false);
  }, [activeStrategy, cadUnhedged, strategyMode, volThrottleMode, profitLockMode, eventGuardrailEnabled, market, horizon, language]);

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

  // Keep live market data fresh every 60s (using backend 30s TTL cache) and throttled on tab focus (>25s)
  useEffect(() => {
    const handleAutoRefresh = () => {
      if (document.visibilityState !== 'visible') return;
      if (Date.now() - lastFetchAtRef.current < 25000) return;
      loadAll(false);
    };
    const id = window.setInterval(handleAutoRefresh, AUTO_POLL_MS);
    window.addEventListener('focus', handleAutoRefresh);
    document.addEventListener('visibilitychange', handleAutoRefresh);
    return () => {
      window.clearInterval(id);
      window.removeEventListener('focus', handleAutoRefresh);
      document.removeEventListener('visibilitychange', handleAutoRefresh);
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
          {/* Top Masthead Strip: Row 1 (Identity, Live Sync & Market Switch) + Row 2 (Quant Risk Guardrails) */}
          <div className="flex flex-wrap items-center justify-between gap-2.5">
            <div className="flex flex-wrap items-center gap-2 min-w-0">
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

            <div className="flex flex-wrap items-center gap-2 min-w-0 max-w-full">
              <button
                type="button"
                onClick={() => setPlainTalkOn((prev) => !prev)}
                className={`px-3 py-1.5 rounded-[4px] text-xs font-medium border flex items-center gap-1.5 cursor-pointer transition-colors ${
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

              <div className="flex flex-wrap items-center bg-surface-subtle p-1 rounded-[4px] border border-border-subtle text-xs font-mono max-w-full">
                {(['US', 'CA'] as const).map((mkt) => (
                  <button
                    key={mkt}
                    type="button"
                    onClick={() => setMarket(mkt)}
                    className={`px-2.5 py-1 rounded-[4px] font-medium cursor-pointer transition-colors ${
                      market === mkt ? 'bg-brand text-white' : 'text-content-secondary hover:text-content-primary'
                    }`}
                  >
                    {(() => { const tk = getQuantProfileTickers(activeStrategy, mkt); return `${mkt} (${tk.longEtf} / ${tk.goldEtf} / ${tk.cashEtf})`; })()}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <QuantStrategySwitcher
            activeStrategy={activeStrategy}
            onChangeStrategy={handleSelectQuantStrategy}
            market={market}
            isZh={isZh}
          />

          {/* Row 2: Dedicated Quant Risk & Execution Guardrails Control Bar (1px hairline subdivided) */}
          <div className="pt-3 border-t border-border-subtle flex flex-wrap items-center gap-2.5 min-w-0 max-w-full">
            <button
              type="button"
              onClick={() => setEventGuardrailEnabled((prev) => !prev)}
              className={`px-2.5 py-1.5 rounded-[4px] text-xs font-medium border flex items-center gap-1.5 cursor-pointer transition-colors ${
                eventGuardrailEnabled
                  ? 'bg-brand-bg/50 text-brand-text border-brand-border'
                  : 'bg-surface-subtle text-content-secondary border-border-subtle hover:text-content-primary'
              }`}
            >
              <BilingualHoverCard termKey="Macro_Binary_Event_Guard">
                <span className="cursor-help">
                  {isZh
                    ? `宏观事件护盾: ${eventGuardrailEnabled ? '开' : '关'}`
                    : `Event Guard: ${eventGuardrailEnabled ? 'ON' : 'OFF'}`}
                </span>
              </BilingualHoverCard>
            </button>

            <div className="flex flex-wrap items-center gap-1.5 bg-surface-subtle p-1 rounded-[4px] border border-border-subtle text-xs font-mono max-w-full">
              <BilingualHoverCard termKey="Vol_Regime_Throttle">
                <span className="px-1.5 text-content-muted font-sans cursor-help">
                  {isZh ? '高波限仓:' : 'Vol Throttle:'}
                </span>
              </BilingualHoverCard>
              {([
                { id: 'OFF' as const, label: 'OFF' },
                { id: 'CAP_60' as const, label: '≤60%' },
                { id: 'CAP_50' as const, label: '≤50%' },
              ]).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setVolThrottleMode(opt.id)}
                  className={`px-2.5 py-1 rounded-[4px] font-medium cursor-pointer transition-colors ${
                    volThrottleMode === opt.id
                      ? 'bg-brand text-white'
                      : 'text-content-secondary hover:text-content-primary'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-1.5 bg-surface-subtle p-1 rounded-[4px] border border-border-subtle text-xs font-mono max-w-full">
              <BilingualHoverCard termKey="Profit_Lock_T1_T2">
                <span className="px-1.5 text-content-muted font-sans cursor-help">
                  {isZh ? '分段锁利:' : 'Profit Lock:'}
                </span>
              </BilingualHoverCard>
              {([
                { id: 'OFF' as const, label: 'OFF' },
                { id: 'BALANCED' as const, label: isZh ? '均衡' : 'Balanced' },
                { id: 'CONSERVATIVE' as const, label: isZh ? '稳健' : 'Conserv.' },
              ]).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setProfitLockMode(opt.id)}
                  className={`px-2.5 py-1 rounded-[4px] font-medium cursor-pointer transition-colors ${
                    profitLockMode === opt.id
                      ? 'bg-brand text-white'
                      : 'text-content-secondary hover:text-content-primary'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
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
            {regimeData.event_guardrail && (regimeData.event_guardrail.is_triggered || regimeData.event_guardrail.status === 'EVENT_WATCH_ADVISORY') && (
              <div
                className={`w-full px-3.5 py-2.5 rounded-[4px] border text-xs flex flex-col gap-1.5 ${
                  regimeData.event_guardrail.is_triggered
                    ? 'border-brand-border bg-brand-bg/40 text-content-primary'
                    : 'border-warning-border bg-warning-bg/35 text-content-primary'
                }`}
              >
                <div className="flex flex-wrap items-center gap-2">
                  <BilingualHoverCard termKey="Macro_Binary_Event_Guard">
                    <span className={`${regimeData.event_guardrail.is_triggered ? 'prism-badge-brand' : 'prism-badge-warning'} font-mono cursor-help`}>
                      {regimeData.event_guardrail.is_triggered
                        ? (isZh ? '明日一级重磅数据 · 过夜限仓生效' : 'BINARY MACRO EVENT TOMORROW · OVERNIGHT CAP')
                        : (isZh ? '明日一级宏观数据观察' : 'MACRO EVENT WATCH')}
                    </span>
                  </BilingualHoverCard>
                  <span className="font-mono font-semibold text-brand-text">
                    {regimeData.event_guardrail.events.map((ev) => `${ev.title} (${ev.time_et || '08:30'} ET${ev.forecast ? ` · Fcst ${ev.forecast}` : ''})`).join(' · ')}
                  </span>
                  <span className="prism-badge-neutral font-mono">
                    {isZh ? '双窗口指令: 15:50 轻仓 → 09:45 ET 数据后重估' : 'Two-Window: 15:50 ET Cap → Re-eval 09:45 ET Post-Print'}
                  </span>
                </div>
                <p className="leading-relaxed font-editorial">
                  {isZh ? regimeData.event_guardrail.note_zh : regimeData.event_guardrail.note_en}
                </p>
              </div>
            )}
            {regimeData.risk_hardening?.is_triggered && (
              <div className="w-full px-3.5 py-2.5 rounded-[4px] border border-brand-border bg-surface-subtle text-xs flex flex-wrap items-center gap-2 text-content-primary">
                <BilingualHoverCard termKey="Inverse_Vol_Cap_50D">
                  <span className="prism-badge-warning font-mono cursor-help">
                    {regimeData.risk_hardening.vxn_stress_cap_triggered
                      ? (isZh ? '50日线下极端隐含波动率硬封顶' : 'EXTREME IV STRESS CAP (<=20%)')
                      : regimeData.risk_hardening.buffer_250d_triggered && regimeData.risk_hardening.rvol_cap_triggered
                      ? (isZh ? '250日确认缓冲 + 高波降仓' : '250D CONFIRM BUFFER + RVol_10 INVERSE-VOL CAP')
                      : regimeData.risk_hardening.buffer_250d_triggered
                      ? (isZh ? '250日突破两日确认缓冲' : '250D CONFIRM BUFFER')
                      : (isZh ? '50日线下实际波动率限仓' : 'RVol_10 INVERSE-VOL CAP')}
                  </span>
                </BilingualHoverCard>
                <span className="font-mono font-semibold text-content-primary">
                  {regimeData.risk_hardening.pre_hardening_long_pct}% → {regimeData.risk_hardening.post_hardening_long_pct}%
                </span>
                <span>{isZh ? regimeData.risk_hardening.note_zh : regimeData.risk_hardening.note_en}</span>
              </div>
            )}
            {regimeData.event_guardrail && (regimeData.event_guardrail.calendar_verified === false || regimeData.event_guardrail.status === 'UNVERIFIED_CALENDAR') && !regimeData.event_guardrail.is_triggered && (
              <div className="w-full px-3.5 py-2.5 rounded-[4px] border border-warning-border bg-warning-bg/35 text-xs flex flex-wrap items-center gap-2 text-content-primary">
                <span className="prism-badge-warning font-mono">
                  {isZh ? '日历源未校验 · 静态兜底开启' : 'UNVERIFIED CALENDAR · STATIC FALLBACK'}
                </span>
                <span>{isZh ? regimeData.event_guardrail.note_zh : regimeData.event_guardrail.note_en}</span>
              </div>
            )}
            {regimeData.vol_throttle?.is_triggered && (
              <div className="w-full px-3.5 py-2.5 rounded-[4px] border border-brand-border bg-brand-bg/40 text-xs flex flex-wrap items-center gap-2 text-content-primary">
                <span className="prism-badge-brand font-mono">
                  {isZh ? '高波限仓已触发' : 'VOL THROTTLE ACTIVE'}
                </span>
                <span className="font-mono font-semibold text-brand-text">
                  ^VXN {regimeData.vol_throttle.vxn_level?.toFixed(1) ?? '—'} · ^VIX {regimeData.vol_throttle.vix_level?.toFixed(1) ?? '—'} ·{' '}
                  {regimeData.vol_throttle.pre_throttle_long_pct}% → {regimeData.vol_throttle.post_throttle_long_pct}%
                </span>
                <span>{isZh ? regimeData.vol_throttle.note_zh : regimeData.vol_throttle.note_en}</span>
              </div>
            )}
            {regimeData.vol_throttle?.mode === 'OFF' &&
              ((regimeData.features.vxn_level ?? 0) >= 28 || (regimeData.features.vix_level ?? 0) >= 23) && (
                <div className="w-full px-3.5 py-2.5 rounded-[4px] border border-warning-border bg-warning-bg text-xs flex flex-wrap items-center justify-between gap-2 text-content-primary">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="prism-badge-warning font-mono">
                      {isZh ? '高波动预警 · 限仓未开启' : 'HIGH VOL STRESS · THROTTLE OFF'}
                    </span>
                    <span className="font-mono font-semibold text-brand-text">
                      ^VXN {regimeData.features.vxn_level?.toFixed(1) ?? '—'} · ^VIX {regimeData.features.vix_level?.toFixed(1) ?? '—'}
                    </span>
                    <span>
                      {isZh
                        ? `当前隐含波动率处于高压区 (^VXN≥28 或 ^VIX≥23)，开启高波限仓后腾出资金将先配 ${vehicles.gold_etf || 'GLD'} 黄金趋势盾、余下泊入 ${vehicles.cash_etf}。`
                        : `Implied vol in stress zone (^VXN≥28 or ^VIX≥23) — Vol Throttle caps ${vehicles.leverage}x equity & rotates freed cash via ${vehicles.gold_etf || 'GLD'} Gold + ${vehicles.cash_etf}.`}
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5 font-mono shrink-0">
                    <button
                      type="button"
                      onClick={() => setVolThrottleMode('CAP_60')}
                      className="px-2.5 py-1 rounded-[4px] border border-border-ink bg-surface hover:bg-surface-hover text-content-primary font-medium cursor-pointer transition-colors"
                    >
                      {isZh ? '开启 ≤60%' : 'Enable ≤60%'}
                    </button>
                    <button
                      type="button"
                      onClick={() => setVolThrottleMode('CAP_50')}
                      className="px-2.5 py-1 rounded-[4px] bg-brand text-white font-medium cursor-pointer transition-opacity hover:opacity-90"
                    >
                      {isZh ? '开启 ≤50%' : 'Enable ≤50%'}
                    </button>
                  </div>
                </div>
              )}
            {regimeData.profit_lock && regimeData.profit_lock.mode !== 'OFF' && (
              <div className={`w-full px-3.5 py-2.5 rounded-[4px] border text-xs flex flex-wrap items-center gap-2 text-content-primary ${
                regimeData.profit_lock.is_triggered
                  ? 'border-positive-border bg-positive-bg/35'
                  : 'border-border-subtle bg-surface-subtle'
              }`}>
                <BilingualHoverCard termKey="Profit_Lock_T1_T2">
                  <span className={`${regimeData.profit_lock.is_triggered ? 'prism-badge-positive' : 'prism-badge-neutral'} font-mono cursor-help`}>
                    {regimeData.profit_lock.stage}
                  </span>
                </BilingualHoverCard>
                {regimeData.profit_lock.is_triggered && (
                  <span className="font-mono font-semibold">
                    {regimeData.profit_lock.pre_lock_long_pct}% → {regimeData.profit_lock.post_lock_long_pct}%
                  </span>
                )}
                <span>{isZh ? regimeData.profit_lock.note_zh : regimeData.profit_lock.note_en}</span>
              </div>
            )}
            {regimeData.mental_reset?.is_triggered && (
              <div className="w-full px-3.5 py-2.5 rounded-[4px] border border-brand-border bg-brand-bg/40 text-xs flex flex-wrap items-center gap-2 text-content-primary">
                <span className="prism-badge-brand font-mono">
                  {isZh ? '大跌后情绪冷却提示' : 'POST-LOSS MENTAL RESET'}
                </span>
                <span>{isZh ? regimeData.mental_reset.note_zh : regimeData.mental_reset.note_en}</span>
              </div>
            )}
            {regimeData.after_hours_futures &&
              (regimeData.execution_clock?.window_state === 'MARKET_CLOSED' ||
                Math.abs(regimeData.after_hours_futures.futures_change_pct) >= 0.25) && (() => {
                const ah = regimeData.after_hours_futures;
                const pCode = ah.posture_code || 'NEUTRAL_NOISE';
                const boxCls =
                  pCode === 'RAIL_THREAT_DEFENSE_WATCH'
                    ? 'bg-brand-bg/40 border-brand-border text-content-primary'
                    : pCode === 'SOFT_PULLBACK_RAILS_INTACT'
                    ? 'bg-warning-bg/35 border-warning-border text-content-primary'
                    : pCode === 'BULLISH_BREAKOUT_WATCH' || pCode === 'BULLISH_DRIFT'
                    ? 'bg-positive-bg/40 border-positive-border text-content-primary'
                    : 'bg-surface-subtle border-border-subtle text-content-secondary';
                const badgeCls =
                  pCode === 'RAIL_THREAT_DEFENSE_WATCH'
                    ? 'prism-badge-negative'
                    : pCode === 'SOFT_PULLBACK_RAILS_INTACT'
                    ? 'prism-badge-warning'
                    : pCode === 'BULLISH_BREAKOUT_WATCH' || pCode === 'BULLISH_DRIFT'
                    ? 'prism-badge-positive'
                    : 'prism-badge-neutral';
                return (
                  <div className={`w-full px-3.5 py-2.5 rounded-[4px] border text-xs flex flex-wrap items-center gap-2 ${boxCls}`}>
                    <BilingualHoverCard termKey="NQ_Futures">
                      <span className="prism-badge-brand text-xs font-mono cursor-help">
                        {isZh ? '盘后/夜盘实时监控' : 'AFTER-HOURS LIVE'}
                      </span>
                    </BilingualHoverCard>
                    {(ah.posture_badge_zh || ah.posture_badge_en) && (
                      <span className={`${badgeCls} font-mono`}>
                        {isZh ? ah.posture_badge_zh : ah.posture_badge_en}
                      </span>
                    )}
                    <span className="leading-relaxed">
                      {isZh ? ah.warning_zh : ah.warning_en}
                    </span>
                  </div>
                );
              })()}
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
        targetGoldPct={regimeData.target_gold_pct || 0}
        targetCashPct={regimeData.target_cash_pct}
        plainTalkOn={plainTalkOn}
        isZh={isZh}
      />

      <TooBusyKeySignalsChecklist
        signals={beginner_decision_guide?.key_signals_checklist || []}
        plainTalkOn={plainTalkOn}
        isZh={isZh}
      />

      {/* Section 3: Action Cockpit — Today's Target Allocation + Promoted EOD Whole-Share Rebalance Ticket */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        <div className="lg:col-span-6 prism-card p-6 flex flex-col justify-between">
          <div>
            <div className="prism-section-head flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-content-primary">
                {isZh ? '今日 15:50 EST 尾盘目标仓位指令' : "Today's 15:50 EST Target Portfolio Allocation"}
              </h3>
              <span className="prism-badge-brand text-xs">
                {isZh ? regimeData.regime_label_zh : regimeData.regime_label_en}
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 my-4">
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

              <div className={`p-4 rounded border ${
                (regimeData.target_gold_pct || 0) > 0
                  ? 'bg-warning-bg/35 border-warning-border'
                  : 'bg-surface-subtle border-border-subtle'
              }`}>
                <div className="text-xs font-medium text-content-primary mb-1">
                  <span>{isZh ? `黄金趋势保护 (${vehicles.gold_etf || 'GLD'})` : `Trend-Gated Gold (${vehicles.gold_etf || 'GLD'})`}</span>
                </div>
                <div className="text-3xl font-semibold text-content-primary font-mono">
                  {regimeData.target_gold_pct ?? 0}%
                </div>
                <div className="text-xs text-content-muted mt-1 font-mono">
                  {regimeData.gold_sleeve
                    ? `${regimeData.gold_sleeve.trend_on ? (isZh ? '20D/100D金叉开' : '20D>100D ON') : (isZh ? '趋势关闭' : 'TREND OFF')}`
                    : `${vehicles.gold_etf || 'GLD'}`}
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

            {/* Compact Live Telemetry Snapshot inside Action Cockpit */}
            <div className="mt-4 pt-4 border-t border-border-subtle">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5">
                <h4 className="text-xs font-semibold text-content-primary">
                  <BilingualHoverCard termKey="NDXIndex">
                    <span>{isZh ? '底层无杠杆纳指100 (^NDX) 实时读数' : 'Underlying Nasdaq-100 (^NDX) Live Snapshot'}</span>
                  </BilingualHoverCard>
                </h4>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold font-mono text-content-primary">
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
                    <BilingualHoverCard termKey="SMA50_Trend"><span>50D SMA / 250D SMA</span></BilingualHoverCard>
                  </div>
                  <div className="font-mono font-medium text-content-primary">
                    ${features.sma_50.toLocaleString()} ({features.ext_50_pct >= 0 ? `+${features.ext_50_pct}%` : `${features.ext_50_pct}%`}) / ${features.sma_250.toLocaleString()}
                  </div>
                </div>
                <div className="prism-ledger-row flex items-center justify-between gap-2">
                  <div className="text-content-secondary font-medium">
                    <BilingualHoverCard termKey="Velocity_ROC"><span>ROC(5D) / ROC(10D) / dROC(5D)</span></BilingualHoverCard>
                  </div>
                  <div className="font-mono font-medium text-content-primary">
                    {features.roc_5_pct >= 0 ? `+${features.roc_5_pct}%` : `${features.roc_5_pct}%`} / {features.roc_10_pct >= 0 ? `+${features.roc_10_pct}%` : `${features.roc_10_pct}%`} / Δ {features.d_roc_5_pct >= 0 ? `+${features.d_roc_5_pct}%` : `${features.d_roc_5_pct}%`}
                  </div>
                </div>
                <div className="prism-ledger-row flex items-center justify-between gap-2">
                  <div className="text-content-secondary font-medium">
                    <BilingualHoverCard termKey="Wilder_RSI"><span>Wilder RSI(5) / RSI(10) / Z_BB20</span></BilingualHoverCard>
                  </div>
                  <div className="font-mono font-medium text-content-primary">
                    {features.rsi_5.toFixed(1)} / {features.rsi_10.toFixed(1)} / {features.z_bb_20 >= 0 ? `+${features.z_bb_20.toFixed(2)}σ` : `${features.z_bb_20.toFixed(2)}σ`}
                  </div>
                </div>
                {features.ema_10 !== undefined && features.rvol_10_pct !== undefined && (
                  <div className="pt-2 flex items-center justify-between gap-2">
                    <div className="text-content-secondary font-medium flex flex-wrap items-center gap-1.5">
                      <BilingualHoverCard termKey="EMA10_Trend">
                        <span>{isZh ? '10日均线' : '10D EMA'}</span>
                      </BilingualHoverCard>
                      <span>/</span>
                      <BilingualHoverCard termKey="RVol10_Gate">
                        <span>{isZh ? 'RVol_10 (<=52%门禁)' : 'RVol_10 (<=52% Gate)'}</span>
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

          <div className="mt-4 p-3 rounded bg-surface-subtle border border-border-subtle text-xs text-content-secondary flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-positive shrink-0" />
            <BilingualHoverCard termKey="PDT_Exemption">
              <span>{isZh ? regimeData.pdt_exemption_note_zh : regimeData.pdt_exemption_note_en}</span>
            </BilingualHoverCard>
          </div>
        </div>

        <div className="lg:col-span-6">
          <TooBusyRebalanceTicketCard
            vehicles={vehicles}
            accountType={accountType}
            onChangeAccountType={setAccountType}
            cashBalance={cashBalance}
            onChangeCashBalance={setCashBalance}
            longShares={longShares}
            onChangeLongShares={setLongShares}
            shortShares={shortShares}
            onChangeShortShares={setShortShares}
            goldShares={goldShares}
            onChangeGoldShares={setGoldShares}
            cashEtfShares={cashEtfShares}
            onChangeCashEtfShares={setCashEtfShares}
            hysteresisPct={hysteresisPct}
            onChangeHysteresisPct={setHysteresisPct}
            avgLongEntryPrice={avgLongEntryPrice}
            onChangeAvgLongEntryPrice={setAvgLongEntryPrice}
            profitLockActive={profitLockMode !== 'OFF'}
            onSubmitTicket={handleRecalculateTicket}
            calcLoading={calcLoading}
            ticketData={ticketData}
            simulatedSubId={simulatedSubId}
            onResetSimulation={handleResetSimulation}
            isZh={isZh}
          />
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
                ? '仅当前实际触发买入/做空的规则点亮为实心彩色框；其余避险、止盈或待命状态保持中性灰框，点击卡片可推演上方调仓计算器。'
                : 'Only actively deployed rules glow green/vermilion. Shielded, profit-locked, and standby rules stay calm neutral; click any card to inspect or simulate in the EOD Rebalance Ticket above.'}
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

        {/* Sequential Execution Order & Priority Pipeline */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          <div className="p-3 rounded bg-surface-subtle border border-border-subtle">
            <div className="font-semibold text-content-primary mb-1">
              {isZh ? '第 1 阶段：多头叠加引擎 (S1 → S2 → S3 → S4)' : 'Stage 1: Additive Long Stack (S1 → S2 → S3 → S4)'}
            </div>
            <p className="text-content-secondary leading-relaxed">
              {isZh
                ? '顺位叠加至 100% 上限。关键优先级：S3 (金叉回调低吸) 激活时优先阻止 S4 过渡桥重复加仓；S4 恐慌极值日强制锁死做空。'
                : 'Sums up to a 100% cap. Strict priority: Active S3 blocks S4 Bridge double-stacking; S4 Flush panic day overrides shorts.'}
            </p>
          </div>
          <div className="p-3 rounded bg-surface-subtle border border-border-subtle">
            <div className="font-semibold text-content-primary mb-1">
              {isZh ? '第 2 阶段：超涨减速上限阀 (S5)' : 'Stage 2: Overheat Ceiling Guard (S5)'}
            </div>
            <p className="text-content-secondary leading-relaxed">
              {isZh
                ? '在 S1–S4 汇总后运行：当偏离 50日线 > +10% 且 5日动量减速转负时，强制将多头仓位修剪至 30%（其余转国债）。'
                : 'Runs after S1–S4: when stretched >+10% above 50D SMA and decelerating (dROC_5 < 0), caps long target down to 30%.'}
            </p>
          </div>
          <div className="p-3 rounded bg-surface-subtle border border-border-subtle">
            <div className="font-semibold text-content-primary mb-1">
              {isZh ? '第 3 阶段：熊市做空与现金兜底 (S6/S7 + 国债)' : 'Stage 3: Dual Bear Shorts & Cash Remainder'}
            </div>
            <p className="text-content-secondary leading-relaxed">
              {isZh
                ? '仅当死叉破位 (50D <= 250D) 且多头 = 0% 时，Dual 模式才会启动 S6/S7（上限 50%）；其余未分配资金全额自动流入现金护盾。'
                : 'Runs only on Death Cross (50D <= 250D) with 0% Long in Dual mode (capped 50%). All unallocated weight flows into T-Bills.'}
            </p>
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
                      {isZh ? '上方调仓单正在预演此规则' : 'SIMULATING IN REBALANCE TICKET ABOVE'}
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
                    {isZh ? '切换顶部至激进双工模式 (开启 SQQQ / SQQQ.TO)' : 'Switch Top Strategy to Dual Mode'}
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => handleSimulateSubStrategy(inspectedSub.id, simLong, simShort)}
                  className="px-3.5 py-1.5 rounded bg-brand hover:bg-brand-hover text-white text-xs font-medium cursor-pointer transition-colors"
                >
                  {isZh
                    ? `在上方调仓器预演 ${inspectedSub.id} (${isShortRule ? `${simShort}% ${vehicles.short_etf}` : `${simLong}% ${vehicles.long_etf}`})`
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
              SKY: 'bg-surface-subtle border border-border-strong hover:border-brand',
              AMBER: 'bg-surface-subtle border border-warning-border hover:border-brand',
              MUTED: 'bg-surface border border-border-subtle hover:border-border-strong opacity-80 hover:opacity-100',
            };
            const badgeToneClass: Record<string, string> = {
              GREEN: 'prism-badge-positive',
              ROSE: 'prism-badge-brand',
              SKY: 'prism-badge-neutral',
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
                  <div className="flex flex-wrap items-center justify-between gap-1.5 mb-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className={`text-xs font-semibold ${isApplicable ? 'prism-badge-positive' : 'prism-badge-neutral text-content-primary'}`}>
                        {sub.id}
                      </span>
                      {(sub.sequence_badge_en || sub.sequence_badge_zh) && (
                        <span className="text-xs font-mono text-content-muted">
                          {isZh ? sub.sequence_badge_zh : sub.sequence_badge_en}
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

      {/* Section 6: Leveraged Strategy Backtest & Mode Comparison (Directly paired with S1-S7 Engine) */}
      <TooBusyBacktestAuditorCard
        activeStrategy={activeStrategy}
        onSelectStrategy={handleSelectQuantStrategy}
        cadUnhedged={cadUnhedged}
        onToggleCadUnhedged={setCadUnhedged}
        strategyMode={strategyMode}
        onSelectMode={setStrategyMode}
        volThrottleMode={volThrottleMode}
        onChangeVolThrottleMode={setVolThrottleMode}
        profitLockMode={profitLockMode}
        onChangeProfitLockMode={setProfitLockMode}
        horizon={horizon}
        onChangeHorizon={setHorizon}
        backtestData={backtestData}
        isZh={isZh}
      />

      {/* Section 7: Static Reference — 5 Equivalent ETF Families & US vs. Canada Structural Differences */}
      <TooBusyEtfMatrixFooter
        matrix={equivalent_etf_matrix}
        isZh={isZh}
      />

      {/* Reference Documentation (Folded by default at page bottom) */}
      <TooBusyMetricsGlossary features={features} isZh={isZh} />
      <TooBusyTimelineExplainer guide={beginner_decision_guide} isZh={isZh} />
    </div>
  );
};
