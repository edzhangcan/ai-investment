import React from 'react';
import { BookOpen, Clock, RefreshCw } from 'lucide-react';
import { BilingualHoverCard } from '../BilingualHoverCard';
import { QuantStrategySwitcher, getQuantProfileTickers } from '../QuantStrategySwitcher';
import {
  QuantStrategyProfile,
  TooBusyProfitLockMode,
  TooBusyRegimeResponse,
  TooBusyStrategyMode,
  TooBusyVolThrottleMode,
} from '../../types';

export interface TooBusyHeaderAndControlsProps {
  regimeData: TooBusyRegimeResponse;
  activeStrategy: QuantStrategyProfile;
  onSelectStrategy: (s: QuantStrategyProfile) => void;
  strategyMode: TooBusyStrategyMode;
  onSelectMode: (m: TooBusyStrategyMode) => void;
  volThrottleMode: TooBusyVolThrottleMode;
  setVolThrottleMode: (v: TooBusyVolThrottleMode) => void;
  profitLockMode: TooBusyProfitLockMode;
  setProfitLockMode: (v: TooBusyProfitLockMode) => void;
  eventGuardrailEnabled: boolean;
  setEventGuardrailEnabled: React.Dispatch<React.SetStateAction<boolean>>;
  market: 'US' | 'CA';
  setMarket: (m: 'US' | 'CA') => void;
  plainTalkOn: boolean;
  setPlainTalkOn: React.Dispatch<React.SetStateAction<boolean>>;
  refreshingLive: boolean;
  onRefreshLive: () => void;
  flickerSuppressedNotice?: { pendingTargetPct: number; pendingRegime: string } | null;
  isZh: boolean;
}

