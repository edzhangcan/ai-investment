import React from 'react';
import { ShieldAlert } from 'lucide-react';
import { StockTrackingItem } from '../../types';

export interface SleepTestGuardrailPanelProps {
  holdings: StockTrackingItem[];
  totalHoldingsDollars: number;
  holdingsSharePct: number;
  monthlyExpense: number;
  setMonthlyExpense: (val: number) => void;
  crashDropPct: 15 | 25 | 40;
  setCrashDropPct: (val: 15 | 25 | 40) => void;
  simulatedCrashDip: number;
  cashRunwayMonths: number;
  isZh: boolean;
}

export const SleepTestGuardrailPanel: React.FC<SleepTestGuardrailPanelProps> = ({
  holdings,
  totalHoldingsDollars,
  holdingsSharePct,
  monthlyExpense,
  setMonthlyExpense,
  crashDropPct,
  setCrashDropPct,
  simulatedCrashDip,
  cashRunwayMonths,
  isZh,
}) => (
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

);
