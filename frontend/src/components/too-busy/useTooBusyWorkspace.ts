import { useState, useEffect, useCallback, useRef } from 'react';
import { useLanguage } from '../../context/LanguageContext';
import {
  fetchTooBusyRegimeApi,
  calculateTooBusyTicketApi,
  fetchTooBusyBacktestApi,
} from '../../api/client';
import {
  QuantStrategyProfile,
  TooBusyRegimeResponse,
  TooBusyRebalanceResponse,
  TooBusyBacktestResponse,
  TooBusyStrategyMode,
  TooBusyVolThrottleMode,
  TooBusyProfitLockMode,
  TooBusyRebalancePayload,
} from '../../types';
import { useVisibilityPolling } from '../../hooks/useVisibilityPolling';
import { TOO_BUSY_STORAGE_KEY, getStoredTooBusyState } from '../TooBusyView';

const AUTO_POLL_MS = 60_000;

export function useTooBusyWorkspace(
  controlledStrategy?: QuantStrategyProfile,
  onChangeStrategy?: (strategy: QuantStrategyProfile) => void
) {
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
  const [flickerSuppressedNotice, setFlickerSuppressedNotice] = useState<{
    pendingTargetPct: number;
    pendingRegime: string;
  } | null>(null);

  const applyStrategyDefaults = useCallback((next: QuantStrategyProfile) => {
    if (next === 'PRISM_SHIELD_2X') {
      setStrategyMode('TOO_BUSY_LONG_ONLY');
      setHysteresisPct('40');
      setProfitLockMode('OFF');
    } else if (next === 'TOO_BUSY_3X_GROWTH') {
      setStrategyMode('TOO_BUSY_LONG_ONLY');
      setHysteresisPct('15');
      setProfitLockMode('OFF');
    } else if (next === 'MULTI_ASSET_1X_CONSERVATIVE') {
      setStrategyMode('CORE_1X');
      setHysteresisPct('12');
      setProfitLockMode('OFF');
    } else {
      setStrategyMode('CORE_1X');
      setHysteresisPct('20');
      setProfitLockMode('OFF');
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

  const buildPayloadRef = useRef(buildPayload);
  buildPayloadRef.current = buildPayload;

  useEffect(() => {
    const timer = window.setTimeout(() => {
      try {
        window.localStorage.setItem(TOO_BUSY_STORAGE_KEY, JSON.stringify(buildPayload()));
      } catch {
        // Ignore storage quota errors
      }
    }, 300);
    return () => window.clearTimeout(timer);
  }, [buildPayload]);

  const requestSeqRef = useRef(0);
  const regimeAbortRef = useRef<AbortController | null>(null);
  const regimeDataRef = useRef<TooBusyRegimeResponse | null>(null);
  const pendingFlipRef = useRef<{ sig: string; count: number } | null>(null);

  const loadAll = useCallback(
    async (forceRefresh = false) => {
      const reqId = ++requestSeqRef.current;
      regimeAbortRef.current?.abort();
      const ctrl = new AbortController();
      regimeAbortRef.current = ctrl;
      if (forceRefresh) {
        setRefreshingLive(true);
      } else if (!regimeDataRef.current) {
        setLoading(true);
      }

      try {
        const reg = await fetchTooBusyRegimeApi(
          strategyMode,
          market,
          language,
          forceRefresh,
          ctrl.signal,
          volThrottleMode,
          eventGuardrailEnabled,
          profitLockMode,
          activeStrategy
        );
        if (reqId !== requestSeqRef.current) return;

        // Closing-Window (15:50-16:00 ET) 2-Poll Anti-Flicker Latch during Knife-Edge sessions:
        // Always honors manual Refresh (forceRefresh=true) and true breakdowns below -0.35% immediately.
        const prevReg = regimeDataRef.current;
        const isBackgroundPoll = !forceRefresh;
        const inActionWindow = prevReg?.execution_clock?.window_state === 'ACTION_WINDOW_OPEN';
        const sameContext =
          prevReg != null &&
          prevReg.strategy_profile === reg.strategy_profile &&
          prevReg.strategy_mode === reg.strategy_mode &&
          prevReg.market === reg.market;
        const inKnifeEdge = Boolean(prevReg?.knife_edge_zone?.is_active || reg.knife_edge_zone?.is_active);
        const weightChanged = prevReg != null && prevReg.target_long_pct !== reg.target_long_pct;
        const isTrueBreakdown = reg.target_long_pct === 0 && (reg.features.ext_50_pct ?? 0) < -0.35;

        let shouldHoldFlip = false;
        if (isBackgroundPoll && sameContext && inActionWindow && inKnifeEdge && weightChanged && !isTrueBreakdown) {
          const flipSig = `${reg.regime_code}:${reg.target_long_pct}`;
          const prevPending = pendingFlipRef.current;
          if (prevPending && prevPending.sig === flipSig) {
            pendingFlipRef.current = null;
          } else {
            pendingFlipRef.current = { sig: flipSig, count: 1 };
            shouldHoldFlip = true;
          }
        } else {
          pendingFlipRef.current = null;
        }

        if (shouldHoldFlip) {
          setFlickerSuppressedNotice({
            pendingTargetPct: reg.target_long_pct,
            pendingRegime: isZh ? reg.regime_label_zh : reg.regime_label_en,
          });
          return;
        }

        setFlickerSuppressedNotice(null);
        regimeDataRef.current = reg;
        setRegimeData(reg);
        setSimulatedSubId(null);

        const payload = buildPayloadRef.current(false);
        const [btRes, tktRes] = await Promise.allSettled([
          fetchTooBusyBacktestApi(horizon, strategyMode, payload.hysteresis_pct, language, false, ctrl.signal, volThrottleMode, profitLockMode, activeStrategy, cadUnhedged),
          calculateTooBusyTicketApi(payload, ctrl.signal),
        ]);
        if (reqId !== requestSeqRef.current) return;
        if (btRes.status === 'fulfilled') setBacktestData(btRes.value);
        if (tktRes.status === 'fulfilled') setTicketData(tktRes.value);
      } catch (err: any) {
        if (err?.name === 'AbortError') return;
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
    [activeStrategy, cadUnhedged, strategyMode, volThrottleMode, profitLockMode, eventGuardrailEnabled, market, horizon, language]
  );

  // Switch strategyMode / market / horizon / language using warm cache for instant (<50ms) UI response
  useEffect(() => {
    loadAll(false);
    return () => {
      regimeAbortRef.current?.abort();
    };
  }, [loadAll]);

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

  useVisibilityPolling(() => loadAll(false), AUTO_POLL_MS, { onResumeCooldownMs: 25000 });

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


  return {
    language,
    isZh,
    activeStrategy,
    handleSelectQuantStrategy,
    cadUnhedged,
    setCadUnhedged,
    strategyMode,
    setStrategyMode,
    volThrottleMode,
    setVolThrottleMode,
    profitLockMode,
    setProfitLockMode,
    eventGuardrailEnabled,
    setEventGuardrailEnabled,
    market,
    setMarket,
    horizon,
    setHorizon,
    plainTalkOn,
    setPlainTalkOn,
    refreshingLive,
    regimeData,
    ticketData,
    backtestData,
    loading,
    calcLoading,
    accountType,
    setAccountType,
    cashBalance,
    setCashBalance,
    longShares,
    setLongShares,
    shortShares,
    setShortShares,
    goldShares,
    setGoldShares,
    cashEtfShares,
    setCashEtfShares,
    hysteresisPct,
    setHysteresisPct,
    avgLongEntryPrice,
    setAvgLongEntryPrice,
    selectedSubId,
    setSelectedSubId,
    simulatedSubId,
    flickerSuppressedNotice,
    loadAll,
    handleSimulateSubStrategy,
    handleResetSimulation,
    handleRecalculateTicket,
  };
}
