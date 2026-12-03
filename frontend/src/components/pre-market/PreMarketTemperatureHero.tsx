import React, { useState, useEffect } from 'react';
import {
  Thermometer,
  AlertTriangle,
  ShieldCheck,
  CheckSquare,
  Square,
  Compass,
  Clock,
} from 'lucide-react';
import { PreMarketTemperature, PreMarketStandDown, PreMarketThesis } from '../../types';
import { BilingualHoverCard } from '../BilingualHoverCard';

interface PreMarketTemperatureHeroProps {
  temperature: PreMarketTemperature;
  standDown: PreMarketStandDown;
  thesis: PreMarketThesis;
  dateEt: string;
  isZh: boolean;
}

const RESET_STORAGE_PREFIX = 'premarket_mental_reset_v1_';

export const PreMarketTemperatureHero: React.FC<PreMarketTemperatureHeroProps> = ({
  temperature,
  standDown,
  thesis,
  dateEt,
  isZh,
}) => {
  const storageKey = `${RESET_STORAGE_PREFIX}${dateEt || 'today'}`;
  const [checks, setChecks] = useState<[boolean, boolean, boolean]>(() => {
    if (typeof window === 'undefined') return [false, false, false];
    try {
      const raw = window.sessionStorage.getItem(storageKey);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed) && parsed.length === 3) {
          return [Boolean(parsed[0]), Boolean(parsed[1]), Boolean(parsed[2])];
        }
      }
    } catch {
      // ignore storage errors
    }
    return [false, false, false];
  });

  useEffect(() => {
    try {
      window.sessionStorage.setItem(storageKey, JSON.stringify(checks));
    } catch {
      // ignore storage errors
    }
  }, [checks, storageKey]);

  const toggleCheck = (idx: 0 | 1 | 2) => {
    setChecks((prev) => {
      const next: [boolean, boolean, boolean] = [...prev] as [boolean, boolean, boolean];
      next[idx] = !next[idx];
      return next;
    });
  };

  const score = Math.max(0, Math.min(100, Number(temperature.score) || 50));
  const state = temperature.state;
  const tempBadgeClass =
    state === 'WARM'
      ? 'prism-badge-positive'
      : state === 'FREEZE' || state === 'HOT'
      ? 'prism-badge-brand'
      : state === 'COOL'
      ? 'prism-badge-warning'
      : 'prism-badge-neutral';

  const standDownBadgeClass =
    standDown.level === 'STAND_DOWN'
      ? 'prism-badge-negative'
      : standDown.level === 'ELEVATED_CAUTION'
      ? 'prism-badge-warning'
      : 'prism-badge-positive';

  const standDownCardBorder =
    standDown.level === 'STAND_DOWN'
      ? 'border-brand bg-brand-bg/40'
      : standDown.level === 'ELEVATED_CAUTION'
      ? 'border-warning-border bg-warning-bg/30'
      : 'border-border-subtle bg-surface-subtle';

  const checklistItems = isZh
    ? [
        '已清理昨日盈亏情绪（不因大赚骄傲加码，不因亏损急于回本）',
        '已核对今日高风险宏观日程、期权到期日与持仓财报窗口',
        '严格遵守 09:30–10:00 ET 清理区间纪律，不盲目追开盘第一根线',
      ]
    : [
        'Emotional carryover reset (no ego oversizing from wins or revenge trading after losses)',
        'Knowable calendar verified (high-impact macro releases, OPEX & holding earnings dates)',
        'Committed to waiting for the 09:30–10:00 ET Clearing Range before sizing new entries',
      ];

  const completedReset = checks.filter(Boolean).length;

  return (
    <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      {/* Left 5 Cols: 0-100 Pre-Market Temperature Gauge & 5-Factor Ledger */}
      <div className="lg:col-span-5 prism-card p-5 flex flex-col justify-between gap-4">
        <div className="space-y-4">
          <div className="flex items-start justify-between gap-3 pb-3 border-b-2 border-border-ink">
            <div>
              <div className="flex items-center gap-2 text-xs uppercase tracking-wider text-content-muted font-semibold">
                <Thermometer className="w-4 h-4 text-brand" />
                <span>{isZh ? '全球隔夜盘前温度计' : 'Pre-Market Temperature'}</span>
              </div>
              <div className="mt-2 flex items-baseline gap-2.5">
                <span className="text-4xl font-semibold font-mono tabular-nums text-content-primary">
                  {score.toFixed(1)}
                </span>
                <span className="text-sm font-mono text-content-muted">/ 100</span>
              </div>
            </div>
            <span className={`${tempBadgeClass} text-xs px-2.5 py-1`}>
              {isZh ? temperature.label_zh : temperature.label_en}
            </span>
          </div>

          {/* 5-Zone Temperature Bar */}
          <div className="space-y-1.5">
            <div className="relative h-3 rounded-[4px] border border-border-subtle bg-surface-subtle overflow-hidden grid grid-cols-5">
              <div className="bg-brand/25 border-r border-border-subtle" title="0-24 Freeze" />
              <div className="bg-warning/20 border-r border-border-subtle" title="25-44 Cool" />
              <div className="bg-surface border-r border-border-subtle" title="45-59 Neutral" />
              <div className="bg-positive/25 border-r border-border-subtle" title="60-79 Warm" />
              <div className="bg-brand/35" title="80-100 Overheated" />
              <div
                className="absolute top-0 bottom-0 w-1.5 bg-content-primary rounded-[1px]"
                style={{ left: `calc(${score}% - 3px)` }}
                aria-label={`Temperature marker at ${score}`}
              />
            </div>
            <div className="flex items-center justify-between text-xs font-mono text-content-muted">
              <span>0 {isZh ? '冰点' : 'Freeze'}</span>
              <span>50 {isZh ? '均衡' : 'Neutral'}</span>
              <span>80+ {isZh ? '防追' : 'Hot'}</span>
            </div>
          </div>

          {/* 5 Transparent Factor Sub-Scores */}
          <div className="divide-y divide-border-subtle border-t border-border-subtle">
            {temperature.factors.map((f) => {
              const barColor =
                f.score >= 60 ? 'bg-positive' : f.score < 40 ? 'bg-brand' : 'bg-content-muted';
              return (
                <div key={f.key} className="py-2.5 space-y-1">
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-medium text-content-primary">
                      {isZh ? f.label_zh : f.label_en}{' '}
                      <span className="font-mono text-content-muted">({f.weight_pct}%)</span>
                    </span>
                    <span className="font-mono font-semibold text-content-primary tabular-nums">
                      {f.score.toFixed(0)}
                    </span>
                  </div>
                  <div className="h-1.5 rounded-[2px] bg-surface-subtle overflow-hidden">
                    <div
                      className={`h-full ${barColor} transition-all duration-300`}
                      style={{ width: `${Math.max(4, Math.min(100, f.score))}%` }}
                    />
                  </div>
                  <p className="text-xs text-content-muted font-mono truncate">
                    {isZh ? f.summary_zh : f.summary_en}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Right 7 Cols: Stand-Down Banner + Written Daily Trading Thesis + Mental Reset */}
      <div className="lg:col-span-7 prism-card p-5 flex flex-col justify-between gap-4">
        <div className="space-y-4">
          {/* Masthead + Stand-Down Pill */}
          <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b-2 border-border-ink">
            <div className="flex items-center gap-2">
              <Compass className="w-4 h-4 text-brand" />
              <h2 className="text-base font-semibold text-content-primary font-editorial">
                {isZh ? '今日盘前定调剧本 (Daily Trading Thesis)' : 'Daily Trading Thesis & Invalidation'}
              </h2>
            </div>
            <div className="flex items-center gap-2">
              {standDown.is_opex && (
                <span className="prism-badge-warning font-mono">
                  {standDown.is_triple_witching ? (isZh ? '四巫日 OPEX' : 'TRIPLE WITCHING') : 'OPEX'}
                </span>
              )}
              <span className={standDownBadgeClass}>
                {standDown.level === 'STAND_DOWN'
                  ? isZh
                    ? '高危警戒 · 暂停盲目开仓'
                    : 'STAND-DOWN GUARD'
                  : standDown.level === 'ELEVATED_CAUTION'
                  ? isZh
                    ? '谨慎观察 · 控仓避险'
                    : 'ELEVATED CAUTION'
                  : isZh
                  ? '正常环境 · 按计划执行'
                  : 'NORMAL TERRAIN'}
              </span>
            </div>
          </div>

          {/* Stand-Down / Terrain Reason Callout */}
          <div className={`p-3 rounded-[4px] border ${standDownCardBorder} flex items-start gap-2.5`}>
            {standDown.level === 'NORMAL' ? (
              <ShieldCheck className="w-4 h-4 text-positive mt-0.5 shrink-0" />
            ) : (
              <AlertTriangle
                className={`w-4 h-4 mt-0.5 shrink-0 ${
                  standDown.level === 'STAND_DOWN' ? 'text-brand' : 'text-warning-text'
                }`}
              />
            )}
            <ul className="space-y-1 text-xs text-content-primary font-editorial">
              {(isZh ? standDown.reasons_zh : standDown.reasons_en).map((reason, idx) => (
                <li key={idx}>{reason}</li>
              ))}
            </ul>
          </div>

          {/* Written Thesis Structured Ledger */}
          <div className="space-y-3">
            <div className="prism-surface-subtle p-3.5 space-y-1">
              <span className="text-xs font-mono uppercase tracking-wider text-content-muted block">
                {isZh ? '机构方向定调 (Directional Bias)' : 'Institutional Directional Bias'}
              </span>
              <p className="text-sm font-semibold text-content-primary font-editorial">
                {isZh ? thesis.bias_zh : thesis.bias_en}
              </p>
            </div>

            <p className="text-xs md:text-sm text-content-secondary font-editorial leading-relaxed">
              {isZh ? thesis.overnight_narrative_zh : thesis.overnight_narrative_en}
            </p>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-[4px] border border-positive-border bg-positive-bg/30 space-y-1">
                <span className="font-mono font-semibold text-positive-text uppercase">
                  {isZh ? '确认条件 (Confirming Levels)' : 'Confirming Levels'}
                </span>
                <p className="text-content-primary font-editorial leading-relaxed">
                  {isZh ? thesis.confirming_levels_zh : thesis.confirming_levels_en}
                </p>
              </div>
              <div className="p-3 rounded-[4px] border border-brand-border bg-brand-bg/30 space-y-1">
                <span className="font-mono font-semibold text-brand uppercase">
                  {isZh ? '严格证伪点 (Invalidation)' : 'Strict Invalidation'}
                </span>
                <p className="text-content-primary font-editorial leading-relaxed">
                  {isZh ? thesis.invalidation_rule_zh : thesis.invalidation_rule_en}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 text-xs text-content-secondary bg-surface-subtle px-3 py-2 rounded-[4px] border border-border-subtle">
              <Clock className="w-3.5 h-3.5 text-brand shrink-0" />
              <span className="font-editorial">
                <BilingualHoverCard termKey="Clearing_Range">
                  <strong className="text-content-primary underline decoration-dotted cursor-help">
                    {isZh ? '09:30–10:00 ET 清理区间规则' : '09:30–10:00 ET Clearing Range'}
                  </strong>
                </BilingualHoverCard>
                {': '}
                {isZh ? thesis.clearing_range_note_zh : thesis.clearing_range_note_en}
              </span>
            </div>
          </div>
        </div>

        {/* Pre-Bell Mental Reset Check */}
        <div className="pt-3 border-t border-border-subtle space-y-2">
          <div className="flex items-center justify-between text-xs">
            <span className="font-semibold text-content-primary">
              {isZh ? '开盘前心态归零核对 (Mental Reset)' : 'Pre-Bell Mental Reset Check'}
            </span>
            <span className="font-mono text-content-muted">
              {completedReset}/3 {isZh ? '已就绪' : 'Ready'}
            </span>
          </div>
          <div className="grid grid-cols-1 gap-1.5">
            {checklistItems.map((label, idx) => {
              const checked = checks[idx];
              return (
                <button
                  key={idx}
                  type="button"
                  onClick={() => toggleCheck(idx as 0 | 1 | 2)}
                  className={`flex items-center gap-2 text-left px-2.5 py-1.5 rounded-[4px] border text-xs transition-colors cursor-pointer ${
                    checked
                      ? 'bg-positive-bg/40 border-positive-border text-content-primary'
                      : 'bg-surface border-border-subtle text-content-secondary hover:bg-surface-subtle'
                  }`}
                >
                  {checked ? (
                    <CheckSquare className="w-3.5 h-3.5 text-positive shrink-0" />
                  ) : (
                    <Square className="w-3.5 h-3.5 text-content-muted shrink-0" />
                  )}
                  <span className="font-editorial">{label}</span>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
};
