import React from 'react';
import { Calculator, AlertTriangle, LineChart as ChartIcon } from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  Line,
  XAxis,
  YAxis,
  Tooltip as RechartsTooltip,
  CartesianGrid,
} from 'recharts';
import { BilingualHoverCard } from '../BilingualHoverCard';
import { TooBusyBacktestResponse, TooBusyRebalanceResponse } from '../../types';

interface RebalanceAndBacktestProps {
  vehicles: { long_etf: string; short_etf: string; cash_etf: string };
  accountType: 'ROTH_IRA' | 'TFSA' | 'RRSP' | 'TAXABLE';
  onChangeAccountType: (val: 'ROTH_IRA' | 'TFSA' | 'RRSP' | 'TAXABLE') => void;
  cashBalance: string;
  onChangeCashBalance: (val: string) => void;
  longShares: string;
  onChangeLongShares: (val: string) => void;
  shortShares: string;
  onChangeShortShares: (val: string) => void;
  cashEtfShares: string;
  onChangeCashEtfShares: (val: string) => void;
  hysteresisPct: string;
  onChangeHysteresisPct: (val: string) => void;
  onSubmitTicket: (e: React.FormEvent) => void;
  calcLoading: boolean;
  ticketData: TooBusyRebalanceResponse | null;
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
 * Interactive <$10K Whole-Share EOD Rebalance Calculator + Honest Leveraged Backtest Auditor.
 */
export const TooBusyRebalanceAndBacktest: React.FC<RebalanceAndBacktestProps> = ({
  vehicles,
  accountType,
  onChangeAccountType,
  cashBalance,
  onChangeCashBalance,
  longShares,
  onChangeLongShares,
  shortShares,
  onChangeShortShares,
  cashEtfShares,
  onChangeCashEtfShares,
  hysteresisPct,
  onChangeHysteresisPct,
  onSubmitTicket,
  calcLoading,
  ticketData,
  horizon,
  onChangeHorizon,
  backtestData,
  isZh,
}) => {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
      <div className="lg:col-span-5 prism-card p-6">
        <div className="prism-section-head flex items-start gap-2.5">
          <Calculator className="w-4 h-4 text-positive mt-1 shrink-0" />
          <div>
            <h3 className="text-base font-semibold text-content-primary">
              <BilingualHoverCard termKey="Hysteresis_Band">
                <span>{isZh ? '<$10K 迷你账户尾盘调仓计算器' : '<$10K Small-Account EOD Rebalance Ticket'}</span>
              </BilingualHoverCard>
            </h3>
            <p className="text-xs text-content-muted mt-0.5">
              {isZh ? '含 10% 迟滞防磨损过滤，自动先卖后买释放资金（自动保存）' : 'Includes 10% hysteresis filter & SELL-before-BUY whole-share sequencing'}
            </p>
          </div>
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

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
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
                max="25"
                value={hysteresisPct}
                onChange={(e) => onChangeHysteresisPct(e.target.value)}
                className="w-full bg-surface border border-border-subtle rounded px-2.5 py-2 font-mono font-medium text-content-primary"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={calcLoading}
            className="w-full py-2.5 bg-brand hover:bg-brand-hover text-white rounded text-xs font-medium transition-colors cursor-pointer"
          >
            {calcLoading
              ? (isZh ? '正在实时计算尾盘调仓单...' : 'Calculating Live EOD Orders...')
              : (isZh ? '基于实时现价生成 15:50 EST 调仓单' : 'Generate Live 15:50 EST Whole-Share Ticket')}
          </button>
        </form>

        {ticketData && (
          <div className="mt-4 pt-4 border-t border-border-subtle space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-content-secondary">
                {isZh ? '账户总净值:' : 'Total Portfolio Equity:'}{' '}
                <strong className="font-mono text-content-primary">${ticketData.total_equity.toLocaleString()}</strong>
              </span>
              <span
                className={`text-xs ${
                  ticketData.rebalance_required ? 'prism-badge-warning' : 'prism-badge-positive'
                }`}
              >
                {ticketData.rebalance_required
                  ? (isZh ? '需要调仓 (REBALANCE)' : 'REBALANCE REQUIRED')
                  : (isZh ? '无需交易 (HOLD)' : 'HOLD (WITHIN HYSTERESIS)')}
              </span>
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

            {ticketData.friction_warnings.map((w, i) => (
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

      <div className="lg:col-span-7 prism-card p-6">
        <div className="prism-section-head flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-2.5">
            <ChartIcon className="w-4 h-4 text-brand mt-1 shrink-0" />
            <div>
              <h3 className="text-base font-semibold text-content-primary">
                <BilingualHoverCard termKey="Financing_Drag_Audit">
                  <span>{isZh ? '真实杠杆融资损耗回测审计 ($10,000 本金)' : 'Honest Leveraged Backtest Auditor ($10,000 Initial)'}</span>
                </BilingualHoverCard>
              </h3>
              <p className="text-xs text-content-muted mt-0.5">
                {isZh ? '扣除 2倍联邦基金利率借贷成本 + 0.95% 管理费 + 5 bps 滑点' : 'Deducts 2x Fed Funds swap borrowing drag + 0.95% ER + 5 bps slippage'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-1.5 bg-surface-subtle p-1 rounded border border-border-subtle text-xs">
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

        {backtestData && (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 mb-4">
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
                  {backtestData.calmar_ratio} / {backtestData.deflated_sharpe_ratio}
                </div>
                <div className="text-xs font-mono text-content-muted">M=350 Adjusted</div>
              </div>
              <div className="p-3 rounded bg-surface-subtle border border-border-subtle">
                <div className="text-xs text-content-muted font-medium">
                  <BilingualHoverCard termKey="Hysteresis_Band"><span>Trades / Year</span></BilingualHoverCard>
                </div>
                <div className="text-base font-semibold text-content-primary font-mono">{backtestData.trades_per_year}</div>
                <div className="text-xs font-mono text-content-muted">~{(backtestData.trades_per_year / 52).toFixed(1)} / wk</div>
              </div>
            </div>

            <div className="h-56 w-full mb-4">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={backtestData.equity_curve} margin={{ top: 10, right: 15, bottom: 5, left: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border-subtle)" />
                  <XAxis dataKey="year" tick={{ fontSize: 12, fill: 'var(--text-muted)' }} />
                  <YAxis
                    tick={{ fontSize: 12, fill: 'var(--text-muted)' }}
                    tickFormatter={(v) => `$${v >= 1000000 ? `${(v / 1000000).toFixed(1)}M` : `${(v / 1000).toFixed(0)}k`}`}
                  />
                  <RechartsTooltip
                    contentStyle={{
                      backgroundColor: 'var(--bg-surface)',
                      borderColor: 'var(--border-subtle)',
                      color: 'var(--text-primary)',
                      borderRadius: '4px',
                      fontSize: '12px',
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="strategy_value"
                    name="EOD Kanban (Realistic Net)"
                    stroke="var(--accent-brand)"
                    strokeWidth={2}
                    fill="var(--accent-brand)"
                    fillOpacity={0.14}
                  />
                  <Line
                    type="monotone"
                    dataKey="qqq_value"
                    name="QQQ Buy & Hold"
                    stroke="var(--accent-positive)"
                    strokeWidth={1.75}
                    strokeDasharray="4 4"
                    dot={false}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>

            <p className="p-3.5 rounded bg-surface-subtle border border-border-subtle text-xs text-content-secondary leading-relaxed">
              {isZh ? backtestData.audit_disclosure_zh : backtestData.audit_disclosure_en}
            </p>
          </>
        )}
      </div>
    </div>
  );
};