export const TooBusyHeaderAndControls: React.FC<TooBusyHeaderAndControlsProps> = ({
  regimeData,
  activeStrategy,
  onSelectStrategy: handleSelectQuantStrategy,
  strategyMode,
  onSelectMode: setStrategyMode,
  volThrottleMode,
  setVolThrottleMode,
  profitLockMode,
  setProfitLockMode,
  eventGuardrailEnabled,
  setEventGuardrailEnabled,
  market,
  setMarket,
  plainTalkOn,
  setPlainTalkOn,
  refreshingLive,
  onRefreshLive,
  flickerSuppressedNotice,
  isZh,
}) => {
  const { vehicles, data_freshness } = regimeData;
  const loadAll = (_force?: boolean) => onRefreshLive();
  return (
      <div className="prism-card p-6">
        <div className="prism-section-head space-y-4">
          {/* Top Masthead Strip: Row 1 (Identity, Live Sync & Market Switch) + Row 2 (Quant Risk Guardrails) */}
          <div className="flex flex-wrap items-center justify-between gap-2.5">
            <div className="flex flex-wrap items-center gap-2 min-w-0">
              <span className="prism-badge-brand text-xs flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5" />
                <span>{isZh ? '尾盘看板 · 每日10分钟助手' : 'EOD Kanban · 10-Min EOD Assistant'}</span>
              </span>

              {data_freshness && (
                <span
                  className={`text-xs flex items-center gap-1.5 ${
                    data_freshness.is_live_intraday ? 'prism-badge-positive' : 'prism-badge-warning'
                  }`}
                >
                  <span aria-hidden="true">●</span>
                  <span>
                    {data_freshness.is_live_intraday ? (isZh ? '实时行情已同步' : 'LIVE YAHOO ^NDX') : (isZh ? '离线模拟基准' : 'OFFLINE FALLBACK')} · {data_freshness.last_updated_est}
                  </span>
                </span>
              )}

              <button
                type="button"
                onClick={() => loadAll(true)}
                disabled={refreshingLive}
                className="px-2.5 py-1 rounded bg-surface-subtle hover:bg-surface-hover border border-border-subtle text-xs font-medium text-content-primary flex items-center gap-1.5 cursor-pointer transition-colors"
              >
                <RefreshCw className={`w-3 h-3 text-brand ${refreshingLive ? 'animate-spin' : ''}`} />
                <span>{refreshingLive ? (isZh ? '刷新中...' : 'Refreshing...') : (isZh ? '立即刷新实时行情' : 'Refresh Live Prices')}</span>
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-2 min-w-0 max-w-full">
              <button
                type="button"
                onClick={() => setPlainTalkOn((prev) => !prev)}
                className={`px-3 py-1.5 rounded-[4px] text-xs font-medium border flex items-center gap-1.5 cursor-pointer transition-colors ${
                  plainTalkOn
                    ? 'bg-positive text-white border-positive'
                    : 'bg-surface-subtle text-content-secondary border-border-subtle hover:text-content-primary'
                }`}
              >
                <BookOpen className="w-3.5 h-3.5" />
                <span>
                  {isZh
                    ? `新手大白话+生活比喻: ${plainTalkOn ? '已开启' : '已关闭'}`
                    : `Beginner Plain-Talk Guide: ${plainTalkOn ? 'ON' : 'OFF'}`}
                </span>
              </button>

              <div className="flex flex-wrap items-center bg-surface-subtle p-1 rounded-[4px] border border-border-subtle text-xs font-mono max-w-full">
                {(['US', 'CA'] as const).map((mkt) => (
                  <button
                    key={mkt}
                    type="button"
                    onClick={() => setMarket(mkt)}
                    className={`px-2.5 py-1 rounded-[4px] font-medium cursor-pointer transition-colors ${
                      market === mkt ? 'bg-brand text-white' : 'text-content-secondary hover:text-content-primary'
                    }`}
                  >
                    {(() => { const tk = getQuantProfileTickers(activeStrategy, mkt); return `${mkt} (${tk.longEtf} / ${tk.goldEtf} / ${tk.cashEtf})`; })()}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <QuantStrategySwitcher
            activeStrategy={activeStrategy}
            onChangeStrategy={handleSelectQuantStrategy}
            market={market}
            isZh={isZh}
          />

          {/* Row 2: Dedicated Quant Risk & Execution Guardrails Control Bar (1px hairline subdivided) */}
          <div className="pt-3 border-t border-border-subtle flex flex-wrap items-center gap-2.5 min-w-0 max-w-full">
            <button
              type="button"
              onClick={() => setEventGuardrailEnabled((prev) => !prev)}
              className={`px-2.5 py-1.5 rounded-[4px] text-xs font-medium border flex items-center gap-1.5 cursor-pointer transition-colors ${
                eventGuardrailEnabled
                  ? 'bg-brand-bg/50 text-brand-text border-brand-border'
                  : 'bg-surface-subtle text-content-secondary border-border-subtle hover:text-content-primary'
              }`}
            >
              <BilingualHoverCard termKey="Macro_Binary_Event_Guard">
                <span className="cursor-help">
                  {isZh
                    ? `宏观事件护盾: ${eventGuardrailEnabled ? '开' : '关'}`
                    : `Event Guard: ${eventGuardrailEnabled ? 'ON' : 'OFF'}`}
                </span>
              </BilingualHoverCard>
            </button>

            <div className="flex flex-wrap items-center gap-1.5 bg-surface-subtle p-1 rounded-[4px] border border-border-subtle text-xs font-mono max-w-full">
              <BilingualHoverCard termKey="Vol_Regime_Throttle">
                <span className="px-1.5 text-content-muted font-sans cursor-help">
                  {isZh ? '高波限仓:' : 'Vol Throttle:'}
                </span>
              </BilingualHoverCard>
              {([
                { id: 'OFF' as const, label: 'OFF' },
                { id: 'CAP_60' as const, label: '≤60%' },
                { id: 'CAP_50' as const, label: '≤50%' },
              ]).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setVolThrottleMode(opt.id)}
                  className={`px-2.5 py-1 rounded-[4px] font-medium cursor-pointer transition-colors ${
                    volThrottleMode === opt.id
                      ? 'bg-brand text-white'
                      : 'text-content-secondary hover:text-content-primary'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-1.5 bg-surface-subtle p-1 rounded-[4px] border border-border-subtle text-xs font-mono max-w-full">
              <BilingualHoverCard termKey="Profit_Lock_T1_T2">
                <span className="px-1.5 text-content-muted font-sans cursor-help">
                  {isZh ? '分段锁利:' : 'Profit Lock:'}
                </span>
              </BilingualHoverCard>
              {([
                { id: 'OFF' as const, label: 'OFF' },
                { id: 'BALANCED' as const, label: isZh ? '均衡' : 'Balanced' },
                { id: 'CONSERVATIVE' as const, label: isZh ? '稳健' : 'Conserv.' },
              ]).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setProfitLockMode(opt.id)}
                  className={`px-2.5 py-1 rounded-[4px] font-medium cursor-pointer transition-colors ${
                    profitLockMode === opt.id
                      ? 'bg-brand text-white'
                      : 'text-content-secondary hover:text-content-primary'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            {activeStrategy === 'TOO_BUSY_3X_GROWTH' && (
              <div className="flex flex-wrap items-center gap-1.5 bg-surface-subtle p-1 rounded-[4px] border border-border-subtle text-xs font-mono max-w-full">
                <BilingualHoverCard termKey="SQQQ_ETF">
                  <span className="px-1.5 text-content-muted font-sans cursor-help">
                    {isZh ? `熊市做空 (${vehicles.short_etf}):` : `Bear Shorts (${vehicles.short_etf}):`}
                  </span>
                </BilingualHoverCard>
                {([
                  { id: 'TOO_BUSY_LONG_ONLY' as const, label: 'OFF' },
                  { id: 'TOO_BUSY_DUAL' as const, label: 'ON' },
                ]).map((opt) => {
                  const active =
                    opt.id === 'TOO_BUSY_DUAL'
                      ? strategyMode === 'TOO_BUSY_DUAL'
                      : strategyMode !== 'TOO_BUSY_DUAL';
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => setStrategyMode(opt.id)}
                      className={`px-2.5 py-1 rounded-[4px] font-medium cursor-pointer transition-colors ${
                        active
                          ? 'bg-brand text-white'
                          : 'text-content-secondary hover:text-content-primary'
                      }`}
                    >
                      {opt.label}
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {/* Full-Width Daily 15:50 EST Index Navigator Headline, Signal Basis & Live NQ=F Strip */}
          <div className="w-full space-y-2.5">
            <h2 className="text-xl md:text-2xl font-semibold text-content-primary flex flex-wrap items-center gap-2">
              <BilingualHoverCard termKey="EOD_1550_Window">
                <span>
                  {isZh
                    ? '每日 15:50 尾盘指数导航系统 (今日现价 → 明天持仓)'
                    : 'Daily 15:50 EST Index Navigator (Today Live Check → Tomorrow Ride)'}
                </span>
              </BilingualHoverCard>
            </h2>
            <p className="text-xs md:text-sm text-content-secondary leading-relaxed">
              {isZh ? data_freshness?.signal_basis_zh : data_freshness?.signal_basis_en}
            </p>
            {regimeData.event_guardrail && (
              regimeData.event_guardrail.is_triggered
              || regimeData.event_guardrail.status === 'INTRADAY_EVENT_PENDING'
              || regimeData.event_guardrail.status === 'EVENT_WATCH_ADVISORY'
              || (regimeData.event_guardrail.intraday_pending_events?.length ?? 0) > 0
              || (regimeData.event_guardrail.advisory_events?.length ?? 0) > 0
            ) && (() => {
              const eg = regimeData.event_guardrail!;
              const cats = eg.catalyst_categories || [];
              const events = eg.events || [];
              const intradayEvents = eg.intraday_pending_events || [];
              const advisoryEvents = eg.advisory_events || [];
              const hasStruct = cats.includes('MARKET_STRUCTURE');
              const hasG7 = cats.includes('CENTRAL_BANK_G7');
              const isDeferred = eg.status === 'EVENT_BRIDGE_DEFERRED';
              const isIntradayPending = !eg.is_triggered && (eg.status === 'INTRADAY_EVENT_PENDING' || intradayEvents.length > 0);
              const displayEvents = events.length > 0 ? events : (intradayEvents.length > 0 ? intradayEvents : advisoryEvents);
              const badgeLabel = isDeferred
                ? (hasStruct
                    ? (isZh ? '指数调仓 / 四巫日 · 暂停弱势建仓 (0%)' : 'MARKET STRUCTURE / REBALANCE · BRIDGE DEFERRED (0%)')
                    : hasG7
                    ? (isZh ? 'G7央行决议 · 暂停弱势建仓 (0%)' : 'G7 CENTRAL BANK · BRIDGE DEFERRED (0%)')
                    : (isZh ? '高危事件 · 暂停弱势建仓 (0%)' : 'HIGH-RISK CATALYST · BRIDGE DEFERRED (0%)'))
                : eg.is_triggered
                ? (hasStruct
                    ? (isZh ? '指数调仓 / 四巫日 · 过夜限仓生效' : 'MARKET STRUCTURE / MOC REBALANCE · OVERNIGHT CAP')
                    : hasG7
                    ? (isZh ? 'G7央行决议 · 过夜限仓生效' : 'G7 CENTRAL BANK EVENT · OVERNIGHT CAP')
                    : (isZh ? '明日一级重磅数据 · 过夜限仓生效' : 'BINARY MACRO EVENT TOMORROW · OVERNIGHT CAP'))
                : isIntradayPending
                ? (isZh ? '今日盘中待落地事件 · 暂缓加仓' : 'SAME-DAY CATALYST PENDING · WAIT FOR RELEASE')
                : events.length > 0
                ? (isZh ? '高风险事件观察' : 'HIGH-RISK CATALYST WATCH')
                : (isZh ? '纳指权重财报观察' : 'NDX BELLWETHER EARNINGS WATCH');
              const windowHint = isDeferred
                ? (isZh
                    ? `仓位暂缓: ${eg.pre_event_long_pct}% → 0% (事件后再评估)`
                    : `Bridge Deferred: ${eg.pre_event_long_pct}% → 0% SGOV (Re-eval Post-Event)`)
                : eg.is_triggered
                ? (isZh ? '双窗口指令: 15:50 轻仓 → 09:45 ET 数据后重估' : 'Two-Window: 15:50 ET Cap → Re-eval 09:45 ET Post-Print')
                : isIntradayPending
                ? (isZh ? '等待盘中发布落地 · 15:50 ET 再确认' : 'Wait for Release · Confirm at 15:50 ET')
                : (isZh ? '提示观察 · 不强制降仓' : 'Advisory Only · No Automatic Cap');
              return (
                <div
                  className={`w-full px-3.5 py-2.5 rounded-[4px] border text-xs flex flex-col gap-1.5 ${
                    eg.is_triggered
                      ? 'border-brand-border bg-brand-bg/40 text-content-primary'
                      : 'border-warning-border bg-warning-bg/35 text-content-primary'
                  }`}
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <BilingualHoverCard termKey="Macro_Binary_Event_Guard">
                      <span className={`${eg.is_triggered ? 'prism-badge-brand' : 'prism-badge-warning'} font-mono cursor-help`}>
                        {badgeLabel}
                      </span>
                    </BilingualHoverCard>
                    <span className="font-mono font-semibold text-brand-text">
                      {displayEvents.map((ev) => `${ev.title} (${ev.time_et || '08:30'} ET${ev.forecast ? ` · Fcst ${ev.forecast}` : ''})`).join(' · ')}
                    </span>
                    <span className="prism-badge-neutral font-mono">
                      {windowHint}
                    </span>
                  </div>
                  <p className="leading-relaxed font-editorial">
                    {isZh ? eg.note_zh : eg.note_en}
                  </p>
                  {events.length > 0 && advisoryEvents.length > 0 && (
                    <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-border-subtle/60 text-xs text-content-secondary">
                      <span className="prism-badge-warning font-mono">
                        {isZh ? '权重财报提示' : 'BELLWETHER EARNINGS'}
                      </span>
                      <span className="font-mono">
                        {advisoryEvents.map((ev) => `${ev.title} (${ev.time_et || '16:30'} ET)`).join(' · ')}
                      </span>
                    </div>
                  )}
                </div>
              );
            })()}
            {regimeData.event_guardrail?.overnight_reversal_watch?.is_triggered && (
              <div className="w-full px-3.5 py-2.5 rounded-[4px] border border-warning-border bg-warning-bg/35 text-xs flex flex-wrap items-center gap-2 text-content-primary">
                <span className="prism-badge-warning font-mono">
                  {isZh ? '隔夜回撤预警' : 'OVERNIGHT REVERSAL WATCH'}
                </span>
                <span>
                  {isZh
                    ? regimeData.event_guardrail.overnight_reversal_watch.note_zh
                    : regimeData.event_guardrail.overnight_reversal_watch.note_en}
                </span>
              </div>
            )}
            {regimeData.risk_hardening?.is_triggered && (
              <div className="w-full px-3.5 py-2.5 rounded-[4px] border border-brand-border bg-surface-subtle text-xs flex flex-wrap items-center gap-2 text-content-primary">
                <BilingualHoverCard termKey="Inverse_Vol_Cap_50D">
                  <span className="prism-badge-warning font-mono cursor-help">
                    {regimeData.risk_hardening.vxn_stress_cap_triggered
                      ? (isZh ? '50日线下极端隐含波动率硬封顶' : 'EXTREME IV STRESS CAP (<=20%)')
                      : regimeData.risk_hardening.buffer_250d_triggered && regimeData.risk_hardening.rvol_cap_triggered
                      ? (isZh ? '250日确认缓冲 + 高波降仓' : '250D CONFIRM BUFFER + RVol_10 INVERSE-VOL CAP')
                      : regimeData.risk_hardening.buffer_250d_triggered
                      ? (isZh ? '250日突破两日确认缓冲' : '250D CONFIRM BUFFER')
                      : regimeData.risk_hardening.buffer_50d_triggered && regimeData.risk_hardening.high_vol_near_50d_triggered
                      ? (isZh ? '50日突破确认 + 高波过渡限仓' : '50D CONFIRM BUFFER + HIGH-VOL GUARD')
                      : regimeData.risk_hardening.buffer_50d_triggered
                      ? (isZh ? '50日线首日确认缓冲' : '50D RECLAIM CONFIRM BUFFER')
                      : regimeData.risk_hardening.high_vol_near_50d_triggered
                      ? (isZh ? '50日线附近高波限仓' : 'HIGH-VOL NEAR-50D CAP')
                      : regimeData.risk_hardening.declining_50d_slope_triggered
                      ? (isZh ? '50日线下行斜率限仓' : 'DECLINING 50D SLOPE CAP')
                      : (isZh ? '50日线下实际波动率限仓' : 'RVol_10 INVERSE-VOL CAP')}
                  </span>
                </BilingualHoverCard>
                <span className="font-mono font-semibold text-content-primary">
                  {regimeData.risk_hardening.pre_hardening_long_pct}% → {regimeData.risk_hardening.post_hardening_long_pct}%
                </span>
                <span>{isZh ? regimeData.risk_hardening.note_zh : regimeData.risk_hardening.note_en}</span>
              </div>
            )}
            {regimeData.knife_edge_zone?.is_active && (
              <div className="w-full px-3.5 py-2.5 rounded-[4px] border border-warning-border bg-warning-bg/35 text-xs flex flex-col gap-1.5 text-content-primary">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="prism-badge-warning font-mono">
                      {regimeData.knife_edge_zone.taper_triggered
                        ? (isZh
                            ? `50D 刀锋软着陆缓冲 (${regimeData.knife_edge_zone.pre_taper_long_pct}% → ${regimeData.knife_edge_zone.post_taper_long_pct}%)`
                            : `50D KNIFE-EDGE TAPER (${regimeData.knife_edge_zone.pre_taper_long_pct}% → ${regimeData.knife_edge_zone.post_taper_long_pct}%)`)
                        : (isZh ? '均线刀锋震荡预警 (±0.35%)' : 'KNIFE-EDGE RAIL PROXIMITY (±0.35%)')}
                    </span>
                    {regimeData.knife_edge_zone.hard_exit_line_50d != null && (
                      <span className="font-mono font-semibold text-content-primary">
                        {isZh
                          ? `有效清仓确认线: $${regimeData.knife_edge_zone.hard_exit_line_50d.toLocaleString()} (-0.35%)`
                          : `Confirmed 0% Exit Line: $${regimeData.knife_edge_zone.hard_exit_line_50d.toLocaleString()} (-0.35%)`}
                      </span>
                    )}
                  </div>
                  {flickerSuppressedNotice && (
                    <button
                      type="button"
                      onClick={() => loadAll(true)}
                      className="px-2.5 py-1 rounded-[4px] border border-brand bg-brand text-white font-mono text-xs cursor-pointer hover:opacity-90"
                    >
                      {isZh
                        ? `尾盘防抖拦截 (${flickerSuppressedNotice.pendingTargetPct}%) · 点击立即复核`
                        : `MOC Flicker Held (${flickerSuppressedNotice.pendingTargetPct}%) · Confirm Now`}
                    </button>
                  )}
                </div>
                <p className="leading-relaxed text-content-secondary font-editorial">
                  {isZh ? regimeData.knife_edge_zone.note_zh : regimeData.knife_edge_zone.note_en}
                </p>
              </div>
            )}
            {regimeData.regime_consensus && (() => {
              const rc = regimeData.regime_consensus!;
              const isSplit = rc.state === 'SPLIT_CAUTION';
              const isBull = rc.state === 'ALIGNED_BULL';
              const boxCls = isSplit
                ? 'border-brand-border bg-brand-bg/35 text-content-primary'
                : isBull
                ? 'border-positive-border bg-positive-bg/30 text-content-primary'
                : 'border-border-subtle bg-surface-subtle text-content-primary';
              const badgeCls = isSplit
                ? 'prism-badge-brand'
                : isBull
                ? 'prism-badge-positive'
                : 'prism-badge-neutral';
              return (
                <div className={`w-full px-3.5 py-2.5 rounded-[4px] border text-xs flex flex-col gap-1 ${boxCls}`}>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`${badgeCls} font-mono`}>
                      {isZh ? rc.label_zh : rc.label_en}
                    </span>
                    <span className="font-mono text-content-primary font-semibold">
                      {isZh
                        ? `战术目标 ${rc.active_equity_pct}% vs 多资产1x ${rc.multi_asset_equity_pct}% (现金 ${rc.multi_asset_cash_pct}%)`
                        : `Tactical ${rc.active_equity_pct}% vs Multi-Asset 1x ${rc.multi_asset_equity_pct}% (Cash ${rc.multi_asset_cash_pct}%)`}
                    </span>
                    <span className={`${rc.is_above_200d ? 'prism-badge-positive' : 'prism-badge-warning'} font-mono`}>
                      {rc.is_above_200d ? 'NDX > 200D' : 'NDX < 200D'}
                    </span>
                  </div>
                  <p className="leading-relaxed text-content-secondary font-editorial">
                    {isZh ? rc.note_zh : rc.note_en}
                  </p>
                </div>
              );
            })()}
            {regimeData.risk_hardening?.snapback_cap_triggered && (
              <div className="w-full px-3.5 py-2.5 rounded-[4px] border border-brand-border bg-brand-bg/40 text-xs flex flex-wrap items-center gap-2 text-content-primary">
                <span className="prism-badge-brand font-mono">
                  {isZh ? '5日急弹衰竭封顶 (<=30%)' : '5D SNAPBACK EXHAUSTION CAP (<=30%)'}
                </span>
                <span className="font-mono font-semibold text-brand-text">
                  {regimeData.risk_hardening.pre_snapback_long_pct}% → {regimeData.risk_hardening.post_snapback_long_pct}%
                </span>
                <span>
                  {isZh
                    ? '5日急涨 >= +6% 且 RSI_5 >= 75 处于统计负期望区，自动限制杠杆仓位 <= 30% 防止高位追涨。'
                    : '5D surge >= +6% & RSI_5 >= 75 sits in negative 1D expectancy zone — capped leveraged exposure <= 30% to prevent peak chasing.'}
                </span>
              </div>
            )}
            {(regimeData.macro_advisory?.has_warnings || regimeData.features.trend_cross_state === 'GOLDEN_CONVERGING') && (
              <div className="w-full px-3.5 py-2.5 rounded-[4px] border border-warning-border bg-warning-bg/35 text-xs flex flex-col gap-1.5 text-content-primary">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="prism-badge-warning font-mono">
                    {isZh ? '宏观与急弹提示 (仅警示 · 不自动改仓)' : 'MACRO & EXHAUSTION WATCH (Display Only)'}
                  </span>
                  {regimeData.features.trend_cross_state === 'GOLDEN_CONVERGING' && (
                    <span className="prism-badge-warning font-mono">
                      {isZh ? '金叉收口警戒 (50日逼近250日)' : 'GOLDEN CROSS CONVERGING'}
                    </span>
                  )}
                  {(regimeData.macro_advisory?.warnings || []).map((w) => (
                    <span
                      key={w.code}
                      className={`${w.severity === 'HIGH' ? 'prism-badge-brand' : 'prism-badge-neutral'} font-mono`}
                    >
                      {isZh ? w.badge_zh : w.badge_en}
                    </span>
                  ))}
                </div>
                <p className="leading-relaxed text-content-secondary">
                  {regimeData.macro_advisory?.has_warnings
                    ? (isZh ? regimeData.macro_advisory.summary_zh : regimeData.macro_advisory.summary_en)
                    : (isZh
                        ? '金叉收口提示：50日均线距250日年线不足 1.5% 且仍在下行，警惕死叉确认（仅警示，已由50日斜率风控配合）。'
                        : 'Golden Cross Converging: 50D SMA is within 1.5% of 250D SMA and declining — monitor for potential Death Cross confirmation.')}
                </p>
              </div>
            )}
            {regimeData.event_guardrail && (regimeData.event_guardrail.calendar_verified === false || regimeData.event_guardrail.status === 'UNVERIFIED_CALENDAR') && !regimeData.event_guardrail.is_triggered && (
              <div className="w-full px-3.5 py-2.5 rounded-[4px] border border-warning-border bg-warning-bg/35 text-xs flex flex-wrap items-center gap-2 text-content-primary">
                <span className="prism-badge-warning font-mono">
                  {isZh ? '日历源未校验 · 静态兜底开启' : 'UNVERIFIED CALENDAR · STATIC FALLBACK'}
                </span>
                <span>{isZh ? regimeData.event_guardrail.note_zh : regimeData.event_guardrail.note_en}</span>
              </div>
            )}
            {regimeData.vol_throttle?.is_triggered && (
              <div className="w-full px-3.5 py-2.5 rounded-[4px] border border-brand-border bg-brand-bg/40 text-xs flex flex-wrap items-center gap-2 text-content-primary">
                <span className="prism-badge-brand font-mono">
                  {isZh ? '高波限仓已触发' : 'VOL THROTTLE ACTIVE'}
                </span>
                <span className="font-mono font-semibold text-brand-text">
                  ^VXN {regimeData.vol_throttle.vxn_level?.toFixed(1) ?? '—'} · ^VIX {regimeData.vol_throttle.vix_level?.toFixed(1) ?? '—'} ·{' '}
                  {regimeData.vol_throttle.pre_throttle_long_pct}% → {regimeData.vol_throttle.post_throttle_long_pct}%
                </span>
                <span>{isZh ? regimeData.vol_throttle.note_zh : regimeData.vol_throttle.note_en}</span>
              </div>
            )}
            {regimeData.vol_throttle?.mode === 'OFF' &&
              ((regimeData.features.vxn_level ?? 0) >= 28 || (regimeData.features.vix_level ?? 0) >= 23) && (
                <div className="w-full px-3.5 py-2.5 rounded-[4px] border border-warning-border bg-warning-bg text-xs flex flex-wrap items-center justify-between gap-2 text-content-primary">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="prism-badge-warning font-mono">
                      {isZh ? '高波动预警 · 限仓未开启' : 'HIGH VOL STRESS · THROTTLE OFF'}
                    </span>
                    <span className="font-mono font-semibold text-brand-text">
                      ^VXN {regimeData.features.vxn_level?.toFixed(1) ?? '—'} · ^VIX {regimeData.features.vix_level?.toFixed(1) ?? '—'}
                    </span>
                    <span>
                      {isZh
                        ? `当前隐含波动率处于高压区 (^VXN≥28 或 ^VIX≥23)，开启高波限仓后腾出资金将先配 ${vehicles.gold_etf || 'GLD'} 黄金趋势盾、余下泊入 ${vehicles.cash_etf}。`
                        : `Implied vol in stress zone (^VXN≥28 or ^VIX≥23) — Vol Throttle caps ${vehicles.leverage}x equity & rotates freed cash via ${vehicles.gold_etf || 'GLD'} Gold + ${vehicles.cash_etf}.`}
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5 font-mono shrink-0">
                    <button
                      type="button"
                      onClick={() => setVolThrottleMode('CAP_60')}
                      className="px-2.5 py-1 rounded-[4px] border border-border-ink bg-surface hover:bg-surface-hover text-content-primary font-medium cursor-pointer transition-colors"
                    >
                      {isZh ? '开启 ≤60%' : 'Enable ≤60%'}
                    </button>
                    <button
                      type="button"
                      onClick={() => setVolThrottleMode('CAP_50')}
                      className="px-2.5 py-1 rounded-[4px] bg-brand text-white font-medium cursor-pointer transition-opacity hover:opacity-90"
                    >
                      {isZh ? '开启 ≤50%' : 'Enable ≤50%'}
                    </button>
                  </div>
                </div>
              )}
            {regimeData.profit_lock && regimeData.profit_lock.mode !== 'OFF' && (
              <div className={`w-full px-3.5 py-2.5 rounded-[4px] border text-xs flex flex-wrap items-center gap-2 text-content-primary ${
                regimeData.profit_lock.is_triggered
                  ? 'border-positive-border bg-positive-bg/35'
                  : 'border-border-subtle bg-surface-subtle'
              }`}>
                <BilingualHoverCard termKey="Profit_Lock_T1_T2">
                  <span className={`${regimeData.profit_lock.is_triggered ? 'prism-badge-positive' : 'prism-badge-neutral'} font-mono cursor-help`}>
                    {regimeData.profit_lock.stage}
                  </span>
                </BilingualHoverCard>
                {regimeData.profit_lock.is_triggered && (
                  <span className="font-mono font-semibold">
                    {regimeData.profit_lock.pre_lock_long_pct}% → {regimeData.profit_lock.post_lock_long_pct}%
                  </span>
                )}
                <span>{isZh ? regimeData.profit_lock.note_zh : regimeData.profit_lock.note_en}</span>
              </div>
            )}
            {regimeData.mental_reset?.is_triggered && (
              <div className="w-full px-3.5 py-2.5 rounded-[4px] border border-brand-border bg-brand-bg/40 text-xs flex flex-wrap items-center gap-2 text-content-primary">
                <span className="prism-badge-brand font-mono">
                  {isZh ? '大跌后情绪冷却提示' : 'POST-LOSS MENTAL RESET'}
                </span>
                <span>{isZh ? regimeData.mental_reset.note_zh : regimeData.mental_reset.note_en}</span>
              </div>
            )}
            {regimeData.after_hours_futures &&
              (regimeData.execution_clock?.window_state === 'MARKET_CLOSED' ||
                Math.abs(regimeData.after_hours_futures.futures_change_pct) >= 0.25) && (() => {
                const ah = regimeData.after_hours_futures;
                const pCode = ah.posture_code || 'NEUTRAL_NOISE';
                const boxCls =
                  pCode === 'RAIL_THREAT_DEFENSE_WATCH'
                    ? 'bg-brand-bg/40 border-brand-border text-content-primary'
                    : pCode === 'SOFT_PULLBACK_RAILS_INTACT'
                    ? 'bg-warning-bg/35 border-warning-border text-content-primary'
                    : pCode === 'BULLISH_BREAKOUT_WATCH' || pCode === 'BULLISH_DRIFT'
                    ? 'bg-positive-bg/40 border-positive-border text-content-primary'
                    : 'bg-surface-subtle border-border-subtle text-content-secondary';
                const badgeCls =
                  pCode === 'RAIL_THREAT_DEFENSE_WATCH'
                    ? 'prism-badge-negative'
                    : pCode === 'SOFT_PULLBACK_RAILS_INTACT'
                    ? 'prism-badge-warning'
                    : pCode === 'BULLISH_BREAKOUT_WATCH' || pCode === 'BULLISH_DRIFT'
                    ? 'prism-badge-positive'
                    : 'prism-badge-neutral';
                return (
                  <div className={`w-full px-3.5 py-2.5 rounded-[4px] border text-xs flex flex-wrap items-center gap-2 ${boxCls}`}>
                    <BilingualHoverCard termKey="NQ_Futures">
                      <span className="prism-badge-brand text-xs font-mono cursor-help">
                        {isZh ? '盘后/夜盘实时监控' : 'AFTER-HOURS LIVE'}
                      </span>
                    </BilingualHoverCard>
                    {(ah.posture_badge_zh || ah.posture_badge_en) && (
                      <span className={`${badgeCls} font-mono`}>
                        {isZh ? ah.posture_badge_zh : ah.posture_badge_en}
                      </span>
                    )}
                    {ah.nq_basis_unverified && (
                      <span className="prism-badge-neutral font-mono">
                        {isZh ? 'TQQQ 盘后直读' : 'TQQQ EXT ANCHORED'}
                      </span>
                    )}
                    <span className="leading-relaxed">
                      {isZh ? ah.warning_zh : ah.warning_en}
                    </span>
                  </div>
                );
              })()}
          </div>
        </div>
      </div>
  );
};
