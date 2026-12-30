import React, { useState } from 'react';
import { Calculator, AlertTriangle, LineChart as ChartIcon, Layers, BookOpen, ChevronDown, ChevronUp } from 'lucide-react';
import { PrismSvgChart } from '../charts/PrismSvgChart';
import { BilingualHoverCard } from '../BilingualHoverCard';
import { GlossaryModal } from '../GlossaryModal';
import { QuantStrategyProfile, TooBusyBacktestResponse, TooBusyProfitLockMode, TooBusyRebalanceResponse, TooBusyStrategyMode, TooBusyVolThrottleMode } from '../../types';

export interface RebalanceTicketCardProps {
  vehicles: { long_etf: string; short_etf: string; gold_etf?: string; cash_etf: string };
  accountType: 'ROTH_IRA' | 'TFSA' | 'RRSP' | 'TAXABLE';
  onChangeAccountType: (val: 'ROTH_IRA' | 'TFSA' | 'RRSP' | 'TAXABLE') => void;
  cashBalance: string;
  onChangeCashBalance: (val: string) => void;
  longShares: string;
  onChangeLongShares: (val: string) => void;
  shortShares: string;
  onChangeShortShares: (val: string) => void;
  goldShares?: string;
  onChangeGoldShares?: (val: string) => void;
  cashEtfShares: string;
  onChangeCashEtfShares: (val: string) => void;
  hysteresisPct: string;
  onChangeHysteresisPct: (val: string) => void;
  avgLongEntryPrice?: string;
  onChangeAvgLongEntryPrice?: (val: string) => void;
  profitLockActive?: boolean;
  rebalanceLocked?: boolean;
  onSubmitTicket: (e: React.FormEvent) => void;
  calcLoading: boolean;
  ticketData: TooBusyRebalanceResponse | null;
  simulatedSubId?: string | null;
  onResetSimulation?: () => void;
  isZh: boolean;
}

export interface BacktestAuditorCardProps {
  activeStrategy?: QuantStrategyProfile;
  onSelectStrategy?: (strategy: QuantStrategyProfile) => void;
  cadUnhedged?: boolean;
  onToggleCadUnhedged?: (val: boolean) => void;
  strategyMode: TooBusyStrategyMode;
  volThrottleMode?: TooBusyVolThrottleMode;
  onChangeVolThrottleMode?: (mode: TooBusyVolThrottleMode) => void;
  profitLockMode?: TooBusyProfitLockMode;
  onChangeProfitLockMode?: (mode: TooBusyProfitLockMode) => void;
  horizon: '16Y_POST_2010' | '40Y_FULL_1986' | '5Y_RECENT';
  onChangeHorizon: (h: '16Y_POST_2010' | '40Y_FULL_1986' | '5Y_RECENT') => void;
  backtestData: TooBusyBacktestResponse | null;
  isZh: boolean;
}

const HORIZON_OPTIONS: ReadonlyArray<{ id: '16Y_POST_2010' | '40Y_FULL_1986' | '5Y_RECENT'; label: string }> = [
  { id: '16Y_POST_2010', label: '2010–2026 (Real TQQQ Era)' },
  { id: '40Y_FULL_1986', label: '1986–2026 (40Y Full)' },
  { id: '5Y_RECENT', label: '2021–2026 (5Y)' },
];

/**
 * Interactive Whole-Share EOD Rebalance Ticket (Action-Driven Top Module).
 */
