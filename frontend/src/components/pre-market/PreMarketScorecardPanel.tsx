import React, { useState, useEffect, useCallback, useRef } from 'react';
import { CheckCircle2, Camera, RefreshCw, Target, ShieldAlert, ArrowUpRight } from 'lucide-react';
import {
  fetchPreMarketScorecard,
  capturePreMarketSnapshotApi,
  scorePreMarketSnapshotsApi,
} from '../../api/client';
import { PreMarketScorecardResponse, PreMarketScorecardRow, QuantStrategyProfile } from '../../types';
import { BilingualHoverCard } from '../BilingualHoverCard';

interface PreMarketScorecardPanelProps {
  market: 'US' | 'CA';
  activeStrategy?: QuantStrategyProfile;
  onSelectTicker: (symbol: string) => void;
  isZh: boolean;
  briefingGeneratedAt?: string;
}

const getOutcomeBadge = (row: PreMarketScorecardRow, isZh: boolean): { cls: string; label: string } => {
  switch (row.outcome) {
    case 'IN_1SIGMA':
      return { cls: 'prism-badge-positive', label: isZh ? '1σ 命中' : 'IN 1σ' };
    case 'IN_STRESS':
      return { cls: 'prism-badge-neutral', label: isZh ? '1.5σ 压力带内' : 'IN 1.5σ' };
    case 'MISS':
      return { cls: 'prism-badge-negative', label: isZh ? '超界偏离' : 'MISS' };
    default:
      return { cls: 'prism-badge-neutral opacity-75', label: isZh ? '待收盘结算' : 'PENDING' };
  }
};

const getCalibrationBadgeClass = (verdict: string): string => {
  switch (verdict) {
    case 'WELL_CALIBRATED':
      return 'prism-badge-positive';
    case 'TOO_NARROW':
      return 'prism-badge-negative';
    case 'TOO_WIDE':
      return 'prism-badge-warning';
    default:
      return 'prism-badge-neutral';
  }
};

