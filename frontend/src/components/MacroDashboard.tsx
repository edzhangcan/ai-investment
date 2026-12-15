import React, { useState, useEffect, useCallback, useRef } from 'react';
import { RefreshCw, Activity, ShieldAlert, TrendingUp, BookOpen } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { fetchMacroQuantRegimeApi } from '../api/client';
import { MacroQuantRegimeResponse } from '../types';
import { BilingualHoverCard } from './BilingualHoverCard';
import { GlossaryModal } from './GlossaryModal';

const SIGNAL_BADGE: Record<string, string> = {
  ON: 'prism-badge-positive',
  CAUTION: 'prism-badge-warning',
  OFF: 'prism-badge-negative',
};

/**
 * Simplified 1-Screen Cross-Asset Quant Macro Regime View:
 *  1. Rates, Liquidity & Live 1x/2x/3x Financing + Volatility Drag Comparator
 *  2. 5-Asset Cross-Asset Trend Matrix (^NDX, GLD, CBIL.TO/SGOV, TLT, CAD=X)
 *  3. Volatility Term Structure (^VXN/^VIX/^VIX3M) & Credit (HYG) Stress Monitor
 */
export const MacroDashboard: React.FC = () => {
  const { language } = useLanguage();
  const isZh = language === 'zh';

  const [regime, setRegime] = useState<MacroQuantRegimeResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [showGlossary, setShowGlossary] = useState<boolean>(false);
  const abortRef = useRef<AbortController | null>(null);

  const loadQuantRegime = useCallback(
    async (forceRefresh = false) => {
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      if (forceRefresh) setRefreshing(true);
      else if (!regime) setLoading(true);
      setErrorMsg(null);
      try {
        const res = await fetchMacroQuantRegimeApi(true, forceRefresh, language, ctrl.signal);
        if (abortRef.current === ctrl) setRegime(res);
      } catch (err: unknown) {
        if (err instanceof Error && err.name === 'AbortError') return;
        setErrorMsg(err instanceof Error ? err.message : 'Failed to load macro regime');
      } finally {
        if (abortRef.current === ctrl) {
          setLoading(false);
          setRefreshing(false);
        }
      }
    },
    [language]
  );

  useEffect(() => {
    loadQuantRegime(false);
    return () => {
      abortRef.current?.abort();
    };
  }, [loadQuantRegime]);

  if (loading && !regime) {
    return (
      <div className="prism-card p-12 flex flex-col items-center justify-center gap-3 text-content-muted">
        <RefreshCw className="w-6 h-6 animate-spin text-brand" />
        <p className="text-xs font-mono">
          {isZh ? '正在同步跨资产趋势水温与 2x/3x 融资磨损...' : 'Loading cross-asset trend regime & 2x/3x financing drag...'}
        </p>
      </div>
    );
  }

  if (errorMsg && !regime) {
    return (
      <div className="prism-card p-8 text-center space-y-3 border-brand">
        <ShieldAlert className="w-7 h-7 text-brand mx-auto" />
        <p className="text-xs font-mono text-content-secondary">{errorMsg}</p>
        <button
          type="button"
          onClick={() => loadQuantRegime(true)}
          className="px-4 py-2 bg-brand text-white rounded-[4px] text-xs font-medium cursor-pointer"
        >
          {isZh ? '重试加载' : 'Retry'}
        </button>
      </div>
    );
  }

  if (!regime) return null;

  const { cross_asset_matrix, vol_credit_stress, rates_and_drag } = regime;
  const dragEst = rates_and_drag.leverage_drag_estimate;

  return (
    <div className="space-y-5">
      {/* Masthead */}
      <div className="prism-card p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Activity className="w-4 h-4 text-brand" />
            <h2 className="text-lg md:text-xl font-semibold text-content-primary font-editorial">
              {isZh ? '跨资产量化水温与杠杆磨损雷达' : 'Cross-Asset Quant Regime & Leverage Drag Radar'}
            </h2>
            <span className="prism-badge-neutral font-mono">{regime.source}</span>
          </div>
          <p className="text-xs text-content-secondary mt-1 font-editorial">
            {isZh
              ? '专为指数 + 黄金 + 国债量化体系设计：监控 2x/3x 实盘波动衰减、黄金/美债/汇市趋势与 VIX 期限压力。'
              : 'Built for systematic index + gold + cash sizing: tracks 2x/3x variance + financing drag, 5-asset trend gates, and vol term structure.'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={() => setShowGlossary(true)}
            className="h-8 px-3 bg-surface-subtle hover:border-brand border border-border-subtle text-content-primary rounded-[4px] text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer"
          >
            <BookOpen className="w-3.5 h-3.5 text-brand" />
            <span>{isZh ? '宏观指标词典' : 'Macro Glossary'}</span>
          </button>
          <button
            type="button"
            onClick={() => loadQuantRegime(true)}
            disabled={refreshing}
            className="h-8 px-3.5 bg-brand hover:bg-brand-hover text-white rounded-[4px] text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
            <span>{isZh ? '刷新跨资产水温' : 'Refresh Regime'}</span>
          </button>
        </div>
      </div>

      {/* Panel 1: Top Strip — Rates, Liquidity & Live 2x vs 3x Financing + Volatility Drag Comparator */}
      <section className="prism-card p-5 space-y-4">
        <div className="prism-section-head flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-content-primary font-editorial">
              <BilingualHoverCard termKey="Financing_Drag_Audit">
                <span>
                  {isZh ? '1. 利率基准与 1x / 2x / 3x 年化损耗测算器' : '1. Policy Rates & Live 1x / 2x / 3x Volatility + Financing Drag'}
                </span>
              </BilingualHoverCard>
            </h3>
            <p className="text-xs text-content-muted">
              {isZh
                ? `基于有效波动率 σ = ${dragEst.sigma_pct_used}% 与 ^IRX 短债利率 ${dragEst.rf_pct_used}% 动态测算`
                : `Live formula at eff. σ = ${dragEst.sigma_pct_used}% and ^IRX T-Bill rf = ${dragEst.rf_pct_used}% (${rates_and_drag.drag_rf_source || 'BENCHMARK'})`}
            </p>
            {rates_and_drag.policy_rates_provenance && (
              <div className="mt-1 flex flex-wrap items-center gap-2">
                <span className="prism-badge-neutral font-mono text-xs">
                  {isZh
                    ? `央行固定基准 · ${rates_and_drag.policy_rates_provenance.fed_funds_as_of}`
                    : `STATIC POLICY BENCHMARK · AS OF ${rates_and_drag.policy_rates_provenance.fed_funds_as_of}`}
                </span>
                <p className="text-xs text-content-muted font-editorial">
                  {isZh ? rates_and_drag.policy_rates_provenance.note_zh : rates_and_drag.policy_rates_provenance.note_en}
                </p>
              </div>
            )}
          </div>
          {dragEst.excess_drag_warning && (
            <span className="prism-badge-brand font-mono">
              {isZh ? '3x 损耗 > 25%/年 · 建议优先 2x' : '3x DRAG > 25%/YR · PREFER 2x'}
            </span>
          )}
        </div>

        {/* Policy Rates & FX */}
        <div className="grid grid-cols-2 sm:grid-cols-6 gap-2.5 text-xs font-mono tabular-nums">
          <div className="p-2.5 rounded-[4px] bg-surface-subtle border border-border-subtle">
            <div className="text-content-muted font-sans"><BilingualHoverCard termKey="FedFunds"><span>Fed Funds</span></BilingualHoverCard></div>
            <div className="text-sm font-semibold text-content-primary">{rates_and_drag.fed_funds_pct}%</div>
          </div>
          <div className="p-2.5 rounded-[4px] bg-surface-subtle border border-border-subtle">
            <div className="text-content-muted font-sans"><BilingualHoverCard termKey="BoCRate"><span>BoC Rate</span></BilingualHoverCard></div>
            <div className="text-sm font-semibold text-content-primary">{rates_and_drag.boc_rate_pct}%</div>
          </div>
          <div className="p-2.5 rounded-[4px] bg-surface-subtle border border-border-subtle">
            <div className="text-content-muted font-sans"><BilingualHoverCard termKey="TNX_10Y"><span>US 10Y (^TNX)</span></BilingualHoverCard></div>
            <div className="text-sm font-semibold text-content-primary">{rates_and_drag.us_10y_pct}%</div>
          </div>
          <div className="p-2.5 rounded-[4px] bg-surface-subtle border border-border-subtle">
            <div className="text-content-muted font-sans"><BilingualHoverCard termKey="Spread_10Y_2Y"><span>10Y–2Y Spread</span></BilingualHoverCard></div>
            <div className={`text-sm font-semibold ${rates_and_drag.yield_spread_10y_2y < 0 ? 'text-brand' : 'text-positive'}`}>
              {rates_and_drag.yield_spread_10y_2y > 0 ? '+' : ''}{rates_and_drag.yield_spread_10y_2y}%
            </div>
          </div>
          <div className="p-2.5 rounded-[4px] bg-surface-subtle border border-border-subtle">
            <div className="text-content-muted font-sans"><BilingualHoverCard termKey="DXY_Index"><span>DXY Index</span></BilingualHoverCard></div>
            <div className="text-sm font-semibold text-content-primary">{rates_and_drag.dxy_price}</div>
          </div>
          <div className="p-2.5 rounded-[4px] bg-surface-subtle border border-border-subtle">
            <div className="text-content-muted font-sans"><BilingualHoverCard termKey="USD_CAD_FX"><span>USD / CAD</span></BilingualHoverCard></div>
            <div className="text-sm font-semibold text-content-primary">{rates_and_drag.usdcad_rate}</div>
          </div>
        </div>

        {/* 1x / 2x / 3x Drag Comparator */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {dragEst.tiers.map((tier) => {
            const highlightVermilion = tier.leverage === 3 && tier.total_annual_drag_pct > 25.0;
            const isPrism2x = tier.leverage === 2;
            return (
              <div
                key={tier.label}
                className={`p-3.5 rounded-[4px] border space-y-1.5 ${
                  highlightVermilion
                    ? 'border-brand bg-brand-bg/45'
                    : isPrism2x
                      ? 'border-positive-border bg-positive-bg/30'
                      : 'border-border-subtle bg-surface-subtle'
                }`}
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-content-primary font-mono">
                    {tier.label} {tier.leverage === 2 ? (isZh ? '(Prism Shield 2x)' : '(Prism Shield 2x)') : tier.leverage === 3 ? (isZh ? '(3x 成长杠杆)' : '(3x Leverage)') : (isZh ? '(现货基准)' : '(Unleveraged)')}
                  </span>
                  <span className={`font-mono font-semibold ${highlightVermilion ? 'text-brand' : isPrism2x ? 'text-positive-text' : 'text-content-primary'}`}>
                    -{tier.total_annual_drag_pct}% / yr
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2 text-xs font-mono text-content-muted tabular-nums">
                  <BilingualHoverCard termKey="Vol_Drag"><span>Vol: -{tier.vol_drag_pct}%</span></BilingualHoverCard>
                  <BilingualHoverCard termKey="Swap_Drag"><span>Swap: -{tier.financing_drag_pct}%</span></BilingualHoverCard>
                  <BilingualHoverCard termKey="ER_Ratio"><span>ER: -{tier.expense_ratio_pct}%</span></BilingualHoverCard>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Panel 2: Middle Ledger — 5-Asset Cross-Asset Trend Matrix */}
      <section className="prism-card p-5 space-y-3">
        <div className="prism-section-head flex items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-content-primary font-editorial">
            {isZh ? '2. 五大核心跨资产趋势矩阵 (^NDX · GLD · 国债 · TLT · CAD=X)' : '2. 5-Asset Cross-Asset Trend Matrix'}
          </h3>
          <TrendingUp className="w-4 h-4 text-brand" />
        </div>

        <div className="overflow-x-auto rounded-[4px] border border-border-subtle">
          <table className="min-w-full text-xs text-left">
            <thead className="bg-surface-subtle text-content-secondary border-b border-border-subtle font-medium">
              <tr>
                <th className="py-2.5 px-3">{isZh ? '资产标的 / 策略角色' : 'Asset / Role'}</th>
                <th className="py-2.5 px-3 font-mono">{isZh ? '现价' : 'Price'}</th>
                <th className="py-2.5 px-3 font-mono">{isZh ? '日涨跌' : '1D %'}</th>
                <th className="py-2.5 px-3 font-mono"><BilingualHoverCard termKey="SMA50_Trend"><span>vs 50D</span></BilingualHoverCard></th>
                <th className="py-2.5 px-3 font-mono"><BilingualHoverCard termKey="SMA50_Trend"><span>vs 100D</span></BilingualHoverCard></th>
                <th className="py-2.5 px-3 font-mono"><BilingualHoverCard termKey="SMA200"><span>vs 250D</span></BilingualHoverCard></th>
                <th className="py-2.5 px-3 font-mono"><BilingualHoverCard termKey="RVol_10D"><span>RVol(10)</span></BilingualHoverCard></th>
                <th className="py-2.5 px-3 font-mono">{isZh ? '趋势门控' : 'Regime'}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle bg-surface font-mono tabular-nums">
              {cross_asset_matrix.map((row) => (
                <tr key={row.symbol} className="hover:bg-surface-subtle/60 transition-colors">
                  <td className="py-2.5 px-3 font-sans">
                    <div className="font-semibold text-content-primary font-mono">{row.symbol}</div>
                    {(row.tickers_us || row.tickers_ca) && (
                      <div className="text-xs font-mono text-content-secondary mt-0.5">
                        {row.tickers_us ? `US: ${row.tickers_us}` : ''}
                        {row.tickers_us && row.tickers_ca ? ' · ' : ''}
                        {row.tickers_ca ? `CA: ${row.tickers_ca}` : ''}
                      </div>
                    )}
                    <div className="text-xs text-content-muted font-editorial mt-0.5">
                      {isZh ? row.role_zh : row.role_en}
                    </div>
                  </td>
                  <td className="py-2.5 px-3 font-semibold text-content-primary">{row.price}</td>
                  <td className={`py-2.5 px-3 ${row.change_pct >= 0 ? 'text-positive' : 'text-brand'}`}>
                    {row.change_pct >= 0 ? '+' : ''}{row.change_pct}%
                  </td>
                  <td className={`py-2.5 px-3 ${row.vs_50d_pct >= 0 ? 'text-positive' : 'text-brand'}`}>
                    {row.vs_50d_pct >= 0 ? '+' : ''}{row.vs_50d_pct}%
                  </td>
                  <td className={`py-2.5 px-3 ${row.vs_100d_pct >= 0 ? 'text-positive' : 'text-brand'}`}>
                    {row.vs_100d_pct >= 0 ? '+' : ''}{row.vs_100d_pct}%
                  </td>
                  <td className={`py-2.5 px-3 ${row.vs_250d_pct >= 0 ? 'text-positive' : 'text-brand'}`}>
                    {row.vs_250d_pct >= 0 ? '+' : ''}{row.vs_250d_pct}%
                  </td>
                  <td className="py-2.5 px-3 text-content-secondary">{row.rvol_10_pct}%</td>
                  <td className="py-2.5 px-3">
                    <span className={SIGNAL_BADGE[row.regime_signal] || 'prism-badge-neutral'}>
                      {row.regime_signal}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Panel 3: Bottom Strip — Volatility Term Structure & Credit Stress */}
      <section className="prism-card p-5 space-y-3">
        <div className="prism-section-head flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-content-primary font-editorial">
            {isZh ? '3. 波动率期限结构与信用利差压力监测' : '3. Volatility Term Structure & Credit Stress Monitor'}
          </h3>
          <span
            className={
              vol_credit_stress.stress_level === 'HIGH_STRESS'
                ? 'prism-badge-brand font-mono'
                : vol_credit_stress.stress_level === 'ELEVATED'
                  ? 'prism-badge-warning font-mono'
                  : 'prism-badge-positive font-mono'
            }
          >
            {vol_credit_stress.stress_level} · {vol_credit_stress.term_state}
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs font-mono tabular-nums">
          <div className="p-3 rounded-[4px] bg-surface-subtle border border-border-subtle">
            <div className="text-content-muted font-sans"><BilingualHoverCard termKey="VXN_IV"><span>^VXN (Nasdaq IV)</span></BilingualHoverCard></div>
            <div className={`text-base font-semibold ${vol_credit_stress.vxn >= 28 ? 'text-brand' : 'text-content-primary'}`}>
              {vol_credit_stress.vxn}
            </div>
          </div>
          <div className="p-3 rounded-[4px] bg-surface-subtle border border-border-subtle">
            <div className="text-content-muted font-sans"><BilingualHoverCard termKey="VIX_Spot"><span>^VIX (30D Spot)</span></BilingualHoverCard></div>
            <div className="text-base font-semibold text-content-primary">{vol_credit_stress.vix}</div>
          </div>
          <div className="p-3 rounded-[4px] bg-surface-subtle border border-border-subtle">
            <div className="text-content-muted font-sans"><BilingualHoverCard termKey="VIX3M_Term"><span>^VIX3M (3M Vol)</span></BilingualHoverCard></div>
            <div className="text-base font-semibold text-content-primary">{vol_credit_stress.vix3m}</div>
          </div>
          <div className="p-3 rounded-[4px] bg-surface-subtle border border-border-subtle">
            <div className="text-content-muted font-sans"><BilingualHoverCard termKey="VIX_Contango"><span>VIX / VIX3M</span></BilingualHoverCard></div>
            <div className={`text-base font-semibold ${vol_credit_stress.term_state === 'BACKWARDATION' ? 'text-brand' : 'text-positive'}`}>
              {vol_credit_stress.vix_term_ratio} ({vol_credit_stress.term_state})
            </div>
          </div>
          <div className="p-3 rounded-[4px] bg-surface-subtle border border-border-subtle">
            <div className="text-content-muted font-sans"><BilingualHoverCard termKey="HYG_Credit"><span>HYG Credit (1D)</span></BilingualHoverCard></div>
            <div className={`text-base font-semibold ${vol_credit_stress.hyg_change_pct <= -0.5 ? 'text-brand' : 'text-positive'}`}>
              {vol_credit_stress.hyg_change_pct >= 0 ? '+' : ''}{vol_credit_stress.hyg_change_pct}%
            </div>
          </div>
        </div>
      </section>

      <GlossaryModal
        isOpen={showGlossary}
        onClose={() => setShowGlossary(false)}
        titleEn="Macro Regime & Volatility Terms Glossary"
        titleZh="宏观水温、融资衰减与波动率期限指标词典"
        subtitleEn="Click any underlined metric inline for quick tooltips, or browse full formulas and thresholds below."
        subtitleZh="悬停或点击页面中的任意指标可查看释义，下方汇总利率、杠杆磨损与信用/波动术语。"
        termKeys={['FedFunds', 'BoCRate', 'TNX_10Y', 'Spread_10Y_2Y', 'DXY_Index', 'USD_CAD_FX', 'Vol_Drag', 'Swap_Drag', 'ER_Ratio', 'RVol_10D', 'VXN_IV', 'VIX_Spot', 'VIX3M_Term', 'VIX_Contango', 'HYG_Credit']}
        isZh={isZh}
      />
    </div>
  );
};
