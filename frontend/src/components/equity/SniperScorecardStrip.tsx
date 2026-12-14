import React from 'react';
import { RefreshCw, TrendingUp } from 'lucide-react';
import { StockPickScorecardResponse } from '../../types';
import { BilingualHoverCard } from '../BilingualHoverCard';
import { useLanguage } from '../../context/LanguageContext';

export interface SniperScorecardStripProps {
  scorecard: StockPickScorecardResponse | null;
  showScorecardPanel: boolean;
  setShowScorecardPanel: React.Dispatch<React.SetStateAction<boolean>>;
  busyScorecard: boolean;
  onCaptureAndScore: () => void;
}

export const SniperScorecardStrip: React.FC<SniperScorecardStripProps> = ({
  scorecard,
  showScorecardPanel,
  setShowScorecardPanel,
  busyScorecard,
  onCaptureAndScore: handleCaptureAndScorePicks,
}) => {
  const { language } = useLanguage();
  return (
    <>
      {/* Collapsible 30D / 90D / 180D Forward-Return Alpha Scorecard vs QQQ & SPY */}
      <div className="rounded border border-border-subtle bg-surface-subtle overflow-hidden">
        <div className="px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            onClick={() => setShowScorecardPanel((v) => !v)}
            className="flex items-center gap-2 text-xs font-semibold text-content-primary hover:text-brand cursor-pointer transition-colors"
          >
            <TrendingUp className="w-3.5 h-3.5 text-brand" />
            <BilingualHoverCard termKey="Sniper_Capture_Logic">
              <span>
                {language === 'zh'
                  ? '买点快照远期表现计分板 (30D / 90D / 180D 跑赢 QQQ & SPY)'
                  : 'Sniper Pick Forward-Return Alpha Scorecard (30D / 90D / 180D vs QQQ & SPY)'}
              </span>
            </BilingualHoverCard>
            <span className="prism-badge-neutral font-mono">
              {scorecard?.summary.total_picks ?? 0} {language === 'zh' ? '条快照' : 'Picks'}
            </span>
            <span className="font-mono text-content-muted">
              {showScorecardPanel ? '▲' : '▼'}
            </span>
          </button>

          <button
            type="button"
            onClick={handleCaptureAndScorePicks}
            disabled={busyScorecard}
            className="px-2.5 py-1 rounded bg-surface border border-border-subtle hover:border-brand text-xs font-medium text-content-primary flex items-center gap-1.5 cursor-pointer transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-3 h-3 text-brand ${busyScorecard ? 'animate-spin' : ''}`} />
            <span>{language === 'zh' ? '快照并打分当前买点' : 'Capture & Score Sniper Picks'}</span>
          </button>
        </div>

        {showScorecardPanel && (
          <div className="px-3.5 py-3 border-t border-border-subtle bg-surface space-y-3 text-xs">
            <div className="p-2.5 rounded bg-surface-subtle border border-border-subtle text-content-secondary font-editorial leading-relaxed">
              <strong className="text-content-primary font-semibold">
                {language === 'zh' ? '机制说明: ' : 'How It Works: '}
              </strong>
              {language === 'zh'
                ? '点击右上角「快照并打分当前买点」会锁定今日所有处于 IN_BUY_ZONE + RIGHT_SIDE 的狙击标的与当日 QQQ/SPY 基准价。30D/90D/180D 需满对应自然日后才永久结算，在此之前显示 Pending (已过去天数/目标天数)，并同步提供「实时跟踪 MtM」参考。'
                : 'Capture & Score snapshots today’s IN_BUY_ZONE + RIGHT_SIDE setups with live QQQ/SPY entry prices. Forward columns lock permanently after 30 / 90 / 180 calendar days elapse (showing Pending X/30d until mature), while Live MtM shows mark-to-market tracking immediately.'}
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {(['30d', '90d', '180d'] as const).map((hKey) => {
                const h = scorecard?.summary.horizons[hKey];
                return (
                  <div key={hKey} className="p-3 rounded border border-border-subtle bg-surface-subtle space-y-1">
                    <div className="flex items-center justify-between font-mono text-xs text-content-muted">
                      <span className="font-semibold text-content-primary uppercase">{hKey} HORIZON</span>
                      <span>{h?.scored_count ?? 0} {language === 'zh' ? '已结算' : 'scored'}</span>
                    </div>
                    <div className="flex items-baseline justify-between font-mono">
                      <span className="text-content-secondary">{language === 'zh' ? '平均收益:' : 'Avg Return:'}</span>
                      <span className="font-semibold text-content-primary">
                        {h?.avg_return_pct != null ? `${h.avg_return_pct >= 0 ? '+' : ''}${h.avg_return_pct}%` : '--'}
                      </span>
                    </div>
                    <div className="flex items-baseline justify-between font-mono">
                      <span className="text-content-secondary">{language === 'zh' ? '跑赢 QQQ:' : 'Alpha vs QQQ:'}</span>
                      <span className={h?.avg_alpha_vs_qqq_pct != null && h.avg_alpha_vs_qqq_pct >= 0 ? 'text-positive-text font-semibold' : 'text-content-primary font-semibold'}>
                        {h?.avg_alpha_vs_qqq_pct != null ? `${h.avg_alpha_vs_qqq_pct >= 0 ? '+' : ''}${h.avg_alpha_vs_qqq_pct}%` : '--'}
                      </span>
                    </div>
                    <div className="flex items-baseline justify-between font-mono">
                      <span className="text-content-secondary">{language === 'zh' ? '胜率 (SPY):' : 'Win vs SPY:'}</span>
                      <span className="text-content-primary">
                        {h?.win_rate_vs_spy_pct != null ? `${h.win_rate_vs_spy_pct}%` : '--'}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>

            {scorecard && scorecard.snapshots.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="border-b border-border-subtle text-content-muted uppercase font-mono">
                      <th className="py-1.5 pr-3">{language === 'zh' ? '日期' : 'Date'}</th>
                      <th className="py-1.5 pr-3">{language === 'zh' ? '标的' : 'Symbol'}</th>
                      <th className="py-1.5 pr-3">{language === 'zh' ? '买入价' : 'Entry'}</th>
                      <th className="py-1.5 pr-3">{language === 'zh' ? 'NDX 相关性' : '^NDX ρ'}</th>
                      <th className="py-1.5 pr-3">{language === 'zh' ? '实时 MtM / α' : 'Live MtM'}</th>
                      <th className="py-1.5 pr-3">30D α(QQQ)</th>
                      <th className="py-1.5 pr-3">90D α(QQQ)</th>
                      <th className="py-1.5 pr-3">180D α(QQQ)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {scorecard.snapshots.slice(0, 12).map((snap) => {
                      const dEl = snap.days_elapsed ?? 0;
                      return (
                      <tr key={snap.id} className="border-b border-border-subtle last:border-b-0">
                        <td className="py-1.5 pr-3 font-mono text-content-muted">{snap.pick_date}</td>
                        <td className="py-1.5 pr-3 font-mono font-semibold text-content-primary">{snap.symbol}</td>
                        <td className="py-1.5 pr-3 font-mono">${snap.entry_price.toFixed(2)} {snap.currency}</td>
                        <td className="py-1.5 pr-3 font-mono">
                          {snap.ndx_correlation_1y != null ? snap.ndx_correlation_1y.toFixed(2) : '--'}
                        </td>
                        <td className="py-1.5 pr-3 font-mono">
                          {snap.mtm_return_pct != null
                            ? `${snap.mtm_return_pct >= 0 ? '+' : ''}${snap.mtm_return_pct}%${snap.mtm_alpha_vs_qqq_pct != null ? ` (α ${snap.mtm_alpha_vs_qqq_pct >= 0 ? '+' : ''}${snap.mtm_alpha_vs_qqq_pct}%)` : ''}`
                            : '--'}
                        </td>
                        <td className="py-1.5 pr-3 font-mono">
                          {snap.alpha_vs_qqq_30d_pct != null ? `${snap.alpha_vs_qqq_30d_pct >= 0 ? '+' : ''}${snap.alpha_vs_qqq_30d_pct}%` : `Pending (${Math.min(dEl, 30)}/30d)`}
                        </td>
                        <td className="py-1.5 pr-3 font-mono">
                          {snap.alpha_vs_qqq_90d_pct != null ? `${snap.alpha_vs_qqq_90d_pct >= 0 ? '+' : ''}${snap.alpha_vs_qqq_90d_pct}%` : `Pending (${Math.min(dEl, 90)}/90d)`}
                        </td>
                        <td className="py-1.5 pr-3 font-mono">
                          {snap.alpha_vs_qqq_180d_pct != null ? `${snap.alpha_vs_qqq_180d_pct >= 0 ? '+' : ''}${snap.alpha_vs_qqq_180d_pct}%` : `Pending (${Math.min(dEl, 180)}/180d)`}
                        </td>
                      </tr>
                    );})}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="text-content-muted font-editorial">
                {language === 'zh'
                  ? '尚无已捕获的狙击买点快照。点击右上角「快照并打分当前买点」保存今日 IN_BUY_ZONE + RIGHT_SIDE 信号。'
                  : 'No sniper snapshots logged yet. Click Capture & Score Sniper Picks above to persist today’s IN_BUY_ZONE + RIGHT_SIDE signals.'}
              </div>
            )}
          </div>
        )}
      </div>

    </>
  );
};