export const TooBusyRebalanceTicketCard: React.FC<RebalanceTicketCardProps> = ({
  vehicles,
  accountType,
  onChangeAccountType,
  cashBalance,
  onChangeCashBalance,
  longShares,
  onChangeLongShares,
  shortShares,
  onChangeShortShares,
  goldShares = '0',
  onChangeGoldShares,
  cashEtfShares,
  onChangeCashEtfShares,
  hysteresisPct,
  onChangeHysteresisPct,
  avgLongEntryPrice = '',
  onChangeAvgLongEntryPrice,
  profitLockActive = false,
  rebalanceLocked = false,
  onSubmitTicket,
  calcLoading,
  ticketData,
  simulatedSubId,
  onResetSimulation,
  isZh,
}) => {
  return (
    <div id="eod-rebalance-ticket" className="prism-card p-6 h-full flex flex-col justify-between">
      <div>
        <div className="prism-section-head flex items-start justify-between gap-2.5">
          <div className="flex items-start gap-2.5">
            <Calculator className="w-4 h-4 text-positive mt-1 shrink-0" />
            <div>
              <h3 className="text-base font-semibold text-content-primary">
                <BilingualHoverCard termKey="Hysteresis_Band">
                  <span>{isZh ? '尾盘整股实盘调仓计算器' : 'EOD Whole-Share Rebalance Ticket'}</span>
                </BilingualHoverCard>
              </h3>
              <p className="text-xs text-content-muted mt-0.5">
                {isZh
                  ? '输入当前持仓即出明日整股挂单（含迟滞过滤防磨损，清仓/大额减仓自动绕过迟滞）'
                  : 'Enter your current shares for SELL-before-BUY whole-share orders (0% safety exits bypass hysteresis)'}
              </p>
            </div>
          </div>
          {simulatedSubId && onResetSimulation && (
            <button
              type="button"
              onClick={onResetSimulation}
              className="px-2.5 py-1 rounded bg-brand-bg border border-brand text-brand-text text-xs font-medium shrink-0 cursor-pointer hover:opacity-90"
            >
              {isZh ? `模拟 ${simulatedSubId} · 恢复实时` : `Sim ${simulatedSubId} · Reset`}
            </button>
          )}
        </div>

        <form onSubmit={onSubmitTicket} className="space-y-3 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-content-secondary mb-1">
                {isZh ? '账户类型 (税务规则)' : 'Account Type (Tax Audit)'}
              </label>
              <select
                value={accountType}
                onChange={(e) => onChangeAccountType(e.target.value as 'ROTH_IRA' | 'TFSA' | 'RRSP' | 'TAXABLE')}
                className="w-full bg-surface border border-border-subtle rounded px-3 py-2 font-medium text-content-primary"
              >
                <option value="ROTH_IRA">Roth IRA / IRA (Tax-Sheltered)</option>
                <option value="TFSA">TFSA (Canada Tax-Free)</option>
                <option value="RRSP">RRSP (Canada Tax-Deferred)</option>
                <option value="TAXABLE">Taxable Margin / Cash</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-content-secondary mb-1">
                {isZh ? '可用现金余额 ($)' : 'Uninvested Cash ($)'}
              </label>
              <input
                type="number"
                step="any"
                min="0"
                value={cashBalance}
                onChange={(e) => onChangeCashBalance(e.target.value)}
                className="w-full bg-surface border border-border-subtle rounded px-3 py-2 font-mono font-medium text-content-primary"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
            <div>
              <label className="block text-xs font-medium text-content-secondary mb-1">
                {isZh ? `当前 ${vehicles.long_etf}` : `Current ${vehicles.long_etf}`}
              </label>
              <input
                type="number"
                step="1"
                min="0"
                value={longShares}
                onChange={(e) => onChangeLongShares(e.target.value)}
                className="w-full bg-surface border border-border-subtle rounded px-2.5 py-2 font-mono font-medium text-content-primary"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-content-secondary mb-1">
                {isZh ? `当前 ${vehicles.short_etf}` : `Current ${vehicles.short_etf}`}
              </label>
              <input
                type="number"
                step="1"
                min="0"
                value={shortShares}
                onChange={(e) => onChangeShortShares(e.target.value)}
                className="w-full bg-surface border border-border-subtle rounded px-2.5 py-2 font-mono font-medium text-content-primary"
              />
            </div>
            {onChangeGoldShares && (
              <div>
                <label className="block text-xs font-medium text-content-secondary mb-1">
                  {isZh ? `当前 ${vehicles.gold_etf || 'GLD'}` : `Current ${vehicles.gold_etf || 'GLD'}`}
                </label>
                <input
                  type="number"
                  step="1"
                  min="0"
                  value={goldShares}
                  onChange={(e) => onChangeGoldShares(e.target.value)}
                  className="w-full bg-surface border border-border-subtle rounded px-2.5 py-2 font-mono font-medium text-content-primary"
                />
              </div>
            )}
            <div>
              <label className="block text-xs font-medium text-content-secondary mb-1">
                {isZh ? `当前 ${vehicles.cash_etf}` : `Current ${vehicles.cash_etf}`}
              </label>
              <input
                type="number"
                step="1"
                min="0"
                value={cashEtfShares}
                onChange={(e) => onChangeCashEtfShares(e.target.value)}
                className="w-full bg-surface border border-border-subtle rounded px-2.5 py-2 font-mono font-medium text-content-primary"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-content-secondary mb-1">
                {isZh ? '迟滞过滤 (%)' : 'Hysteresis (%)'}
              </label>
              <input
                type="number"
                step="1"
                min="0"
                max="50"
                value={hysteresisPct}
                onChange={(e) => onChangeHysteresisPct(e.target.value)}
                className="w-full bg-surface border border-border-subtle rounded px-2.5 py-2 font-mono font-medium text-content-primary"
              />
            </div>
          </div>

          {onChangeAvgLongEntryPrice && (
            <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-[4px] bg-surface-subtle border border-border-subtle text-xs">
              <label className="text-content-secondary font-medium flex items-center gap-1.5">
                <BilingualHoverCard termKey="Profit_Lock_T1_T2">
                  <span className="cursor-help">
                    {isZh
                      ? `${vehicles.long_etf} 持仓成本均价 (可选，用于分段锁利):`
                      : `${vehicles.long_etf} Avg Entry Price (Optional Profit-Lock Anchor):`}
                  </span>
                </BilingualHoverCard>
              </label>
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  placeholder={profitLockActive ? 'e.g. 42.50' : (isZh ? '可选' : 'Optional')}
                  value={avgLongEntryPrice}
                  onChange={(e) => onChangeAvgLongEntryPrice(e.target.value)}
                  className="w-28 bg-surface border border-border-subtle rounded px-2 py-1 font-mono text-content-primary"
                />
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={calcLoading || rebalanceLocked}
            className="w-full py-2.5 bg-brand hover:bg-brand-hover disabled:opacity-50 text-white rounded text-xs font-medium transition-colors cursor-pointer disabled:cursor-not-allowed"
          >
            {rebalanceLocked
              ? (isZh ? '行情故障锁定：暂停生成挂单' : 'Orders Locked (Live History Unavailable)')
              : calcLoading
                ? (isZh ? '正在实时计算尾盘调仓单...' : 'Calculating Live EOD Orders...')
                : (isZh ? '基于实时现价生成 15:50 EST 调仓单' : 'Generate Live 15:50 EST Whole-Share Ticket')}
          </button>
        </form>
      </div>

      {ticketData && (
        <div className="mt-4 pt-4 border-t border-border-subtle space-y-3">
          <div className="flex items-center justify-between text-xs">
            <span className="font-medium text-content-secondary">
              {isZh ? '账户总净值:' : 'Total Portfolio Equity:'}{' '}
              <strong className="font-mono text-content-primary">${ticketData.total_equity.toLocaleString()}</strong>
            </span>
            <div className="flex items-center gap-2 flex-wrap">
              {(ticketData.min_hold_days ?? 0) > 0 && (
                <span className={`${ticketData.entry_hold_blocked ? 'prism-badge-warning' : 'prism-badge-neutral'} font-mono text-xs`}>
                  {ticketData.entry_hold_blocked
                    ? (isZh ? `锁仓观察期 (${ticketData.days_since_last_entry ?? 0}/${ticketData.min_hold_days}天)` : `HOLD GUARD (${ticketData.days_since_last_entry ?? 0}/${ticketData.min_hold_days}d)`)
                    : (isZh ? `持仓观察 ${ticketData.days_since_last_entry ?? 0}/${ticketData.min_hold_days}天` : `HOLD ${ticketData.days_since_last_entry ?? 0}/${ticketData.min_hold_days}d`)}
                </span>
              )}
              <span
                className={`text-xs ${
                  ticketData.entry_hold_blocked
                    ? 'prism-badge-neutral'
                    : ticketData.rebalance_required ? 'prism-badge-warning' : 'prism-badge-positive'
                }`}
              >
                {ticketData.rebalance_required
                  ? (isZh ? '需要调仓 (REBALANCE)' : 'REBALANCE REQUIRED')
                  : (isZh ? '无需交易 (HOLD)' : 'HOLD (WITHIN HYSTERESIS)')}
              </span>
            </div>
          </div>

          <div className="p-3 rounded bg-surface-subtle border border-border-subtle text-xs font-medium text-content-primary">
            {isZh ? ticketData.action_summary_zh : ticketData.action_summary_en}
          </div>

          {ticketData.order_steps.length > 0 && (
            <div className="space-y-2">
              {ticketData.order_steps.map((step) => (
                <div
                  key={step.step_number}
                  className={`p-3 rounded border text-xs font-mono font-medium flex items-center justify-between ${
                    step.action === 'SELL'
                      ? 'bg-warning-bg border-warning-border text-warning-text'
                      : 'bg-positive-bg border-positive-border text-positive-text'
                  }`}
                >
                  <span>
                    Step {step.step_number}: {isZh ? step.instruction_zh : step.instruction_en}
                  </span>
                </div>
              ))}
            </div>
          )}

          {ticketData.cold_start_pilot?.is_triggered && (
            <div className="p-3 rounded-[4px] bg-warning-bg/35 border border-warning-border text-xs text-content-primary space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="prism-badge-warning font-mono">
                  {isZh ? '冷启动试探分批生效' : 'COLD-START PILOT TRANCHE'}
                </span>
                <span className="font-mono font-semibold">
                  0% → {ticketData.cold_start_pilot.post_pilot_long_pct}% {vehicles.long_etf}{' '}
                  <span className="text-content-muted">
                    ({isZh ? `原目标 ${ticketData.cold_start_pilot.pre_pilot_long_pct}%` : `vs ${ticketData.cold_start_pilot.pre_pilot_long_pct}% raw`})
                  </span>
                </span>
              </div>
              <p className="text-content-secondary font-editorial leading-relaxed">
                {isZh ? ticketData.cold_start_pilot.note_zh : ticketData.cold_start_pilot.note_en}
              </p>
            </div>
          )}

          {ticketData.portfolio_beta_telemetry && (
            <div
              className={`p-3 rounded-[4px] border text-xs space-y-1.5 ${
                ticketData.portfolio_beta_telemetry.level === 'ELEVATED_STACKING'
                  ? 'bg-brand-bg/35 border-brand-border text-content-primary'
                  : 'bg-surface-subtle border-border-subtle text-content-secondary'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`${ticketData.portfolio_beta_telemetry.level === 'ELEVATED_STACKING' ? 'prism-badge-brand' : 'prism-badge-neutral'} font-mono`}>
                    {isZh ? '正股+ETF 纳指 Beta 叠加透视' : 'HOLDINGS + ETF ^NDX BETA MONITOR'}
                  </span>
                  <span className="font-mono font-semibold text-content-primary">
                    {isZh
                      ? `合并 Beta ~${ticketData.portfolio_beta_telemetry.combined_effective_beta_ndx.toFixed(2)}x`
                      : `Combined ~${ticketData.portfolio_beta_telemetry.combined_effective_beta_ndx.toFixed(2)}x ^NDX Beta`}
                  </span>
                </div>
                <span className="font-mono text-content-muted">
                  {isZh ? '仅展示 · 不调整 ETF 仓位' : 'Display Only · Does Not Adjust Sizing'}
                </span>
              </div>
              <p className="font-editorial text-content-secondary leading-relaxed">
                {isZh ? ticketData.portfolio_beta_telemetry.note_zh : ticketData.portfolio_beta_telemetry.note_en}
              </p>
              <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-border-subtle/70 font-mono text-content-muted">
                {ticketData.portfolio_beta_telemetry.holdings.slice(0, 6).map((h) => (
                  <span key={h.symbol} className="px-2 py-0.5 rounded bg-surface border border-border-subtle text-content-primary">
                    {h.symbol}: β {h.beta_60d_ndx != null ? h.beta_60d_ndx.toFixed(2) : '—'}
                    {h.corr_60d_ndx != null ? ` (r=${h.corr_60d_ndx.toFixed(2)})` : ''}
                  </span>
                ))}
              </div>
            </div>
          )}

          {ticketData.daily_risk_warning && (
            <div className={`p-3 rounded-[4px] border text-xs flex flex-wrap items-center justify-between gap-2 ${
              ticketData.daily_risk_warning.level === 'HIGH_RISK'
                ? 'bg-brand-bg/40 border-brand-border text-content-primary'
                : ticketData.daily_risk_warning.level === 'ELEVATED'
                ? 'bg-warning-bg/35 border-warning-border text-content-primary'
                : 'bg-surface-subtle border-border-subtle text-content-secondary'
            }`}>
              <div className="flex items-center gap-2">
                <BilingualHoverCard termKey="Account_Risk_1_5Sigma">
                  <span className={`${ticketData.daily_risk_warning.is_triggered ? 'prism-badge-warning' : 'prism-badge-neutral'} font-mono cursor-help`}>
                    1.5σ {ticketData.daily_risk_warning.projected_1_5sigma_account_risk_pct}%
                    {ticketData.daily_risk_warning.projected_1_5sigma_dollar_risk != null
                      ? ` ($${ticketData.daily_risk_warning.projected_1_5sigma_dollar_risk.toLocaleString()})`
                      : ''}
                  </span>
                </BilingualHoverCard>
                <span className="font-editorial">
                  {isZh ? ticketData.daily_risk_warning.note_zh : ticketData.daily_risk_warning.note_en}
                </span>
              </div>
              <span className="font-mono text-content-muted">
                {isZh ? '仅风险提示 · 不改仓位' : 'Warning Only · Weight Unchanged'}
              </span>
            </div>
          )}
          {ticketData.mental_reset?.is_triggered && (
            <div className="p-3 rounded-[4px] bg-brand-bg/40 border border-brand-border text-xs text-content-primary flex items-start gap-2">
              <span className="prism-badge-brand font-mono shrink-0">
                {isZh ? '冷却提示' : 'COOLDOWN'}
              </span>
              <span>{isZh ? ticketData.mental_reset.note_zh : ticketData.mental_reset.note_en}</span>
            </div>
          )}
          {ticketData.friction_warnings.filter((w) => w.code !== 'DAILY_RISK_WARNING_1_5SIGMA' && w.code !== 'COLD_START_PILOT_TRANCHE').map((w, i) => (
            <div
              key={i}
              className="p-3 rounded bg-warning-bg border border-warning-border text-xs text-warning-text flex items-start gap-2"
            >
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-warning" />
              <span>{isZh ? w.message_zh : w.message_en}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

/**
 * Historical Backtest Auditor directly linked to the Strategy Track & S1-S7 Rule Engine,
 * displaying side-by-side performance impact across strategy choices without hardcoded account-size labels.
 */
export const TooBusyBacktestAuditorCard: React.FC<BacktestAuditorCardProps> = ({
  activeStrategy,
  onSelectStrategy,
  cadUnhedged = false,
  onToggleCadUnhedged,
  strategyMode,
  volThrottleMode = 'BALANCED',
  onChangeVolThrottleMode,
  profitLockMode = 'OFF',
  onChangeProfitLockMode,
  horizon,
  onChangeHorizon,
  backtestData,
  isZh,
}) => {
  const [showBacktestGlossary, setShowBacktestGlossary] = useState<boolean>(false);
  const [showModifiersLab, setShowModifiersLab] = useState<boolean>(false);
  const [modifierTab, setModifierTab] = useState<'profit_lock' | 'vol_throttle'>('profit_lock');

  const activeProfileRow = backtestData?.strategy_profile_comparison?.find(
    (r) => r.is_selected || r.strategy_profile === activeStrategy
  );
  const activeProfileLabel = activeProfileRow
    ? isZh
      ? activeProfileRow.label_zh
      : activeProfileRow.label_en
    : activeStrategy === 'TOO_BUSY_3X_GROWTH'
    ? isZh
      ? '3x 激进成长 (S1–S7)'
      : '3x Growth (S1–S7)'
    : activeStrategy === 'CORE_1X_DEFENSIVE'
    ? isZh
      ? '1x 稳健核心'
      : '1x Core Defensive'
    : activeStrategy === 'MULTI_ASSET_1X_CONSERVATIVE'
    ? isZh
      ? '1x 多资产防守'
      : '1x Multi-Asset Conservative'
    : isZh
    ? 'Prism Shield 2x v2.0 (TFSA)'
    : 'Prism Shield 2x v2.0 (TFSA)';

  const leverageCostNote =
    activeStrategy === 'TOO_BUSY_3X_GROWTH'
      ? isZh
        ? `基于当前激活档案 (${activeProfileLabel}) 全周期规则回测，已扣除 3倍融资损耗 + 0.95% 年费 + 5 bps 滑点 · 做空${strategyMode === 'TOO_BUSY_DUAL' ? '开启' : '关闭'}`
        : `Simulates ${activeProfileLabel} net of 3x Fed Funds swap drag + 0.95% ER + 5 bps slippage · Bear Shorts ${strategyMode === 'TOO_BUSY_DUAL' ? 'ON' : 'OFF'}`
      : activeStrategy === 'CORE_1X_DEFENSIVE'
      ? isZh
        ? `基于当前激活档案 (${activeProfileLabel}) 回测，1x 现货零杠杆融资损耗 + 0.20% ER + 5 bps 滑点`
        : `Simulates ${activeProfileLabel} net of 0.00% leverage financing drag + 0.20% ER + 5 bps slippage`
      : activeStrategy === 'MULTI_ASSET_1X_CONSERVATIVE'
      ? isZh
        ? `基于当前激活档案 (${activeProfileLabel}) 组合级 Vol16 目标波动动态配权，总股债金全回报复权后扣除 0.15% ER + 5 bps 滑点`
        : `Simulates ${activeProfileLabel} with portfolio-level Vol16 scaling, total-return adj-close ETFs, 0.15% ER + 5 bps slippage`
      : isZh
      ? `基于当前激活档案 (${activeProfileLabel}) 相同量化规则链路回测，已扣除 2倍联邦基金利率融资损耗 + 0.95% 年费 + 5 bps 滑点`
      : `Runs ${activeProfileLabel} using the exact live rule sequence after deducting 2x Fed Funds swap drag + 0.95% ER + 5 bps slippage`;

  const activeBadgeLabel =
    activeStrategy === 'TOO_BUSY_3X_GROWTH'
      ? `${activeProfileLabel} · ${strategyMode === 'TOO_BUSY_DUAL' ? 'S1–S7' : 'S1–S5'}`
      : activeProfileLabel;

  return (
    <div className="prism-card p-6 space-y-5">
      <div className="prism-section-head flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <ChartIcon className="w-4 h-4 text-brand mt-1 shrink-0" />
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-base font-semibold text-content-primary">
                <BilingualHoverCard termKey="Financing_Drag_Audit">
                  <span>{isZh ? '策略引擎历史回测与档案对比审计' : 'Strategy Engine Historical Backtest & Profile Matrix'}</span>
                </BilingualHoverCard>
              </h3>
              <span className="prism-badge-brand text-xs flex items-center gap-1">
                <Layers className="w-3 h-3" />
                <span>{activeBadgeLabel}</span>
              </span>
            </div>
            <p className="text-xs text-content-muted mt-0.5">{leverageCostNote}</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 max-w-full lg:shrink-0">
          <button
            type="button"
            onClick={() => setShowBacktestGlossary(true)}
            className="px-2.5 py-1.5 rounded-[4px] border border-border-subtle hover:border-brand bg-surface-subtle text-xs font-medium text-content-primary inline-flex items-center gap-1.5 cursor-pointer"
          >
            <BookOpen className="w-3.5 h-3.5 text-brand" />
            <span>{isZh ? '回测指标词典' : 'Metrics Glossary'}</span>
          </button>
          {onToggleCadUnhedged && (
            <button
              type="button"
              onClick={() => onToggleCadUnhedged(!cadUnhedged)}
              className={`px-2.5 py-1.5 rounded-[4px] border text-xs font-mono cursor-pointer transition-colors ${
                cadUnhedged
                  ? 'bg-brand-bg border-brand text-brand-text font-semibold'
                  : 'bg-surface-subtle border-border-subtle text-content-secondary hover:text-content-primary'
              }`}
            >
              {isZh ? (cadUnhedged ? '加元未对冲: 开' : '加元未对冲: 关') : (cadUnhedged ? 'CAD Unhedged: ON' : 'CAD Unhedged: OFF')}
            </button>
          )}
          <div className="flex flex-wrap items-center gap-1.5 bg-surface-subtle p-1 rounded-[4px] border border-border-subtle text-xs">
          {HORIZON_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => onChangeHorizon(opt.id)}
              className={`px-2.5 py-1 rounded font-medium cursor-pointer transition-colors ${
                horizon === opt.id ? 'bg-brand text-white' : 'text-content-secondary hover:text-content-primary'
              }`}
            >
              {opt.label}
            </button>
          ))}
          </div>
        </div>
      </div>

      {backtestData && (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
            <div className="p-3 rounded bg-surface-subtle border border-border-subtle">
              <div className="text-xs text-content-muted font-medium">
                <BilingualHoverCard termKey="CAGR"><span>Realistic Net CAGR</span></BilingualHoverCard>
              </div>
              <div className="text-base font-semibold text-positive font-mono">+{backtestData.realistic_net_cagr_pct}%</div>
              <div className="text-xs font-mono text-content-muted">Vs QQQ: +{backtestData.qqq_cagr_pct}%</div>
            </div>
            <div className="p-3 rounded bg-surface-subtle border border-border-subtle">
              <div className="text-xs text-content-muted font-medium">
                <BilingualHoverCard termKey="Financing_Drag_Audit"><span>Naive (No-Drag)</span></BilingualHoverCard>
              </div>
              <div className="text-base font-semibold text-warning-text font-mono">+{backtestData.naive_no_drag_cagr_pct}%</div>
              <div className="text-xs font-mono text-content-muted">Drag: -{backtestData.annual_financing_drag_pct}%/yr</div>
            </div>
            <div className="p-3 rounded bg-surface-subtle border border-border-subtle">
              <div className="text-xs text-content-muted font-medium">
                <BilingualHoverCard termKey="MaxDrawdown"><span>Max Drawdown</span></BilingualHoverCard>
              </div>
              <div className="text-base font-semibold text-negative font-mono">-{backtestData.max_drawdown_pct}%</div>
              <div className="text-xs font-mono text-content-muted">TQQQ B&amp;H: -{backtestData.tqqq_bh_max_drawdown_pct}%</div>
            </div>
            <div className="p-3 rounded bg-surface-subtle border border-border-subtle">
              <div className="text-xs text-content-muted font-medium">
                <BilingualHoverCard termKey="CalmarRatio"><span>Calmar / Deflated SR</span></BilingualHoverCard>
              </div>
              <div className="text-base font-semibold text-brand font-mono">
                {backtestData.calmar_ratio} / p={backtestData.deflated_sharpe_ratio}
              </div>
              <div className="text-xs font-mono text-content-muted">DSR (M=24 Trial p-val)</div>
            </div>
            <div className="p-3 rounded bg-surface-subtle border border-border-subtle">
              <div className="text-xs text-content-muted font-medium">
                <BilingualHoverCard termKey="Hysteresis_Band"><span>Trades / Year</span></BilingualHoverCard>
              </div>
              <div className="text-base font-semibold text-content-primary font-mono">{backtestData.trades_per_year}</div>
              <div className="text-xs font-mono text-content-muted">~{(backtestData.trades_per_year / 52).toFixed(1)} / wk</div>
            </div>
          </div>

          {backtestData.strategy_profile_comparison && backtestData.strategy_profile_comparison.length > 0 && (
            <div className="overflow-x-auto rounded-[4px] border border-border-subtle">
              <div className="px-3 py-2 bg-surface-subtle border-b border-border-subtle flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold text-content-primary font-editorial">
                  {isZh ? '四大量化策略档案真实净值对比 (点击行同步切换顶部策略)' : '4-Profile Quant Strategy Matrix (Click Row to Sync Active Strategy)'}
                </span>
                <span className="text-xs font-mono text-content-muted">
                  {cadUnhedged ? 'CAD Unhedged (USD→CAD FX)' : 'USD Native'}
                </span>
              </div>
              <table className="min-w-full text-xs text-left">
                <thead className="bg-surface-subtle/60 text-content-secondary border-b border-border-subtle font-medium">
                  <tr>
                    <th className="py-2 px-3">{isZh ? '策略档案' : 'Strategy Profile'}</th>
                    <th className="py-2 px-3 font-mono">
                      <BilingualHoverCard termKey="MinHold_5D">
                        <span className="cursor-help">{isZh ? '配置与持仓护盾 (股/金/现金)' : 'Mix (Eq / Gold / Cash) & Hold'}</span>
                      </BilingualHoverCard>
                    </th>
                    <th className="py-2 px-3 font-mono"><BilingualHoverCard termKey="CAGR"><span>{isZh ? '净年化 CAGR' : 'Net CAGR'}</span></BilingualHoverCard></th>
                    <th className="py-2 px-3 font-mono"><BilingualHoverCard termKey="MaxDrawdown"><span>{isZh ? '最大回撤' : 'Max DD'}</span></BilingualHoverCard></th>
                    <th className="py-2 px-3 font-mono"><BilingualHoverCard termKey="CalmarRatio"><span>{isZh ? '卡玛 / 夏普(SR)' : 'Calmar / SR'}</span></BilingualHoverCard></th>
                    <th className="py-2 px-3 font-mono">{isZh ? '年换手' : 'Trades/Yr'}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle bg-surface font-mono tabular-nums">
                  {backtestData.strategy_profile_comparison.map((row) => {
                    const isActive = row.is_selected || activeStrategy === row.strategy_profile;
                    return (
                      <tr
                        key={row.strategy_profile}
                        onClick={() => onSelectStrategy && onSelectStrategy(row.strategy_profile)}
                        className={`transition-colors ${onSelectStrategy ? 'cursor-pointer' : ''} ${
                          isActive ? 'bg-brand-bg/50 font-semibold' : 'hover:bg-surface-subtle'
                        }`}
                      >
                        <td className="py-2 px-3 font-sans text-content-primary flex items-center gap-2 whitespace-nowrap">
                          <span>{isZh ? row.label_zh : row.label_en}</span>
                          {isActive && (
                            <span className="prism-badge-brand text-xs">{isZh ? '当前激活' : 'Active'}</span>
                          )}
                        </td>
                        <td className="py-2 px-3 text-content-secondary whitespace-nowrap">
                          {row.leverage}x · {row.avg_equity_pct != null ? `${row.avg_equity_pct}% Eq` : ''} / {row.strategy_profile === 'MULTI_ASSET_1X_CONSERVATIVE' ? `Bond ${row.avg_bond_pct ?? 0}% · Gold ${row.avg_gold_pct ?? 0}%` : `Max ${row.gold_idle_cap_pct}% Gold (${row.avg_gold_pct ?? '—'}%)`} / {row.avg_cash_pct ?? '—'}% Cash · {row.min_hold_days}d Hold
                        </td>
                        <td className="py-2 px-3 text-positive-text">+{row.realistic_net_cagr_pct}%</td>
                        <td className="py-2 px-3 text-negative">-{row.max_drawdown_pct}%</td>
                        <td className="py-2 px-3 text-content-primary">{row.calmar_ratio} / {row.sharpe_ratio}</td>
                        <td className="py-2 px-3 text-content-secondary">{row.trades_per_year}</td>
                      </tr>
                    );
                  })}
                  <tr className="bg-surface-subtle/60 text-content-muted">
                    <td className="py-2 px-3 font-sans whitespace-nowrap">
                      {isZh ? 'QQQ 买入并持有基准 (1x)' : 'QQQ Buy & Hold Benchmark (1x)'}
                    </td>
                    <td className="py-2 px-3 whitespace-nowrap">
                      {isZh ? '1x 无择时对照 · 100% 股 / 0% 金 / 0% 现金 · 0d Hold' : 'Passive 1x · 100% Eq / 0% Gold / 0% Cash · 0d Hold'}
                    </td>
                    <td className="py-2 px-3 text-content-primary">+{backtestData.qqq_cagr_pct}%</td>
                    <td className="py-2 px-3 text-negative">-{backtestData.qqq_max_drawdown_pct}%</td>
                    <td className="py-2 px-3 text-content-secondary">
                      {(backtestData.qqq_cagr_pct / Math.max(0.01, backtestData.qqq_max_drawdown_pct)).toFixed(2)} / —
                    </td>
                    <td className="py-2 px-3">0</td>
                  </tr>
                </tbody>
              </table>
              <div className="px-3 py-2 bg-surface-subtle/50 border-t border-border-subtle text-xs text-content-muted font-editorial flex flex-wrap items-center gap-3">
                <BilingualHoverCard termKey="Cash_Reserve_Waterfall">
                  <span className="underline decoration-dotted cursor-help">
                    {isZh
                      ? '现金占比说明：所有未满仓股指与月度黄金 (40%/35%/45% 上限) 的剩余资金 100% 自动泊入 SGOV/CBIL.TO 生息；各仓位之和恒等于 100%。'
                      : 'Cash % Waterfall: 100% − Equity − Monthly Gold (40%/35%/45% cap) − Bond (Multi-Asset) auto-parks in SGOV/CBIL.TO.'}
                  </span>
                </BilingualHoverCard>
                <span>·</span>
                <BilingualHoverCard termKey="MinHold_5D">
                  <span className="underline decoration-dotted cursor-help">
                    {isZh
                      ? '非对称持仓锁：仅在已持仓期间节流加仓频次，触发 0% 破位或 >=20% 降仓时立即零延迟逃生；Prism Shield 2x v2.0 已优化为 40% 迟滞 + 0日持仓锁。'
                      : 'Asymmetric Add-Only Hold: throttles adds only while invested, while 0% exits & >=20% defensive cuts fire IMMEDIATELY (Prism Shield 2x v2.0 uses 40% hyst + 0d hold).'}
                  </span>
                </BilingualHoverCard>
              </div>
            </div>
          )}

          {backtestData.payoff_ratio != null && (
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
              <div className="p-2.5 rounded-[4px] bg-surface-subtle border border-border-subtle">
                <div className="text-content-muted font-medium">
                  <BilingualHoverCard termKey="Payoff_Ratio_And_PF">
                    <span className="cursor-help">{isZh ? '波段胜率 (完成周期)' : 'Swing Win Rate'}</span>
                  </BilingualHoverCard>
                </div>
                <div className="font-mono font-semibold text-content-primary text-sm">
                  {backtestData.win_rate_pct ?? 0}% ({backtestData.swing_count ?? 0} {isZh ? '轮' : 'swings'})
                </div>
              </div>
              <div className="p-2.5 rounded-[4px] bg-surface-subtle border border-border-subtle">
                <div className="text-content-muted font-medium">{isZh ? '盈亏赔率 (均盈/均亏)' : 'Payoff Ratio (W/L)'}</div>
                <div className="font-mono font-semibold text-positive-text text-sm">
                  {backtestData.payoff_ratio}x (+{backtestData.avg_win_pct ?? 0}% / {backtestData.avg_loss_pct ?? 0}%)
                </div>
              </div>
              <div className="p-2.5 rounded-[4px] bg-surface-subtle border border-border-subtle">
                <div className="text-content-muted font-medium">{isZh ? '盈利因子 (Profit Factor)' : 'Profit Factor'}</div>
                <div className="font-mono font-semibold text-brand text-sm">
                  {backtestData.profit_factor ?? 0}
                </div>
              </div>
              <div className="p-2.5 rounded-[4px] bg-surface-subtle border border-border-subtle">
                <div className="text-content-muted font-medium">{isZh ? '历史最差 5日回撤' : 'Worst 5D Shock'}</div>
                <div className="font-mono font-semibold text-negative text-sm">
                  {backtestData.worst_5d_return_pct ?? 0}%
                </div>
              </div>
            </div>
          )}

          {backtestData.daily_hit_rate_pct != null && (
            <div className="p-3 rounded-[4px] bg-surface-subtle border border-border-subtle text-xs flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="prism-badge-neutral font-mono">
                  {isZh ? '策略数学基因 · 非单日猜涨跌' : 'STRATEGY EXPECTANCY DNA'}
                </span>
                <span className="font-mono font-semibold text-content-primary">
                  {isZh
                    ? `单日方向胜率 ${backtestData.daily_hit_rate_pct}% · 月度低于50%占比 ${backtestData.sub_50_month_pct ?? 0}%`
                    : `Daily Directional Hit Rate: ${backtestData.daily_hit_rate_pct}% · Months <50% Hit Rate: ${backtestData.sub_50_month_pct ?? 0}%`}
                </span>
              </div>
              <span className="font-editorial text-content-secondary">
                {isZh
                  ? `复利来源并非每天猜对涨跌，而是 ${backtestData.payoff_ratio ?? 0}x 盈亏赔率与熊市截断回撤。`
                  : `Edge comes from ${backtestData.payoff_ratio ?? 0}x payoff asymmetry & crash avoidance — not daily coin flips.`}
              </span>
            </div>
          )}

          {((backtestData.profit_lock_comparison && backtestData.profit_lock_comparison.length > 0) ||
            (backtestData.vol_throttle_comparison && backtestData.vol_throttle_comparison.length > 0)) && (
            <div className="rounded-[4px] border border-border-subtle bg-surface overflow-hidden">
              <button
                type="button"
                onClick={() => setShowModifiersLab((prev) => !prev)}
                className="w-full px-3 py-2.5 bg-surface-subtle hover:bg-surface-subtle/80 flex flex-wrap items-center justify-between gap-2 text-left cursor-pointer transition-colors"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-semibold text-content-primary font-editorial">
                    {isZh ? '可选风控修饰器敏感度实验室' : 'Optional Risk Modifiers Lab'}
                  </span>
                  <span className="prism-badge-neutral text-xs font-mono">{activeProfileLabel}</span>
                  <span className="text-xs font-mono text-content-muted">
                    {isZh
                      ? `分段锁利: ${profitLockMode} · 波动限仓: ${volThrottleMode}`
                      : `Profit-Lock: ${profitLockMode} · Vol Throttle: ${volThrottleMode}`}
                  </span>
                </div>
                <span className="inline-flex items-center gap-1 text-xs font-mono text-brand-text">
                  <span>{showModifiersLab ? (isZh ? '收起' : 'Collapse') : (isZh ? '展开对比' : 'Expand')}</span>
                  {showModifiersLab ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                </span>
              </button>

              {showModifiersLab && (
                <div className="border-t border-border-subtle">
                  <div className="px-3 py-2 bg-surface-subtle/40 border-b border-border-subtle flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 text-xs">
                      <button
                        type="button"
                        onClick={() => setModifierTab('profit_lock')}
                        className={`px-2.5 py-1 rounded-[4px] font-medium cursor-pointer transition-colors ${
                          modifierTab === 'profit_lock'
                            ? 'bg-brand text-white'
                            : 'bg-surface border border-border-subtle text-content-secondary hover:text-content-primary'
                        }`}
                      >
                        {isZh ? '分段锁利 T1/T2 对比' : 'Profit-Lock T1/T2'}
                      </button>
                      <button
                        type="button"
                        onClick={() => setModifierTab('vol_throttle')}
                        className={`px-2.5 py-1 rounded-[4px] font-medium cursor-pointer transition-colors ${
                          modifierTab === 'vol_throttle'
                            ? 'bg-brand text-white'
                            : 'bg-surface border border-border-subtle text-content-secondary hover:text-content-primary'
                        }`}
                      >
                        {isZh ? '波动率动态限仓 (^VXN/^VIX)' : 'Vol-Regime Throttle (^VXN/^VIX)'}
                      </button>
                    </div>
                    <span className="text-xs font-editorial text-content-muted">
                      {isZh ? '点击任意档位行直接切换参数，以上方激活档案净值对比' : `Click any row to switch modifier on ${activeProfileLabel}`}
                    </span>
                  </div>

                  {modifierTab === 'profit_lock' &&
                    backtestData.profit_lock_comparison &&
                    backtestData.profit_lock_comparison.length > 0 && (
                      <div className="overflow-x-auto">
                        <table className="min-w-full text-xs text-left">
                          <thead className="bg-surface-subtle/60 text-content-secondary border-b border-border-subtle font-medium">
                            <tr>
                              <th className="py-2 px-3">{isZh ? '分段锁利档位' : 'Profit-Lock Mode'}</th>
                              <th className="py-2 px-3 font-mono">{isZh ? '净年化 CAGR' : 'Net CAGR'}</th>
                              <th className="py-2 px-3 font-mono">{isZh ? '最大回撤' : 'Max DD'}</th>
                              <th className="py-2 px-3 font-mono">{isZh ? '卡玛比' : 'Calmar'}</th>
                              <th className="py-2 px-3 font-mono">{isZh ? '年换手' : 'Trades/Yr'}</th>
                              <th className="py-2 px-3 font-mono">{isZh ? '盈利因子' : 'PF / Win%'}</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-border-subtle bg-surface font-mono tabular-nums">
                            {backtestData.profit_lock_comparison.map((row) => (
                              <tr
                                key={row.profit_lock_mode}
                                onClick={() => onChangeProfitLockMode && onChangeProfitLockMode(row.profit_lock_mode)}
                                className={`transition-colors ${onChangeProfitLockMode ? 'cursor-pointer' : ''} ${
                                  row.is_selected ? 'bg-brand-bg/50 font-semibold' : 'hover:bg-surface-subtle'
                                }`}
                              >
                                <td className="py-2 px-3 font-sans text-content-primary flex items-center gap-2 whitespace-nowrap">
                                  <span>{isZh ? row.label_zh : row.label_en}</span>
                                  {row.is_selected && (
                                    <span className="prism-badge-brand text-xs">{isZh ? '当前激活' : 'Active'}</span>
                                  )}
                                </td>
                                <td className="py-2 px-3 text-positive-text">+{row.realistic_net_cagr_pct}%</td>
                                <td className="py-2 px-3 text-negative">-{row.max_drawdown_pct}%</td>
                                <td className="py-2 px-3 text-content-primary">{row.calmar_ratio}</td>
                                <td className="py-2 px-3 text-content-secondary">{row.trades_per_year}</td>
                                <td className="py-2 px-3 text-content-secondary">{row.profit_factor} / {row.win_rate_pct}%</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}

                  {modifierTab === 'vol_throttle' &&
                    backtestData.vol_throttle_comparison &&
                    backtestData.vol_throttle_comparison.length > 0 && (
                      <div className="overflow-x-auto">
                        <table className="min-w-full text-xs text-left">
                          <thead className="bg-surface-subtle/60 text-content-secondary border-b border-border-subtle font-medium">
                            <tr>
                              <th className="py-2 px-3">{isZh ? '波动率限仓档位' : 'Throttle Tier'}</th>
                              <th className="py-2 px-3 font-mono">{isZh ? '真实净年化 CAGR' : 'Net CAGR'}</th>
                              <th className="py-2 px-3 font-mono">{isZh ? '最大回撤' : 'Max DD'}</th>
                              <th className="py-2 px-3 font-mono">{isZh ? '卡玛比率' : 'Calmar'}</th>
                              <th className="py-2 px-3 font-mono">{isZh ? '触发限仓天数占比' : '% Days Throttled'}</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-border-subtle bg-surface font-mono tabular-nums">
                            {backtestData.vol_throttle_comparison.map((row) => (
                              <tr
                                key={row.vol_throttle_mode}
                                onClick={() => onChangeVolThrottleMode && onChangeVolThrottleMode(row.vol_throttle_mode)}
                                className={`transition-colors ${onChangeVolThrottleMode ? 'cursor-pointer' : ''} ${
                                  row.is_selected ? 'bg-brand-bg/50 font-semibold' : 'hover:bg-surface-subtle'
                                }`}
                              >
                                <td className="py-2 px-3 font-sans text-content-primary flex items-center gap-2 whitespace-nowrap">
                                  <span>{isZh ? row.label_zh : row.label_en}</span>
                                  {row.is_selected && (
                                    <span className="prism-badge-brand text-xs">{isZh ? '当前激活' : 'Active'}</span>
                                  )}
                                </td>
                                <td className="py-2 px-3 text-positive-text">+{row.realistic_net_cagr_pct}%</td>
                                <td className="py-2 px-3 text-negative">-{row.max_drawdown_pct}%</td>
                                <td className="py-2 px-3 text-content-primary">{row.calmar_ratio}</td>
                                <td className="py-2 px-3 text-content-secondary">{row.days_throttled_pct}%</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                </div>
              )}
            </div>
          )}

          <div className="h-56 w-full">
            <PrismSvgChart
              data={backtestData.equity_curve}
              xKey="year"
              height={224}
              formatY={(v) => `$${v >= 1000000 ? `${(v / 1000000).toFixed(1)}M` : `${(v / 1000).toFixed(0)}k`}`}
              series={[
                {
                  key: 'strategy_value',
                  label: isZh ? '策略净值 (已扣息)' : 'Strategy Curve (Net of Drag)',
                  color: 'var(--accent-brand)',
                  strokeWidth: 2,
                  fillArea: true,
                  fillOpacity: 0.14,
                  formatValue: (v) => `$${v.toLocaleString(undefined, { maximumFractionDigits: 0 })}`,
                },
                {
                  key: 'qqq_value',
                  label: 'QQQ Buy & Hold',
                  color: 'var(--accent-positive)',
                  strokeWidth: 1.75,
                  dashArray: '4 4',
                  formatValue: (v) => `$${v.toLocaleString(undefined, { maximumFractionDigits: 0 })}`,
                },
              ]}
              ariaLabel="Systematic strategy vs QQQ equity curve"
            />
          </div>

          <p className="p-3.5 rounded bg-surface-subtle border border-border-subtle text-xs text-content-secondary leading-relaxed">
            {isZh ? backtestData.audit_disclosure_zh : backtestData.audit_disclosure_en}
          </p>

          <GlossaryModal
            isOpen={showBacktestGlossary}
            onClose={() => setShowBacktestGlossary(false)}
            titleEn="Strategy Engine & Backtest Auditor Glossary"
            titleZh="策略回测、分档锁利与波动率风控词典"
            subtitleEn="Full definitions for SR (Sharpe Ratio), Calmar, Deflated SR, Vol Throttle, Profit Lock T1/T2, Cash % Waterfall & 5d Min-Hold."
            subtitleZh="详尽阐释夏普比率 (SR)、卡玛、去偏夏普 (DSR)、高波限仓、分段锁利 T1/T2 与 5日最小持仓原理。"
            termKeys={['CAGR', 'CalmarRatio', 'SharpeRatio', 'MaxDrawdown', 'WinRate', 'Payoff_Ratio_And_PF', 'Vol_Regime_Throttle', 'Profit_Lock_T1_T2', 'Cash_Reserve_Waterfall', 'MinHold_5D', 'Hysteresis_Band']}
            isZh={isZh}
          />
        </>
      )}
    </div>
  );
};
