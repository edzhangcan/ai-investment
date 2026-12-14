import React, { useState, useEffect } from 'react';
import { useLanguage } from '../context/LanguageContext';
import { fetchStockBacktestApi } from '../api/client';
import { BilingualHoverCard } from './BilingualHoverCard';
import {
  LineChart as ChartIcon,
  TrendingUp,
  ShieldAlert,
  RefreshCw,
  Activity,
  Layers,
  ArrowDownRight
} from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  Line,
  XAxis,
  YAxis,
  Tooltip as RechartsTooltip,
  CartesianGrid
} from 'recharts';
import {
  DrawdownEvent,
  UnderwaterPoint,
  RebalanceComparison
} from '../types';

interface BacktestViewerProps {
  symbol: string;
}

interface EquityPoint {
  year: string;
  value: number;
  benchmark_value: number;
  portfolio_return_pct?: number;
  benchmark_return_pct?: number;
}

interface AnnualBreakdownItem {
  year: string;
  portfolio_return_pct: number;
  benchmark_return_pct: number;
  alpha_pct: number;
}

interface BacktestResponsePayload {
  portfolio_symbols: string[];
  benchmark: string;
  period_years: number;
  start_year: string;
  end_year: string;
  cagr_pct: number;
  benchmark_cagr_pct: number;
  alpha_cagr_pct: number;
  sharpe_ratio: number;
  calmar_ratio?: number;
  robust_3y_calmar_ratio?: number;
  max_drawdown_pct: number;
  win_rate_pct: number;
  total_return_pct: number;
  benchmark_total_return_pct: number;
  summary_note: string;
  equity_curve: EquityPoint[];
  annual_breakdown: AnnualBreakdownItem[];
  is_synthetic_fallback?: boolean;
  underwater_curve?: UnderwaterPoint[];
  drawdown_events?: DrawdownEvent[];
  rebalancing_simulation?: RebalanceComparison;
}

