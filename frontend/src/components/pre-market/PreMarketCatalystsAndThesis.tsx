import React from 'react';
import { Calendar, AlertTriangle, TrendingUp, Newspaper, ExternalLink } from 'lucide-react';
import { PreMarketCalendarEvent, PreMarketBriefingResponse } from '../../types';

interface PreMarketCatalystsAndThesisProps {
  calendarEvents: PreMarketCalendarEvent[];
  calendarSource: string;
  calendarVerified?: boolean;
  risks: PreMarketBriefingResponse['risks'];
  opportunities: PreMarketBriefingResponse['opportunities'];
  overnightNews: PreMarketBriefingResponse['overnight_news'];
  isZh: boolean;
}

export const PreMarketCatalystsAndThesis: React.FC<PreMarketCatalystsAndThesisProps> = ({
  calendarEvents,
  calendarSource,
  calendarVerified,
  risks,
  opportunities,
  overnightNews,
  isZh,
}) => {
  return (
    <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      {/* Left 5 Cols: Knowable Economic Calendar (USD/CAD) + Last-18h News */}
      <div className="lg:col-span-5 prism-card p-5 space-y-4">
        <div className="flex items-center justify-between gap-2 pb-3 border-b-2 border-border-ink">
          <div className="flex items-center gap-2">
            <Calendar className="w-4 h-4 text-brand" />
            <h2 className="text-base font-semibold text-content-primary font-editorial">
              {isZh ? '已知宏观日程 (USD / CAD · 48h)' : 'Knowable Macro Calendar (USD / CAD)'}
            </h2>
          </div>
          <div className="flex items-center gap-1.5">
            {(calendarVerified === false || calendarSource === 'UNAVAILABLE' || calendarSource === 'STATIC_FALLBACK') && (
              <span className="prism-badge-warning font-mono">
                {isZh ? '未校验 · 静态兜底' : 'UNVERIFIED'}
              </span>
            )}
            <span className="prism-badge-neutral font-mono">{calendarSource}</span>
          </div>
        </div>

        {calendarEvents.length === 0 ? (
          calendarSource === 'UNAVAILABLE' || calendarVerified === false ? (
            <div className="p-3 rounded-[4px] bg-warning-bg/35 border border-warning-border text-xs text-content-primary font-editorial flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 text-warning shrink-0 mt-0.5" />
              <span>
                {isZh
                  ? '实时 USD/CAD 财经日历暂不可用（未校验）—— 开盘加减仓前请先人工核实今日宏观日程。'
                  : 'Live USD/CAD economic calendar unavailable (unverified) — verify scheduled macro releases manually before sizing.'}
              </span>
            </div>
          ) : (
            <p className="text-xs text-content-muted font-editorial py-3">
              {isZh
                ? '未来 48 小时内暂无高/中冲击 USD/CAD 宏观经济数据发布。'
                : 'No High or Medium impact USD/CAD macro releases scheduled in the next 48 hours.'}
            </p>
          )
        ) : (
          <div className="divide-y divide-border-subtle border border-border-subtle rounded-[4px] bg-surface">
            {calendarEvents.slice(0, 8).map((ev, idx) => (
              <div key={`${ev.date_et}-${ev.title}-${idx}`} className="p-3 space-y-1 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 font-mono">
                    <span
                      className={
                        ev.impact === 'High' ? 'prism-badge-negative' : 'prism-badge-warning'
                      }
                    >
                      {ev.impact}
                    </span>
                    <span className="font-semibold text-content-primary">{ev.country}</span>
                    <span className="text-content-muted">
                      {ev.date_et} {ev.time_et} ET
                    </span>
                    {ev.is_today && (
                      <span className="prism-badge-brand">{isZh ? '今日' : 'TODAY'}</span>
                    )}
                  </div>
                </div>
                <div className="font-medium text-content-primary font-editorial">{ev.title}</div>
                {(ev.forecast || ev.previous) && (
                  <div className="font-mono text-content-muted">
                    {isZh ? '预期' : 'Forecast'}: {ev.forecast || '--'} ·{' '}
                    {isZh ? '前值' : 'Prev'}: {ev.previous || '--'}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Overnight Post-Close Headlines (<=18h) */}
        <div className="pt-3 border-t border-border-subtle space-y-2.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-content-primary">
            <Newspaper className="w-3.5 h-3.5 text-brand" />
            <span>{isZh ? '盘后至今隔夜关键资讯 (近 18 小时)' : 'Overnight Headlines (Last 18h)'}</span>
          </div>
          {overnightNews.length === 0 ? (
            <p className="text-xs text-content-muted font-editorial">
              {isZh ? '过去 18 小时暂无针对指数或持仓标的的重大盘后突发性新闻。' : 'No material post-close headlines in the last 18 hours for tracked positions.'}
            </p>
          ) : (
            <div className="divide-y divide-border-subtle border border-border-subtle rounded-[4px] bg-surface">
              {overnightNews.slice(0, 5).map((item, idx) => (
                <div key={idx} className="p-2.5 space-y-1 text-xs">
                  <div className="flex items-center justify-between gap-2 font-mono text-content-muted">
                    <span className="font-semibold text-content-primary">${item.symbol}</span>
                    <span>{item.source}</span>
                  </div>
                  <p className="text-content-primary font-editorial leading-snug">{item.title}</p>
                  {item.url && (
                    <a
                      href={item.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-xs text-brand hover:underline"
                    >
                      <span>{isZh ? '查看原文' : 'Read Source'}</span>
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Right 7 Cols: Pre-Market Risks vs Opportunities */}
      <div className="lg:col-span-7 grid grid-cols-1 md:grid-cols-2 gap-5">
        {/* Identified Risks */}
        <div className="prism-card p-5 space-y-3">
          <div className="flex items-center gap-2 pb-3 border-b-2 border-border-ink">
            <AlertTriangle className="w-4 h-4 text-brand" />
            <h3 className="text-base font-semibold text-content-primary font-editorial">
              {isZh ? '盘前潜在风险识别' : 'Identified Pre-Market Risks'}
            </h3>
          </div>

          {risks.length === 0 ? (
            <p className="text-xs text-content-muted font-editorial">
              {isZh ? '暂无显著异常风险信号。' : 'No abnormal pre-market risks flagged.'}
            </p>
          ) : (
            <div className="space-y-2.5">
              {risks.map((r, idx) => (
                <div
                  key={idx}
                  className="p-3 rounded-[4px] border border-brand-border bg-brand-bg/30 space-y-1 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-brand">{r.symbol}</span>
                    <span className={r.severity === 'HIGH' ? 'prism-badge-negative' : 'prism-badge-warning'}>
                      {r.severity}
                    </span>
                  </div>
                  <div className="font-semibold text-content-primary font-editorial">
                    {isZh ? r.title_zh : r.title_en}
                  </div>
                  <p className="text-content-secondary font-editorial leading-relaxed">
                    {isZh ? r.detail_zh : r.detail_en}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Identified Opportunities */}
        <div className="prism-card p-5 space-y-3">
          <div className="flex items-center gap-2 pb-3 border-b-2 border-border-ink">
            <TrendingUp className="w-4 h-4 text-positive" />
            <h3 className="text-base font-semibold text-content-primary font-editorial">
              {isZh ? '盘前潜在机会与切入点' : 'Identified Opportunities'}
            </h3>
          </div>

          <div className="space-y-2.5">
            {opportunities.map((op, idx) => (
              <div
                key={idx}
                className="p-3 rounded-[4px] border border-positive-border bg-positive-bg/30 space-y-1 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-semibold text-positive-text">{op.symbol}</span>
                  <span className="prism-badge-positive">
                    {isZh ? '观察窗口' : 'SETUP'}
                  </span>
                </div>
                <div className="font-semibold text-content-primary font-editorial">
                  {isZh ? op.title_zh : op.title_en}
                </div>
                <p className="text-content-secondary font-editorial leading-relaxed">
                  {isZh ? op.detail_zh : op.detail_en}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
};