export const PreMarketScorecardPanel: React.FC<PreMarketScorecardPanelProps> = ({
  market,
  activeStrategy,
  onSelectTicker,
  isZh,
  briefingGeneratedAt,
}) => {
  const PAGE_SIZE = 25;
  const [days, setDays] = useState<30 | 90>(30);
  const [page, setPage] = useState<number>(1);
  const [data, setData] = useState<PreMarketScorecardResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [busyAction, setBusyAction] = useState<'capture' | 'score' | null>(null);
  const [statusNote, setStatusNote] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const loadScorecard = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    try {
      const res = await fetchPreMarketScorecard(market, days, '', true, controller.signal);
      if (abortRef.current === controller) {
        setData(res);
      }
    } catch (err: unknown) {
      if (err instanceof Error && err.name === 'AbortError') return;
      console.error('Pre-Market scorecard fetch failed:', err);
    } finally {
      if (abortRef.current === controller) {
        setLoading(false);
      }
    }
  }, [market, days, briefingGeneratedAt]);

  useEffect(() => {
    setPage(1);
    loadScorecard();
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, [loadScorecard]);

  const handleCaptureToday = async () => {
    setBusyAction('capture');
    setStatusNote(null);
    try {
      const res = await capturePreMarketSnapshotApi(market, activeStrategy);
      setData(res.scorecard);
      const cap = Number(res.captured || 0);
      const upd = Number(res.updated || 0);
      setStatusNote(
        isZh
          ? `已存档 ${cap} 条新预测，升级 ${upd} 条。`
          : `Archived ${cap} new forecast(s), upgraded ${upd}.`
      );
    } catch (err) {
      setStatusNote(err instanceof Error ? err.message : 'Capture failed');
    } finally {
      setBusyAction(null);
    }
  };

  const handleScoreSettled = async () => {
    setBusyAction('score');
    setStatusNote(null);
    try {
      const res = await scorePreMarketSnapshotsApi(market);
      setData(res.scorecard);
      const scored = Number(res.scored || 0);
      setStatusNote(
        isZh
          ? `已对 ${scored} 条已收盘记录完成 OHLC 结算比对。`
          : `Settled ${scored} pending forecast(s) against realized daily OHLC.`
      );
    } catch (err) {
      setStatusNote(err instanceof Error ? err.message : 'Scoring failed');
    } finally {
      setBusyAction(null);
    }
  };

  const summary = data?.summary;
  const snapshots = data?.snapshots || [];
  const totalPages = Math.max(1, Math.ceil(snapshots.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pagedSnapshots = snapshots.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  return (
    <div className="prism-card p-6 space-y-5">
      {/* Header Strip */}
      <div className="prism-section-head flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Target className="w-4 h-4 text-brand shrink-0" />
            <h2 className="text-base md:text-lg font-semibold text-content-primary font-editorial">
              <BilingualHoverCard termKey="Range_Hit_Rate_1Sigma">
                <span>
                  {isZh
                    ? '盘前预测准确率追溯账本 (09:20 预测 vs 16:00 实盘)'
                    : 'Pre-Market Forecast Accuracy Scorecard (09:20 Call vs. 16:00 Close)'}
                </span>
              </BilingualHoverCard>
            </h2>
            {summary && (
              <span className={`${getCalibrationBadgeClass(summary.calibration_verdict)} font-mono text-xs`}>
                {isZh ? summary.calibration_label_zh : summary.calibration_label_en}
              </span>
            )}
          </div>
          <p className="text-xs text-content-muted font-editorial">
            {isZh
              ? '自动记录每日 09:20 ET 对 TQQQ 及核心持仓股的 1σ / 1.5σ 区间预测，并在收盘后 (16:05 ET) 比对实际 OHLC 验证模型校准度。'
              : 'Automatically logs daily 09:20 ET 1σ / 1.5σ range forecasts for TQQQ & core holdings and scores them after 16:05 ET close.'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <div className="inline-flex bg-surface-subtle p-1 rounded-[4px] border border-border-subtle font-mono text-xs">
            {([30, 90] as const).map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => setDays(d)}
                className={`px-2.5 py-1 rounded-[4px] font-medium cursor-pointer transition-colors ${
                  days === d ? 'bg-brand text-white' : 'text-content-secondary hover:text-content-primary'
                }`}
              >
                {d}D
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={handleCaptureToday}
            disabled={busyAction !== null}
            className="h-8 px-3 rounded-[4px] bg-surface hover:bg-surface-subtle border border-border-subtle hover:border-brand text-xs font-medium text-content-primary inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
          >
            <Camera className="w-3.5 h-3.5 text-brand" />
            <span>{busyAction === 'capture' ? (isZh ? '存档中...' : 'Capturing...') : (isZh ? '捕获今日快照' : 'Capture Today')}</span>
          </button>

          <button
            type="button"
            onClick={handleScoreSettled}
            disabled={busyAction !== null}
            className="h-8 px-3 rounded-[4px] bg-brand hover:bg-brand-hover text-white text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${busyAction === 'score' ? 'animate-spin' : ''}`} />
            <span>{busyAction === 'score' ? (isZh ? '结算中...' : 'Scoring...') : (isZh ? '结算已收盘' : 'Score Settled')}</span>
          </button>
        </div>
      </div>

      {statusNote && (
        <div className="px-3 py-2 rounded-[4px] bg-surface-subtle border border-border-subtle text-xs font-mono text-content-secondary">
          {statusNote}
        </div>
      )}

      {/* 4-Card KPI Strip */}
      {summary && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="p-3.5 rounded-[4px] bg-surface-subtle border border-border-subtle space-y-1">
            <div className="text-xs text-content-muted font-medium">
              <BilingualHoverCard termKey="Half_Sigma_Band">
                <span className="cursor-help">{isZh ? '精细 ±0.5σ / ±1σ 命中' : '±0.5σ Core / ±1σ Envelope'}</span>
              </BilingualHoverCard>
            </div>
            <div className="text-lg font-semibold font-mono tabular-nums text-positive-text">
              {summary.close_hit_rate_half_sigma_pct != null ? `${summary.close_hit_rate_half_sigma_pct.toFixed(1)}%` : '—'}
              <span className="text-xs text-content-muted font-normal">
                {' '}/ {summary.close_hit_rate_1sigma_pct !== null ? `${summary.close_hit_rate_1sigma_pct.toFixed(1)}%` : '—'}
              </span>
            </div>
            <div className="text-xs font-mono text-content-muted">
              {isZh
                ? `0.5σ目标 ~${summary.target_half_sigma_pct ?? 38.3}% · 1σ目标 ~${summary.target_1sigma_pct}%`
                : `0.5σ ~${summary.target_half_sigma_pct ?? 38.3}% · 1σ ~${summary.target_1sigma_pct}%`}
            </div>
          </div>

          <div className="p-3.5 rounded-[4px] bg-surface-subtle border border-border-subtle space-y-1">
            <div className="text-xs text-content-muted font-medium">
              {isZh ? '1.5σ 压力带包含率' : '1.5σ Stress Containment'}
            </div>
            <div className="text-lg font-semibold font-mono tabular-nums text-content-primary">
              {summary.close_hit_rate_stress_pct !== null ? `${summary.close_hit_rate_stress_pct.toFixed(1)}%` : '—'}
            </div>
            <div className="text-xs font-mono text-content-muted">
              {isZh ? `目标 ~${summary.target_stress_pct}% · 盘中全包 ` : `Target ~${summary.target_stress_pct}% · Intraday `}
              {summary.intraday_containment_pct !== null ? `${summary.intraday_containment_pct.toFixed(1)}%` : '—'}
            </div>
          </div>

          <div className="p-3.5 rounded-[4px] bg-surface-subtle border border-border-subtle space-y-1">
            <div className="text-xs text-content-muted font-medium">
              {isZh ? '破界样本平均偏离' : 'Avg Outside Miss %'}
            </div>
            <div className="text-lg font-semibold font-mono tabular-nums text-brand-text">
              {summary.avg_outside_error_pct !== null ? `${summary.avg_outside_error_pct.toFixed(2)}%` : '—'}
            </div>
            <div className="text-xs font-mono text-content-muted">
              {isZh ? '仅统计收于 1σ 区间外的偏差' : 'Mean overshoot outside 1σ envelope'}
            </div>
          </div>

          <div className="p-3.5 rounded-[4px] bg-surface-subtle border border-border-subtle space-y-1">
            <div className="text-xs text-content-muted font-medium">
              {isZh ? '模型校准结论 & 样本量' : 'Calibration & Sample Count'}
            </div>
            <div className="flex items-center gap-2">
              <span className={`${getCalibrationBadgeClass(summary.calibration_verdict)} text-xs font-mono`}>
                {isZh ? summary.calibration_label_zh : summary.calibration_label_en}
              </span>
            </div>
            <div className="text-xs font-mono text-content-muted">
              {isZh
                ? `已结算 ${summary.scored_count} / 待结算 ${summary.pending_count}`
                : `Scored ${summary.scored_count} / Pending ${summary.pending_count}`}
            </div>
          </div>
        </div>
      )}

      {summary && summary.scored_count > 0 && (
        <div className="space-y-2.5">
          <div className="p-3 rounded-[4px] bg-surface-subtle border border-border-subtle text-xs font-editorial text-content-secondary flex items-start gap-2">
            {summary.calibration_verdict === 'TOO_NARROW' ? (
              <ShieldAlert className="w-4 h-4 text-brand shrink-0 mt-0.5" />
            ) : (
              <CheckCircle2 className="w-4 h-4 text-positive shrink-0 mt-0.5" />
            )}
            <span>{isZh ? summary.calibration_note_zh : summary.calibration_note_en}</span>
          </div>

          {summary.insights && summary.insights.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-xs">
              {summary.insights.map((ins) => (
                <div key={ins.code} className="p-3 rounded-[4px] bg-surface-subtle border border-border-subtle space-y-1">
                  <div className="font-semibold text-content-primary font-editorial">
                    {isZh ? ins.title_zh : ins.title_en}
                  </div>
                  <p className="text-content-secondary font-editorial leading-relaxed">
                    {isZh ? ins.detail_zh : ins.detail_en}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Empty State or Chronological Monospace Ledger */}
      {loading && !data ? (
        <div className="py-8 text-center text-xs font-mono text-content-muted">
          {isZh ? '正在读取盘前预测历史账本...' : 'Loading Pre-Market forecast scorecard ledger...'}
        </div>
      ) : snapshots.length === 0 ? (
        <div className="p-6 rounded-[4px] bg-surface-subtle border border-border-subtle text-center space-y-2.5">
          <p className="text-xs md:text-sm font-medium text-content-primary font-editorial">
            {isZh
              ? '暂无历史盘前预测存档记录'
              : 'No archived Pre-Market range forecasts yet'}
          </p>
          <p className="text-xs text-content-muted font-editorial max-w-2xl mx-auto leading-relaxed">
            {isZh
              ? '每个交易日 09:20 ET 系统会自动保存一份官方盘前 1σ 区间快照（无需配置 Discord 也会落库），并于 16:05 ET 收盘后自动比对结算。您也可以点击右上方「捕获今日快照」立即存档测试。'
              : 'On every trading day at 09:20 ET, the backend automatically snapshots 1σ range forecasts (even without Discord webhooks) and scores them against real OHLC bars after 16:05 ET. Click "Capture Today" above to archive a baseline now.'}
          </p>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-[4px] border border-border-subtle">
          <table className="min-w-full text-xs text-left">
            <thead className="bg-surface-subtle text-content-secondary border-b border-border-subtle font-medium">
              <tr>
                <th className="py-2 px-3">{isZh ? '日期 (ET)' : 'Date (ET)'}</th>
                <th className="py-2 px-3">{isZh ? '标的' : 'Symbol'}</th>
                <th className="py-2 px-3 font-mono">{isZh ? '盘前参考价' : 'Ref Price'}</th>
                <th className="py-2 px-3 font-mono">
                  <BilingualHoverCard termKey="Half_Sigma_Band">
                    <span className="cursor-help">{isZh ? '精细 ±0.5σ / 宽包络 ±1σ' : 'Core ±0.5σ / Env ±1σ'}</span>
                  </BilingualHoverCard>
                </th>
                <th className="py-2 px-3 font-mono">{isZh ? '实际低–高 / 收盘' : 'Realized Low–High / Close'}</th>
                <th className="py-2 px-3">{isZh ? '检验结果' : 'Status'}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle bg-surface font-mono tabular-nums">
              {pagedSnapshots.map((row) => {
                const badge = getOutcomeBadge(row, isZh);
                const errStr =
                  row.range_error_pct && row.range_error_pct > 0
                    ? ` (+${row.range_error_pct.toFixed(2)}%)`
                    : '';
                return (
                  <tr
                    key={`${row.snapshot_date}-${row.market}-${row.symbol}`}
                    className="hover:bg-surface-subtle transition-colors"
                  >
                    <td className="py-2 px-3 text-content-secondary whitespace-nowrap">
                      {row.snapshot_date}
                    </td>
                    <td className="py-2 px-3 whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => onSelectTicker(row.symbol)}
                        className="inline-flex items-center gap-1 font-semibold text-content-primary hover:text-brand cursor-pointer"
                      >
                        <span>{row.symbol}</span>
                        <ArrowUpRight className="w-3 h-3 text-brand" />
                      </button>
                    </td>
                    <td className="py-2 px-3 text-content-primary whitespace-nowrap">
                      ${row.ref_price.toFixed(2)}
                    </td>
                    <td className="py-2 px-3 text-content-secondary whitespace-nowrap">
                      {row.half_sigma_low != null && row.half_sigma_high != null && (
                        <div className="text-content-primary font-medium">
                          ${row.half_sigma_low.toFixed(2)}–${row.half_sigma_high.toFixed(2)}{' '}
                          <span className="text-content-muted">(±{(row.em_1sigma_pct * 0.5).toFixed(1)}%)</span>
                        </div>
                      )}
                      <div className="text-content-muted">
                        Env ${row.expected_low.toFixed(2)}–${row.expected_high.toFixed(2)} (±{row.em_1sigma_pct.toFixed(1)}%)
                      </div>
                    </td>
                    <td className="py-2 px-3 text-content-primary whitespace-nowrap">
                      {row.realized_close !== null && row.realized_close !== undefined
                        ? `$${(row.realized_low ?? row.realized_close).toFixed(2)}–$${(
                            row.realized_high ?? row.realized_close
                          ).toFixed(2)} / $${row.realized_close.toFixed(2)}${
                            row.realized_move_pct !== null && row.realized_move_pct !== undefined
                              ? ` (${row.realized_move_pct >= 0 ? '+' : ''}${row.realized_move_pct.toFixed(2)}%)`
                              : ''
                          }`
                        : '—'}
                    </td>
                    <td className="py-2 px-3 whitespace-nowrap">
                      <span className={`${badge.cls} text-xs`}>
                        {badge.label}
                        {errStr}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {snapshots.length > PAGE_SIZE && (
            <div className="px-3.5 py-2.5 bg-surface-subtle border-t border-border-subtle flex flex-wrap items-center justify-between gap-2 text-xs font-mono">
              <span className="text-content-muted">
                {isZh
                  ? `显示 ${(safePage - 1) * PAGE_SIZE + 1}–${Math.min(safePage * PAGE_SIZE, snapshots.length)} / 共 ${snapshots.length} 条`
                  : `Showing ${(safePage - 1) * PAGE_SIZE + 1}–${Math.min(safePage * PAGE_SIZE, snapshots.length)} of ${snapshots.length} records`}
              </span>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  disabled={safePage <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="px-2.5 py-1 rounded-[4px] border border-border-subtle bg-surface hover:border-brand disabled:opacity-40 cursor-pointer"
                >
                  {isZh ? '上一页' : 'Prev'}
                </button>
                <span className="px-2 text-content-primary">
                  {safePage} / {totalPages}
                </span>
                <button
                  type="button"
                  disabled={safePage >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  className="px-2.5 py-1 rounded-[4px] border border-border-subtle bg-surface hover:border-brand disabled:opacity-40 cursor-pointer"
                >
                  {isZh ? '下一页' : 'Next'}
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