export const BacktestViewer: React.FC<BacktestViewerProps> = ({ symbol }) => {
  const { language, t } = useLanguage();
  const [benchmark, setBenchmark] = useState<'SPY' | 'XIU.TO'>(symbol.endsWith('.TO') || symbol.endsWith('.V') ? 'XIU.TO' : 'SPY');
  const [chartView, setChartView] = useState<'equity' | 'drawdown'>('equity');
  const [data, setData] = useState<BacktestResponsePayload | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  // Automatically sync benchmark to TSX 60 for Canadian assets and S&P 500 for US assets
  useEffect(() => {
    setBenchmark(symbol.endsWith('.TO') || symbol.endsWith('.V') ? 'XIU.TO' : 'SPY');
  }, [symbol]);

  useEffect(() => {
    const fetchBacktest = async () => {
      setLoading(true);
      try {
        const json = await fetchStockBacktestApi<BacktestResponsePayload>(symbol, benchmark, language);
        setData(json);
      } catch (e) {
        console.warn("Backtest fetch error:", e);
      } finally {
        setLoading(false);
      }
    };
    fetchBacktest();
  }, [symbol, benchmark, language]);

  if (loading) {
    return (
      <div className="prism-card p-6 flex items-center justify-center min-h-[260px]">
        <div className="flex items-center gap-3 text-content-muted text-xs">
          <ChartIcon className="w-5 h-5 animate-spin text-brand" />
          <span>Running 5-Year Quantitative Backtest against {benchmark}...</span>
        </div>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="prism-card p-6 md:p-8 mb-8">
      {/* Header */}
      <div className="prism-section-head flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div className="flex items-start gap-2.5">
          <ChartIcon className="w-5 h-5 text-brand mt-1 shrink-0" />
          <div>
            <h3 className="text-xl font-semibold text-content-primary flex items-center gap-2">
              <BilingualHoverCard termKey="Backtest">
                {t.backtestTitle}
              </BilingualHoverCard>
            </h3>
            <p className="text-xs md:text-sm text-content-secondary mt-0.5">
              {t.backtestSubtitle}
            </p>
          </div>
        </div>

        {/* Benchmark Switcher Buttons */}
        <div className="flex items-center gap-1.5 bg-surface-subtle p-1 rounded border border-border-subtle text-xs font-mono">
          <button
            onClick={() => setBenchmark('SPY')}
            className={`h-7 px-3 rounded font-medium transition-colors inline-flex items-center cursor-pointer ${
              benchmark === 'SPY'
                ? 'bg-brand text-white'
                : 'text-content-secondary hover:text-content-primary hover:bg-surface'
            }`}
          >
            S&P 500 (SPY)
          </button>
          <button
            onClick={() => setBenchmark('XIU.TO')}
            className={`h-7 px-3 rounded font-medium transition-colors inline-flex items-center cursor-pointer ${
              benchmark === 'XIU.TO'
                ? 'bg-brand text-white'
                : 'text-content-secondary hover:text-content-primary hover:bg-surface'
            }`}
          >
            TSX 60 (XIU.TO)
          </button>
        </div>
      </div>

      {data.is_synthetic_fallback && (
        <div className="mb-4 p-3 rounded bg-warning-bg border border-warning-border text-xs text-warning-text">
          {language === 'zh'
            ? '提示：部分标的历史行情暂离线，本回测包含确定性模型估算年度收益，仅供参考。'
            : 'Notice: Live 5-year Yahoo history unavailable for one or more symbols; fallback model estimates included.'}
        </div>
      )}

      {/* Summary Note Banner */}
      <div className="prism-surface-subtle p-4 mb-6 flex items-start gap-2.5">
        <TrendingUp className="w-4 h-4 text-positive shrink-0 mt-1" />
        <p className="text-sm text-content-secondary leading-relaxed">{data.summary_note}</p>
      </div>

      {/* 6 Quantitative Metrics Row */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 mb-6">
        <div className="prism-surface-subtle p-3.5">
          <div className="text-xs text-content-muted font-medium mb-1">
            <BilingualHoverCard termKey="CAGR">
              {t.cagr}
            </BilingualHoverCard>
          </div>
          <div className="text-base font-semibold font-mono text-positive">+{data.cagr_pct}%</div>
          <div className="text-xs font-mono text-content-muted mt-0.5">Vs {data.benchmark}: +{data.benchmark_cagr_pct}%</div>
        </div>

        <div className="prism-surface-subtle p-3.5">
          <div className="text-xs text-content-muted font-medium mb-1">
            <BilingualHoverCard termKey="SharpeRatio">
              {t.sharpeRatio}
            </BilingualHoverCard>
          </div>
          <div className="text-base font-semibold font-mono text-brand">{data.sharpe_ratio}</div>
          <div className="text-xs text-content-muted mt-0.5">{t.riskFreeRate}</div>
        </div>

        <div className="prism-surface-subtle p-3.5">
          <div className="text-xs text-content-muted font-medium mb-1">
            <span>{language === 'zh' ? '卡玛比率 Calmar' : 'Calmar Ratio'}</span>
          </div>
          <div className="text-base font-semibold font-mono text-warning-text">
            {data.calmar_ratio ?? (Math.round((data.cagr_pct / Math.max(0.01, data.max_drawdown_pct)) * 100) / 100)}
          </div>
          <div className="text-xs font-mono text-content-muted mt-0.5">
            {data.robust_3y_calmar_ratio ? `3Y: ${data.robust_3y_calmar_ratio}` : 'CAGR / MaxDD'}
          </div>
        </div>

        <div className="prism-surface-subtle p-3.5">
          <div className="text-xs text-content-muted font-medium mb-1">
            <BilingualHoverCard termKey="MaxDrawdown">
              {t.maxDrawdown}
            </BilingualHoverCard>
          </div>
          <div className="text-base font-semibold font-mono text-negative">-{data.max_drawdown_pct}%</div>
          <div className="text-xs text-content-muted mt-0.5">{t.peakToTroughRisk}</div>
        </div>

        <div className="prism-surface-subtle p-3.5">
          <div className="text-xs text-content-muted font-medium mb-1">
            <BilingualHoverCard termKey="WinRate">
              {t.winRate}
            </BilingualHoverCard>
          </div>
          <div className="text-base font-semibold font-mono text-content-primary">{data.win_rate_pct}%</div>
          <div className="text-xs text-content-muted mt-0.5">{t.outperformedBenchmark}</div>
        </div>

        <div className="prism-surface-subtle p-3.5">
          <div className="text-xs text-content-muted font-medium mb-1">
            <span>{t.rebalanceBonusLabel}</span>
          </div>
          <div className={`text-base font-semibold font-mono ${
            (data.rebalancing_simulation?.rebalancing_bonus_bps ?? 0) >= 0 ? 'text-positive' : 'text-content-secondary'
          }`}>
            {data.rebalancing_simulation?.rebalancing_bonus_bps !== undefined
              ? `${data.rebalancing_simulation.rebalancing_bonus_bps > 0 ? '+' : ''}${data.rebalancing_simulation.rebalancing_bonus_bps} bps`
              : '0.0 bps'}
          </div>
          <div className="text-xs text-content-muted mt-0.5">
            {language === 'zh' ? '波动率收割' : 'Volatility Harvest'}
          </div>
        </div>
      </div>

      {/* Interactive Chart Container: Equity Growth ($10k) vs Underwater Drawdown (%) */}
      <div className="prism-surface-subtle p-5 mb-6">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 mb-4">
          <div className="flex items-center gap-2">
            {chartView === 'equity' ? (
              <TrendingUp className="w-4 h-4 text-positive" />
            ) : (
              <ArrowDownRight className="w-4 h-4 text-negative" />
            )}
            <h4 className="text-sm font-semibold text-content-primary">
              {chartView === 'equity'
                ? (language === 'zh' ? '5 年净值增长轨迹 ($10,000 初始本金)' : '5-Year Equity Growth Trajectory ($10,000 Initial)')
                : (language === 'zh' ? '历史水下回撤曲线 (Underwater Curve)' : t.underwaterDrawdownTitle)}
            </h4>
          </div>

          {/* Chart Mode Switcher */}
          <div className="flex items-center gap-1.5 bg-surface p-1 rounded border border-border-subtle text-xs">
            <button
              onClick={() => setChartView('equity')}
              className={`px-2.5 py-1 rounded font-medium transition-colors cursor-pointer ${
                chartView === 'equity'
                  ? 'bg-brand text-white'
                  : 'text-content-secondary hover:text-content-primary hover:bg-surface-subtle'
              }`}
            >
              {language === 'zh' ? '本金增值曲线' : 'Equity Growth'}
            </button>
            <button
              onClick={() => setChartView('drawdown')}
              className={`px-2.5 py-1 rounded font-medium transition-colors cursor-pointer ${
                chartView === 'drawdown'
                  ? 'bg-negative text-white'
                  : 'text-content-secondary hover:text-content-primary hover:bg-surface-subtle'
              }`}
            >
              {language === 'zh' ? '回撤深度曲线' : 'Underwater DD'}
            </button>
          </div>
        </div>

        {chartView === 'equity' ? (
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.equity_curve} margin={{ top: 10, right: 15, bottom: 5, left: 5 }}>
                <defs>
                  <linearGradient id="equityGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="var(--accent-brand)" stopOpacity={0.22} />
                    <stop offset="95%" stopColor="var(--accent-brand)" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border-subtle)" />
                <XAxis dataKey="year" tick={{ fontSize: 12, fill: 'var(--text-muted)' }} />
                <YAxis
                  tick={{ fontSize: 12, fill: 'var(--text-muted)' }}
                  domain={['dataMin - 1000', 'dataMax + 1000']}
                  tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`}
                />
                <RechartsTooltip
                  content={({ active, payload }) => {
                    if (active && payload && payload.length) {
                      const pt = payload[0].payload as EquityPoint;
                      return (
                        <div className="prism-modal-content p-3 text-xs space-y-1">
                          <div className="font-semibold font-mono text-content-primary border-b border-border-subtle pb-1 mb-1">{pt.year} Benchmark Comparison</div>
                          <div className="text-brand font-mono font-semibold flex justify-between gap-4">
                            <span>{symbol}:</span>
                            <span>${pt.value?.toLocaleString()} {pt.portfolio_return_pct !== undefined ? `(${pt.portfolio_return_pct >= 0 ? '+' : ''}${pt.portfolio_return_pct}%)` : ''}</span>
                          </div>
                          <div className="text-positive font-mono font-semibold flex justify-between gap-4">
                            <span>{data.benchmark}:</span>
                            <span>${pt.benchmark_value?.toLocaleString()} {pt.benchmark_return_pct !== undefined ? `(${pt.benchmark_return_pct >= 0 ? '+' : ''}${pt.benchmark_return_pct}%)` : ''}</span>
                          </div>
                        </div>
                      );
                    }
                    return null;
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="value"
                  name={symbol}
                  stroke="var(--accent-brand)"
                  strokeWidth={2.2}
                  fillOpacity={1}
                  fill="url(#equityGradient)"
                />
                <Line
                  type="monotone"
                  dataKey="benchmark_value"
                  name={data.benchmark}
                  stroke="var(--accent-positive)"
                  strokeWidth={1.75}
                  strokeDasharray="4 4"
                  dot={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.underwater_curve} margin={{ top: 10, right: 15, bottom: 5, left: -5 }}>
                <defs>
                  <linearGradient id="drawdownGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="var(--accent-negative)" stopOpacity={0.25} />
                    <stop offset="95%" stopColor="var(--accent-negative)" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border-subtle)" />
                <XAxis dataKey="year" tick={{ fontSize: 12, fill: 'var(--text-muted)' }} />
                <YAxis unit="%" tick={{ fontSize: 12, fill: 'var(--text-muted)' }} domain={['dataMin - 2', 0]} />
                <RechartsTooltip
                  content={({ active, payload }) => {
                    if (active && payload && payload.length) {
                      const pt = payload[0].payload as UnderwaterPoint;
                      return (
                        <div className="prism-modal-content p-3 text-xs font-mono space-y-1">
                          <div className="font-semibold text-content-primary mb-1">{pt.year} Status</div>
                          <div className="text-negative font-semibold">Drawdown: {pt.drawdown_pct}%</div>
                          <div className="text-content-muted">Value: ${pt.portfolio_value.toLocaleString()}</div>
                          <div className="text-content-muted">Peak: ${pt.peak_value.toLocaleString()}</div>
                        </div>
                      );
                    }
                    return null;
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="drawdown_pct"
                  stroke="var(--accent-negative)"
                  strokeWidth={2}
                  fillOpacity={1}
                  fill="url(#drawdownGradient)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Rebalancing Simulation & Drawdown Events Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
        {data.rebalancing_simulation && (
          <div className="prism-surface-subtle p-4 flex flex-col justify-between">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <RefreshCw className="w-4 h-4 text-brand" />
                <h4 className="text-sm font-semibold text-content-primary">
                  {language === 'zh' ? '动态再平衡对比 (Rebalancing Simulation)' : 'Rebalancing Simulation'}
                </h4>
              </div>
              <p className="text-xs md:text-sm text-content-secondary mb-3 leading-relaxed">
                {language === 'zh'
                  ? data.rebalancing_simulation.explanation_zh
                  : data.rebalancing_simulation.explanation_en}
              </p>
            </div>
            <div className="grid grid-cols-3 gap-2 bg-surface p-3 rounded border border-border-subtle text-center">
              <div>
                <span className="text-xs text-content-muted block">{language === 'zh' ? '自然漂移' : 'Drift CAGR'}</span>
                <span className="text-xs font-mono font-semibold text-content-secondary">+{data.rebalancing_simulation.drift_cagr_pct}%</span>
              </div>
              <div>
                <span className="text-xs text-content-muted block">{language === 'zh' ? '动态再平衡' : 'Rebalanced'}</span>
                <span className="text-xs font-mono font-semibold text-positive">+{data.rebalancing_simulation.quarterly_rebalanced_cagr_pct}%</span>
              </div>
              <div>
                <span className="text-xs text-content-muted block">{language === 'zh' ? '超额收割' : 'Bonus'}</span>
                <span className="text-xs font-mono font-semibold text-brand">
                  {data.rebalancing_simulation.rebalancing_bonus_bps > 0 ? '+' : ''}{data.rebalancing_simulation.rebalancing_bonus_bps} bps
                </span>
              </div>
            </div>
          </div>
        )}

        {/* Drawdown Events Card */}
        <div className="prism-surface-subtle p-4">
          <div className="flex items-center gap-2 mb-2.5">
            <ShieldAlert className="w-4 h-4 text-warning" />
            <h4 className="text-sm font-semibold text-content-primary">
              {language === 'zh' ? '历史大级别回撤事件 (≥10% Drawdowns)' : 'Major Drawdown Events (≥10%)'}
            </h4>
          </div>
          {data.drawdown_events && data.drawdown_events.length > 0 ? (
            <div className="divide-y divide-border-subtle bg-surface rounded border border-border-subtle px-3">
              {data.drawdown_events.map((evt, idx) => (
                <div key={idx} className="py-2.5 text-xs flex items-center justify-between font-mono">
                  <div>
                    <span className="font-semibold text-negative">-{evt.depth_pct}%</span>
                    <span className="text-content-muted mx-1.5">·</span>
                    <span className="text-content-secondary">{evt.peak_date.slice(0, 4)} → {evt.trough_date.slice(0, 4)}</span>
                  </div>
                  <div className="text-xs text-content-muted">
                    {evt.recovery_date ? `Recovered ${evt.recovery_date.slice(0, 4)}` : 'Ongoing Recovery'}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="p-4 text-center text-content-muted text-xs">
              {language === 'zh' ? '该标的在回测周期内未发生超过 10% 的严重回撤。' : 'No major drawdowns exceeding 10% recorded during this period.'}
            </div>
          )}
        </div>
      </div>

      {/* Annual Breakdown Table */}
      <div className="overflow-x-auto border border-border-subtle rounded bg-surface">
        <table className="w-full text-left text-xs">
          <thead className="bg-surface-subtle text-content-muted font-mono font-medium border-b border-border-strong">
            <tr>
              <th className="p-3.5">{t.filingYear}</th>
              <th className="p-3.5 text-positive font-semibold">{symbol} {t.returnHeader}</th>
              <th className="p-3.5 text-content-secondary">{data.benchmark} {t.returnHeader}</th>
              <th className="p-3.5 text-right font-semibold">
                <BilingualHoverCard termKey="Alpha">
                  {t.alpha}
                </BilingualHoverCard>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border-subtle bg-surface">
            {data.annual_breakdown.map((row) => (
              <tr key={row.year} className="hover:bg-surface-subtle transition-colors">
                <td className="p-3.5 font-semibold font-mono text-content-primary">{row.year}</td>
                <td className="p-3.5 font-mono font-semibold text-positive">
                  {row.portfolio_return_pct >= 0 ? `+${row.portfolio_return_pct}%` : `${row.portfolio_return_pct}%`}
                </td>
                <td className="p-3.5 font-mono text-content-secondary">
                  {row.benchmark_return_pct >= 0 ? `+${row.benchmark_return_pct}%` : `${row.benchmark_return_pct}%`}
                </td>
                <td className="p-3.5 text-right font-mono font-semibold">
                  <span className={`text-xs ${
                    row.alpha_pct >= 0
                      ? 'prism-badge-positive'
                      : 'prism-badge-negative'
                  }`}>
                    {row.alpha_pct >= 0 ? `+${row.alpha_pct}%` : `${row.alpha_pct}%`}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
