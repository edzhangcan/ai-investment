import React from 'react';
import { CheckCircle2, Layers, PauseCircle, ShieldCheck, XCircle } from 'lucide-react';
import { BilingualHoverCard } from '../BilingualHoverCard';
import { TooBusyRegimeResponse, TooBusyStrategyMode } from '../../types';

export interface TooBusySignalMatrixProps {
  regimeData: TooBusyRegimeResponse;
  market: 'US' | 'CA';
  strategyMode: TooBusyStrategyMode;
  setStrategyMode: (m: TooBusyStrategyMode) => void;
  selectedSubId: string | null;
  setSelectedSubId: React.Dispatch<React.SetStateAction<string | null>>;
  simulatedSubId: string | null;
  onSimulateSubStrategy: (subId: string, simLongPct: number, simShortPct: number) => void;
  onResetSimulation: () => void;
  plainTalkOn: boolean;
  isZh: boolean;
}

export const TooBusySignalMatrix: React.FC<TooBusySignalMatrixProps> = ({
  regimeData,
  market,
  strategyMode,
  setStrategyMode,
  selectedSubId,
  setSelectedSubId,
  simulatedSubId,
  onSimulateSubStrategy: handleSimulateSubStrategy,
  onResetSimulation: handleResetSimulation,
  plainTalkOn,
  isZh,
}) => {
  const { vehicles } = regimeData;
  return (
    <>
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
                {market} · {(regimeData.strategy_mode || strategyMode) === 'TOO_BUSY_DUAL'
                  ? (isZh ? `激进双向 (${vehicles.leverage}x ${vehicles.long_etf}/${vehicles.short_etf})` : `Dual Attack (${vehicles.leverage}x ${vehicles.long_etf}/${vehicles.short_etf})`)
                  : (regimeData.strategy_mode || strategyMode) === 'CORE_1X'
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
            {(regimeData.strategy_mode || strategyMode) === 'TOO_BUSY_DUAL' ? (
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
                {isShortRule && (regimeData.strategy_mode || strategyMode) !== 'TOO_BUSY_DUAL' && (!regimeData.strategy_profile || regimeData.strategy_profile === 'TOO_BUSY_3X_GROWTH') && (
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
    </>
  );
};
