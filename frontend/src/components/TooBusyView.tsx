import React from 'react';
import { AlertTriangle, RefreshCw, ShieldCheck } from 'lucide-react';
import { BilingualHoverCard } from './BilingualHoverCard';
import {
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
import { TooBusyHeaderAndControls } from './too-busy/TooBusyHeaderAndControls';
import { TooBusySignalMatrix } from './too-busy/TooBusySignalMatrix';
import { useTooBusyWorkspace } from './too-busy/useTooBusyWorkspace';
import { QuantStrategyProfile, TooBusyRebalancePayload } from '../types';

export const TOO_BUSY_STORAGE_KEY = 'too_busy_portfolio_state_v1';

export const getStoredTooBusyState = (): TooBusyRebalancePayload => {
  const defaults: TooBusyRebalancePayload = {
    strategy_profile: 'PRISM_SHIELD_2X',
    strategy_mode: 'TOO_BUSY_LONG_ONLY',
    vol_throttle_mode: 'OFF',
    profit_lock_mode: 'OFF',
    event_guardrail_enabled: true,
    market: 'US',
    account_type: 'ROTH_IRA',
    has_usd_subaccount: true,
    cash_balance: 0,
    current_long_shares: 0,
    current_short_shares: 0,
    current_gold_shares: 0,
    current_cash_etf_shares: 0,
    hysteresis_pct: 40,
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

interface TooBusyViewProps {
  activeStrategy?: QuantStrategyProfile;
  onChangeStrategy?: (strategy: QuantStrategyProfile) => void;
}

export const TooBusyView: React.FC<TooBusyViewProps> = ({
  activeStrategy: controlledStrategy,
  onChangeStrategy,
}) => {
  const ws = useTooBusyWorkspace(controlledStrategy, onChangeStrategy);
  const {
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
    simulatedSubId,
    loadAll,
    handleSimulateSubStrategy,
    handleResetSimulation,
    handleRecalculateTicket,
  } = ws;

  if (loading && !regimeData) {
    return (
      <div className="prism-card p-12 flex flex-col items-center justify-center gap-3 text-content-muted">
        <RefreshCw className="w-7 h-7 animate-spin text-brand" />
        <p className="text-xs font-mono">
          {isZh ? '正在同步每日 15:50 EST ^NDX 量化引擎与实盘行情...' : 'Loading Daily 15:50 EST ^NDX Signal Engine...'}
        </p>
      </div>
    );
  }

  if (!regimeData) {
    return (
      <div className="prism-card p-8 text-center text-sm text-content-muted">
        {isZh ? '无法加载尾盘看板信号，请稍后重试。' : 'Unable to load EOD Kanban signals.'}
      </div>
    );
  }

  const { vehicles, features, beginner_decision_guide, equivalent_etf_matrix } = regimeData;

  return (
    <div className="space-y-6">
      {(regimeData.rebalance_locked || regimeData.signal_status === 'DATA_UNAVAILABLE_FAIL_CLOSED') && (
        <div className="prism-card p-4 bg-brand-bg border border-brand flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start gap-2.5 text-xs">
            <AlertTriangle className="w-4 h-4 text-brand mt-0.5 shrink-0" />
            <div>
              <p className="font-semibold text-brand-text">
                {isZh
                  ? '故障安全锁定：实时 ^NDX 历史数据不可用'
                  : 'FAIL-CLOSED SAFETY LOCK: Live ^NDX Historical Bars Unavailable'}
              </p>
              <p className="text-content-secondary mt-0.5">
                {isZh ? regimeData.data_freshness?.signal_basis_zh : regimeData.data_freshness?.signal_basis_en}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => loadAll(true)}
            className="px-3 py-1.5 rounded bg-brand hover:bg-brand-hover text-white text-xs font-medium cursor-pointer"
          >
            {isZh ? '重新拉取实盘行情' : 'Retry Live Feed'}
          </button>
        </div>
      )}

      <TooBusyHeaderAndControls
        regimeData={regimeData}
        activeStrategy={activeStrategy}
        onSelectStrategy={handleSelectQuantStrategy}
        strategyMode={strategyMode}
        onSelectMode={setStrategyMode}
        volThrottleMode={volThrottleMode}
        setVolThrottleMode={setVolThrottleMode}
        profitLockMode={profitLockMode}
        setProfitLockMode={setProfitLockMode}
        eventGuardrailEnabled={eventGuardrailEnabled}
        setEventGuardrailEnabled={setEventGuardrailEnabled}
        market={market}
        setMarket={setMarket}
        plainTalkOn={plainTalkOn}
        setPlainTalkOn={setPlainTalkOn}
        refreshingLive={refreshingLive}
        onRefreshLive={() => loadAll(true)}
        flickerSuppressedNotice={ws.flickerSuppressedNotice}
        isZh={isZh}
      />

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
        multiAsset={regimeData.multi_asset}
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
                  {regimeData.strategy_mode !== 'TOO_BUSY_DUAL'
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
            rebalanceLocked={Boolean(regimeData.rebalance_locked)}
            onSubmitTicket={handleRecalculateTicket}
            calcLoading={calcLoading}
            ticketData={ticketData}
            simulatedSubId={simulatedSubId}
            onResetSimulation={handleResetSimulation}
            isZh={isZh}
          />
        </div>
      </div>



      <TooBusySignalMatrix
        regimeData={regimeData}
        market={market}
        strategyMode={strategyMode}
        setStrategyMode={setStrategyMode}
        selectedSubId={selectedSubId}
        setSelectedSubId={ws.setSelectedSubId}
        simulatedSubId={simulatedSubId}
        onSimulateSubStrategy={handleSimulateSubStrategy}
        onResetSimulation={handleResetSimulation}
        plainTalkOn={plainTalkOn}
        isZh={isZh}
      />

      {/* Section 6: Leveraged Strategy Backtest & Mode Comparison (Directly paired with S1-S7 Engine) */}
      <TooBusyBacktestAuditorCard
        activeStrategy={activeStrategy}
        onSelectStrategy={handleSelectQuantStrategy}
        cadUnhedged={cadUnhedged}
        onToggleCadUnhedged={setCadUnhedged}
        strategyMode={strategyMode}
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
