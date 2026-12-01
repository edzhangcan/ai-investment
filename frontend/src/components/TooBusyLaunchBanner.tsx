import React, { useState, useEffect, useCallback } from 'react';
import {
  ArrowRight,
  X,
  RefreshCw,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { BilingualHoverCard } from './BilingualHoverCard';
import { fetchTooBusyDailyAdviceApi } from '../api/client';
import { TooBusyDailyAdviceResponse } from '../types';
import { getStoredTooBusyState } from './TooBusyView';

interface TooBusyLaunchBannerProps {
  onOpenTooBusyTab: () => void;
  isTooBusyTabActive: boolean;
}

const DISMISS_SESSION_KEY = 'too_busy_launch_banner_dismissed_v1';

/**
 * Surfaces daily 15:50 EST strategy advice & live freshness directly at app launch,
 * with a one-click live refresh action before opening Tab 5.
 */
export const TooBusyLaunchBanner: React.FC<TooBusyLaunchBannerProps> = ({
  onOpenTooBusyTab,
  isTooBusyTabActive,
}) => {
  const { language } = useLanguage();
  const isZh = language === 'zh';
  const [advice, setAdvice] = useState<TooBusyDailyAdviceResponse | null>(null);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [dismissed, setDismissed] = useState<boolean>(() => {
    if (typeof window === 'undefined') return false;
    return window.sessionStorage.getItem(DISMISS_SESSION_KEY) === 'true';
  });

  const loadDailyAdvice = useCallback(
    async (forceRefresh = false, signal?: AbortSignal) => {
      if (forceRefresh) setRefreshing(true);
      try {
        const stored = getStoredTooBusyState();
        const res = await fetchTooBusyDailyAdviceApi(
          { ...stored, lang: language, use_live: true, force_refresh: forceRefresh },
          signal
        );
        setAdvice(res);
      } catch (err: unknown) {
        if ((err as { name?: string })?.name !== 'AbortError') {
          console.debug('TooBusyLaunchBanner fetch skipped:', err);
        }
      } finally {
        setRefreshing(false);
      }
    },
    [language]
  );

  useEffect(() => {
    const controller = new AbortController();
    loadDailyAdvice(true, controller.signal);

    const handleRefresh = () => {
      if (document.visibilityState === 'visible') {
        loadDailyAdvice(true);
      }
    };
    const timer = window.setInterval(handleRefresh, 60_000);
    window.addEventListener('focus', handleRefresh);
    document.addEventListener('visibilitychange', handleRefresh);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      window.removeEventListener('focus', handleRefresh);
      document.removeEventListener('visibilitychange', handleRefresh);
    };
  }, [loadDailyAdvice]);

  if (dismissed || isTooBusyTabActive || !advice) return null;

  const handleDismiss = () => {
    setDismissed(true);
    try {
      window.sessionStorage.setItem(DISMISS_SESSION_KEY, 'true');
    } catch {
      // Ignore storage unavailable errors
    }
  };

  const isPositiveSignal =
    advice.action_signal === 'STRONG_BUY_RISK_ON' || advice.action_signal === 'ACCUMULATE_DIP_OR_PIVOT';
  const verdict = advice.beginner_decision_guide?.action_verdict;

  return (
    <div className="mb-6 prism-card p-4 md:p-5">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2.5 text-xs font-mono text-content-muted">
            <BilingualHoverCard termKey="TooBusyStrategy">
              <span className={isPositiveSignal ? 'prism-badge-positive' : 'prism-badge-brand'}>
                ● {isZh ? advice.signal_label_zh : advice.signal_label_en}
              </span>
            </BilingualHoverCard>
            <span>·</span>
            <BilingualHoverCard termKey="EOD_1550_Window">
              <span>{isZh ? advice.execution_clock.label_zh : advice.execution_clock.label_en}</span>
            </BilingualHoverCard>
            {advice.data_freshness && (
              <>
                <span>·</span>
                <span>
                  {advice.data_freshness.is_live_intraday ? 'LIVE' : 'SIM'} {advice.data_freshness.last_updated_est}
                </span>
              </>
            )}
          </div>

          <p className="text-sm text-content-primary leading-relaxed">
            {verdict
              ? (isZh ? verdict.why_plain_zh : verdict.why_plain_en)
              : (isZh ? advice.daily_advice_zh : advice.daily_advice_en)}
          </p>

          {advice.rebalance_required && advice.order_steps.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 pt-1">
              {advice.order_steps.map((step) => (
                <span key={step.step_number} className="prism-badge-neutral text-xs">
                  Step {step.step_number}: {isZh ? step.instruction_zh : step.instruction_en}
                </span>
              ))}
            </div>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={() => loadDailyAdvice(true)}
            disabled={refreshing}
            title={isZh ? '立即刷新实时行情' : 'Refresh Live Quotes'}
            aria-label="Refresh Live Quotes"
            className="p-2 text-content-secondary hover:text-content-primary hover:bg-surface-subtle border border-border-subtle rounded transition-colors cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
          </button>
          <button
            type="button"
            onClick={onOpenTooBusyTab}
            className="px-3.5 py-2 bg-brand hover:bg-brand-hover text-white rounded text-xs font-medium transition-colors flex items-center gap-1.5 cursor-pointer"
          >
            <span>{isZh ? '打开尾盘导航' : 'Open EOD Navigator'}</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={handleDismiss}
            aria-label="Dismiss daily launch signal"
            className="p-2 text-content-muted hover:text-content-primary hover:bg-surface-subtle rounded transition-colors cursor-pointer"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
};
