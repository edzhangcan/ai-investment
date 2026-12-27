import React, { useState } from 'react';
import { BookOpen, ChevronDown, ChevronUp } from 'lucide-react';
import { BilingualHoverCard } from '../BilingualHoverCard';
import { TooBusyRegimeResponse } from '../../types';

interface TooBusyMetricsGlossaryProps {
  features: TooBusyRegimeResponse['features'];
  isZh: boolean;
}

interface MetricGuideItem {
  id: string;
  termKey: string;
  label: string;
  liveValue: string;
  roleEn: string;
  roleZh: string;
  thresholdEn: string;
  thresholdZh: string;
}

/**
 * Structured explainer strip defining every quantitative metric, threshold, and rule keyword
 * (RVol_10, ROC_5, dROC_5, RSI, Z_BB20, Bridge, Flush, SMAs, Golden Cross) beside live index values.
 */
export const TooBusyMetricsGlossary: React.FC<TooBusyMetricsGlossaryProps> = ({ features, isZh }) => {
  const [expanded, setExpanded] = useState<boolean>(false);
  const c = features.current_close;
  const isGolden = features.sma_50 > features.sma_250;
  const sma20 = features.sma_20 ?? c;
  const ema10 = features.ema_10 ?? c;
  const rvol10 = features.rvol_10_pct ?? 0;
  const roc5 = features.roc_5_pct ?? 0;
  const crossState =
    features.trend_cross_state ||
    (isGolden
      ? c > features.sma_250
        ? 'GOLDEN_INTACT'
        : sma20 <= features.sma_250
        ? 'LATE_BULL_BREAKDOWN'
        : 'GOLDEN_SHAKEOUT'
      : c > features.sma_50
      ? 'EARLY_RECOVERY'
      : 'DEATH_CROSS');
  const crossLiveValue = isZh
    ? features.trend_cross_label_zh ||
      (crossState === 'LATE_BULL_BREAKDOWN'
        ? '牛末破位警戒 (50日滞后金叉 · 20日<250日)'
        : crossState === 'GOLDEN_CONVERGING'
        ? '金叉收口警戒 (50日逼近250日 · 警惕死叉)'
        : isGolden
        ? '宏观金叉 (50日 > 250日)'
        : '宏观死叉 (50日 <= 250日)')
    : features.trend_cross_label_en ||
      (crossState === 'LATE_BULL_BREAKDOWN'
        ? 'Late-Bull Breakdown (50D>250D Lagging · 20D<250D)'
        : crossState === 'GOLDEN_CONVERGING'
        ? 'Golden Cross Converging (50D Falling Toward 250D)'
        : isGolden
        ? 'Golden Cross (50D > 250D)'
        : 'Death Cross (50D <= 250D)');
  const dd250 = features.drawdown_250d_pct;
  const slope50 = features.sma_50_slope_5d_pct;

  const items: MetricGuideItem[] = [
    {
      id: 'sma_cross',
      termKey: 'Golden_Death_Cross',
      label: isZh ? '趋势均线结构 (20/50/250D)' : 'Trend Structure (20/50/250D)',
      liveValue: `${crossLiveValue}${slope50 !== undefined ? ` · 50D 5d ${slope50 >= 0 ? '+' : ''}${slope50.toFixed(2)}%` : ''}`,
      roleEn: 'Distinguishes intact Golden Cross from lagging Late-Bull Breakdown (Price & 20D < 250D) while gating S6/S7 shorts to 50D <= 250D.',
      roleZh: '区分完好金叉与“牛末破位”（现价及20日线已跌破250日但50日线滞后），同时将 S6/S7 做空严控于确认死叉。',
      thresholdEn: 'Intact: >250D · Converging: spread <1.5% & 50D falling · Breakdown: 20D<250D · Death: 50D<=250D',
      thresholdZh: '完好：站稳年线 · 收口：差值<1.5%且50日下行 · 破位：20日下穿 · 死叉：50日<=250日',
    },
    {
      id: 'smas_ext',
      termKey: 'MA_Extension',
      label: isZh ? '20/50/250D · 偏离与年内回撤' : 'SMAs, Ext_50 & 52W Drawdown',
      liveValue: `20D $${sma20.toLocaleString()} · Ext_50 ${features.ext_50_pct >= 0 ? '+' : ''}${features.ext_50_pct}%${dd250 !== undefined ? ` · 52W DD ${dd250.toFixed(1)}%` : ''}`,
      roleEn: 'Measures distance vs. moving averages to scale S1 (+70%), S2 (+30%), or trigger S5 overheat trims.',
      roleZh: '衡量价格相对均线位置与偏离度，驱动 S1/S2 加仓或 S5 超涨减仓。',
      thresholdEn: '>250D & >50D = Bull Core · Ext_50 > +10% & dROC_5 < 0 = S5 Trim',
      thresholdZh: '双线上方 = 主升浪 · Ext_50 > +10% 且减速 = S5 自动锁利',
    },
    {
      id: 'ema10',
      termKey: 'EMA10_Trend',
      label: isZh ? '10日均线 (10D EMA)' : '10D EMA (Fast Rail)',
      liveValue: `$${ema10.toLocaleString()} (${c > ema10 ? 'Above' : 'Below'})`,
      roleEn: 'Fast 10-day recovery trendline used by the S4 Bridge to re-enter earlier than slow 50D/250D SMAs.',
      roleZh: '快速响应的 10日修复轨道，助 S4 在站稳短线时提前接回仓位。',
      thresholdEn: 'Close > 10D EMA + calm vol -> unlocks S4 +30% continuation bridge',
      thresholdZh: '站上 10D EMA + 波动达标 -> 触发 S4 +30% 右侧过渡仓位',
    },
    {
      id: 'roc5_droc5',
      termKey: 'Velocity_ROC',
      label: isZh ? 'ROC_5 / ROC_10 与 dROC_5' : 'ROC_5, ROC_10 & dROC_5',
      liveValue: `ROC_5 ${roc5 >= 0 ? '+' : ''}${roc5.toFixed(2)}% · dROC_5 ${features.d_roc_5_pct >= 0 ? '+' : ''}${features.d_roc_5_pct}%`,
      roleEn: 'ROC measures 5D/10D speed; dROC_5 = ROC_5(now) − ROC_5(5d ago) detects acceleration vs. braking.',
      roleZh: 'ROC 为 5/10日涨跌速率；dROC_5 为速度差值（加速度），识别加速还是刹车。',
      thresholdEn: 'dROC_5 > 0 = accelerating up · ROC_10 >= +1.5% unlocks S2 turbo',
      thresholdZh: 'dROC_5 > 0 = 加速转强 · ROC_10 >= +1.5% 激活 S2 涡轮',
    },
    {
      id: 'rvol10',
      termKey: 'RVol10_Gate',
      label: isZh ? 'RVol_10 与 ^VXN / ^VIX 波动门禁' : 'RVol_10 & Implied Vol (^VXN / ^VIX)',
      liveValue: `RVol ${rvol10.toFixed(1)}% (${rvol10 <= 52 ? 'PASS' : '>52% BLOCK'})${features.vxn_level != null ? ` · ^VXN ${features.vxn_level.toFixed(1)}` : ''}${features.vix_level != null ? ` · ^VIX ${features.vix_level.toFixed(1)}` : ''}`,
      roleEn: 'Annualized 10-day volatility filter blocking the S4 Rebound Bridge during chaotic crash whipsaws.',
      roleZh: '10日年化波动率门禁，在暴跌剧震期强行拦截 S4 过渡桥防止洗盘磨损。',
      thresholdEn: 'Gate <= 52.0% unlocks S4 Bridge · > 52.0% holds 100% T-Bill Shield',
      thresholdZh: '<= 52.0% 放行 S4 过渡桥 · > 52.0% 强制空仓躲进国债',
    },
    {
      id: 'rsi_levels',
      termKey: 'Wilder_RSI',
      label: isZh ? 'Wilder RSI(5) & RSI(10)' : 'Wilder RSI(5) & RSI(10)',
      liveValue: `RSI(5) ${features.rsi_5.toFixed(1)} · RSI(10) ${features.rsi_10.toFixed(1)}`,
      roleEn: '0–100 stretch gauge driving S3 dip buys, profit-taking ceilings, S4 panic Flush, and Dual short floors.',
      roleZh: '0–100 超买超卖温度计：同时掌管 S3 回调止盈线、S4 极值抄底与双工防轧空。',
      thresholdEn: 'RSI_10 < 45 (S3) · RSI_10 >= 35 & RSI_5 >= 28 (S6/S7 short floor)',
      thresholdZh: 'RSI_10 < 45 S3回调阈值 · RSI_10 >= 35 且 RSI_5 >= 28 双工防轧空底线',
    },
    {
      id: 'z_bb20',
      termKey: 'Bollinger_Z',
      label: isZh ? 'Z_BB20 (布林标准差)' : 'Z_BB20 (Bollinger Z)',
      liveValue: `${features.z_bb_20 >= 0 ? '+' : ''}${features.z_bb_20.toFixed(2)}σ`,
      roleEn: 'Standard deviations from 20D SMA spotting rare >2.2σ statistical crash extremes or overbought spikes.',
      roleZh: '价格偏离 20日均线的标准差倍数，精准捕捉 -2.2σ 级罕见恐慌极端区。',
      thresholdEn: 'Z_BB20 <= -2.2σ (with RSI_10 < 24.5 & ROC_5 <= -7%) -> S4 Flush',
      thresholdZh: 'Z_BB20 <= -2.2σ（配合超跌极值）触发 S4 左侧恐慌反抽',
    },
    {
      id: 'bridge_flush',
      termKey: 'Bridge_Signal',
      label: isZh ? 'Bridge (过渡桥) vs Flush (清洗)' : 'Bridge vs. Flush (S4 Rules)',
      liveValue: `Flush: RSI_5 ${features.rsi_5.toFixed(1)} (<18) · Bridge: RVol ${rvol10.toFixed(1)}%`,
      roleEn: 'Bridge = calm-vol (+30%/+40%) Golden-Cross reclaim above 10D EMA/20D SMA; Flush = +50% panic V-bounce.',
      roleZh: 'Bridge 为金叉低波右侧接回桥；Flush 为恐慌践踏日（RSI_5 < 18）+50% 极值抄底。',
      thresholdEn: 'Priority: S3 active blocks S4 Bridge · Flush overrides Bear Shorts (0% Short)',
      thresholdZh: '优先级：S3 激活时 S4 过渡桥让位 · Flush 触发日强制锁死做空',
    },
  ];

  return (
    <div className="prism-card p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <BookOpen className="w-4 h-4 text-brand shrink-0" />
          <div>
            <h3 className="text-base font-semibold text-content-primary">
              {isZh ? '决策指标与核心引擎术语速查表' : 'Decision Metrics & Engine Signal Glossary'}
            </h3>
            <p className="text-xs text-content-muted">
              {isZh
                ? '展示 ^NDX 引擎做仓位决策用到的全部核心量化指标、实时数值与触发红线（悬停标题看大白话解释）'
                : 'Every quantitative input powering today’s 15:50 EST allocation, live values, and exact trigger thresholds (hover terms for analogies).'}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setExpanded((prev) => !prev)}
          className="px-3 py-1.5 rounded bg-surface-subtle hover:bg-surface-hover border border-border-subtle text-xs font-medium text-content-primary flex items-center gap-1.5 cursor-pointer transition-colors"
        >
          <span>{expanded ? (isZh ? '收起指标说明' : 'Collapse Glossary') : (isZh ? '展开全部指标' : 'Expand All Metrics')}</span>
          {expanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </button>
      </div>

      {expanded && (
        <div className="mt-4 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
          {items.map((item) => (
            <div
              key={item.id}
              className="p-3.5 rounded bg-surface-subtle border border-border-subtle flex flex-col justify-between gap-2"
            >
              <div>
                <div className="text-xs font-semibold text-content-primary">
                  <BilingualHoverCard termKey={item.termKey}>
                    <span>{item.label}</span>
                  </BilingualHoverCard>
                </div>
                <div className="mt-1 text-xs font-mono font-semibold text-brand-text break-words">
                  {item.liveValue}
                </div>
                <p className="mt-1.5 text-xs text-content-secondary leading-relaxed">
                  {isZh ? item.roleZh : item.roleEn}
                </p>
              </div>
              <div className="pt-2 border-t border-border-subtle text-xs font-mono text-content-muted">
                {isZh ? item.thresholdZh : item.thresholdEn}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
