import React, { useState, useEffect, useCallback, useRef } from 'react';
import { RefreshCw, Sunrise, Clock, Bell, ShieldAlert, BookOpen } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { fetchPreMarketBriefing } from '../api/client';
import { PreMarketBriefingResponse, QuantStrategyProfile } from '../types';
import { QuantStrategySwitcher, getQuantProfileTickers } from './QuantStrategySwitcher';
import { PreMarketTemperatureHero } from './pre-market/PreMarketTemperatureHero';
import { PreMarketRangeTable } from './pre-market/PreMarketRangeTable';
import { PreMarketGlobalPulse } from './pre-market/PreMarketGlobalPulse';
import { PreMarketCatalystsAndThesis } from './pre-market/PreMarketCatalystsAndThesis';
import { PreMarketScorecardPanel } from './pre-market/PreMarketScorecardPanel';
import { BilingualHoverCard } from './BilingualHoverCard';
import { GlossaryModal } from './GlossaryModal';

interface PreMarketViewProps {
  activeStrategy?: QuantStrategyProfile;
  onChangeStrategy?: (strategy: QuantStrategyProfile) => void;
  onSelectTicker: (symbol: string) => void;
  onOpenWatchlist: () => void;
  onOpenEodKanban: () => void;
  onOpenDiscord: () => void;
}

const PRE_MARKET_MKT_STORAGE_KEY = 'prism_market_pref_v1';
const AUTO_POLL_MS = 120_000;

export const PreMarketView: React.FC<PreMarketViewProps> = ({
  activeStrategy: controlledStrategy,
  onChangeStrategy,
  onSelectTicker,
  onOpenWatchlist,
  onOpenEodKanban,
  onOpenDiscord,
}) => {
  const { language } = useLanguage();
  const isZh = language === 'zh';

  const [internalStrategy, setInternalStrategy] = useState<QuantStrategyProfile>('PRISM_SHIELD_2X');
  const activeStrategy = controlledStrategy ?? internalStrategy;
  const handleSelectStrategy = (next: QuantStrategyProfile) => {
    if (onChangeStrategy) onChangeStrategy(next);
    else setInternalStrategy(next);
  };

  const [market, setMarket] = useState<'US' | 'CA'>(() => {
    if (typeof window === 'undefined') return 'US';
    const saved = window.localStorage.getItem(PRE_MARKET_MKT_STORAGE_KEY);
    return saved === 'CA' ? 'CA' : 'US';
  });

  const [data, setData] = useState<PreMarketBriefingResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [showGlossary, setShowGlossary] = useState<boolean>(false);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    try {
      window.localStorage.setItem(PRE_MARKET_MKT_STORAGE_KEY, market);
    } catch {
      // ignore
    }
  }, [market]);

  const loadBriefing = useCallback(
    async (forceRefresh = false) => {
      if (abortRef.current) abortRef.current.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      if (forceRefresh) setRefreshing(true);
      else if (!data) setLoading(true);
      setErrorMsg(null);
      try {
        const res = await fetchPreMarketBriefing(market, language, forceRefresh, controller.signal, activeStrategy);
        if (abortRef.current === controller) {
          setData(res);
        }
      } catch (err: unknown) {
        if (err instanceof Error && err.name === 'AbortError') return;
        const msg = err instanceof Error ? err.message : 'Failed to load Pre-Market Kanban';
        setErrorMsg(msg);
      } finally {
        if (abortRef.current === controller) {
          setLoading(false);
          setRefreshing(false);
        }
      }
    },
    [market, language, activeStrategy]
  );

  useEffect(() => {
    loadBriefing(false);
  }, [loadBriefing]);

  // Live polling + overnight browser tab wake-up guard (force_refresh=true on focus/visibility)
  useEffect(() => {
    const id = window.setInterval(() => {
      if (document.visibilityState === 'visible') {
        loadBriefing(false);
      }
    }, AUTO_POLL_MS);

    const handleWakeUp = () => {
      if (document.visibilityState === 'visible') {
        loadBriefing(true);
      }
    };
    window.addEventListener('focus', handleWakeUp);
    document.addEventListener('visibilitychange', handleWakeUp);
    return () => {
      window.clearInterval(id);
      window.removeEventListener('focus', handleWakeUp);
      document.removeEventListener('visibilitychange', handleWakeUp);
    };
  }, [loadBriefing]);

  if (loading && !data) {
    return (
      <div className="prism-card p-12 flex flex-col items-center justify-center gap-3 text-content-muted">
        <RefreshCw className="w-7 h-7 animate-spin text-brand" />
        <p className="text-xs font-mono">
          {isZh
            ? '正在汇总亚太/欧洲市场、纳指期货及持仓盘前区间...'
            : 'Scanning Asia/Europe markets, NQ=F overnight sessions & holdings ranges...'}
        </p>
      </div>
    );
  }

  if (errorMsg && !data) {
    return (
      <div className="prism-card p-8 text-center space-y-3 border-brand">
        <ShieldAlert className="w-8 h-8 text-brand mx-auto" />
        <h3 className="text-sm font-semibold text-content-primary">
          {isZh ? '盘前汇总加载失败' : 'Pre-Market Kanban Unavailable'}
        </h3>
        <p className="text-xs text-content-secondary font-mono">{errorMsg}</p>
        <button
          type="button"
          onClick={() => loadBriefing(true)}
          className="px-4 py-2 bg-brand text-white rounded-[4px] text-xs font-medium cursor-pointer inline-flex items-center gap-1.5"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>{isZh ? '重试加载' : 'Retry'}</span>
        </button>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="space-y-6">
      {/* Masthead Strip */}
      <div className="prism-card p-5 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2.5">
              <Sunrise className="w-5 h-5 text-brand" />
              <h1 className="text-xl md:text-2xl font-semibold text-content-primary font-editorial">
                {isZh ? '盘前汇总 (09:20 EST 盘前简报)' : 'Pre-Market Kanban (09:20 EST Briefing)'}
              </h1>
              <span className="prism-badge-positive font-mono">{data.data_source}</span>
              <span className="prism-badge-neutral font-mono">
                {data.session_clock.current_time_et}
              </span>
              {data.session_clock.is_limit_order_only && (
                <BilingualHoverCard termKey="Session_23_5_Overnight">
                  <span className="prism-badge-warning font-mono cursor-help">
                    {isZh ? '23/5 夜盘 · 仅限限价单' : '23/5 OVERNIGHT · LIMIT ONLY'}
                  </span>
                </BilingualHoverCard>
              )}
              {data.session_clock.phase === 'CLEARING_PAUSE_23_5' && (
                <BilingualHoverCard termKey="Session_23_5_Overnight">
                  <span className="prism-badge-brand font-mono cursor-help">
                    {isZh ? '20:00–21:00 ET 清算休市窗口' : '20:00–21:00 ET CLEARING PAUSE'}
                  </span>
                </BilingualHoverCard>
              )}
            </div>
            <p className="text-xs md:text-sm text-content-secondary font-editorial">
              {isZh ? data.session_clock.label_zh : data.session_clock.label_en}
            </p>
          </div>

          {/* Controls: US / CA Switch, 09:20 Discord Settings, Refresh Live */}
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="inline-flex bg-surface-subtle p-1 rounded-[4px] border border-border-subtle font-mono text-xs">
              {(['US', 'CA'] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setMarket(m)}
                  className={`px-3 py-1 rounded-[4px] font-medium transition-colors cursor-pointer ${
                    market === m
                      ? 'bg-brand text-white'
                      : 'text-content-secondary hover:text-content-primary'
                  }`}
                >
                  {m === 'US' ? `US (${getQuantProfileTickers(activeStrategy, 'US').longEtf})` : `CA (${getQuantProfileTickers(activeStrategy, 'CA').longEtf})`}
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => setShowGlossary(true)}
              className="h-8 px-3 bg-surface hover:bg-surface-subtle border border-border-subtle hover:border-brand text-content-primary rounded-[4px] text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer"
            >
              <BookOpen className="w-3.5 h-3.5 text-brand" />
              <span>{isZh ? '盘前术语词典 (Vol18)' : 'Pre-Market Glossary (Vol18)'}</span>
            </button>
            <button
              type="button"
              onClick={onOpenDiscord}
              className="h-8 px-3 bg-surface hover:bg-surface-subtle border border-border-subtle hover:border-brand text-content-primary rounded-[4px] text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer"
              title={isZh ? '配置 09:20 EST 自动盘前简报推送' : 'Configure 09:20 EST Pre-Market Briefing Alert'}
            >
              <Bell className="w-3.5 h-3.5 text-brand" />
              <span>{isZh ? '09:20 盘前推送' : '09:20 Alert'}</span>
            </button>

            <button
              type="button"
              onClick={() => loadBriefing(true)}
              disabled={refreshing}
              className="h-8 px-3.5 bg-brand hover:bg-brand-hover text-white rounded-[4px] text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
              <span>{isZh ? '刷新实盘' : 'Refresh Live'}</span>
            </button>
          </div>
        </div>

        <QuantStrategySwitcher
          activeStrategy={activeStrategy}
          onChangeStrategy={handleSelectStrategy}
          market={market}
          isZh={isZh}
        />

        {/* Sub-meta clock strip */}
        <div className="pt-3 border-t border-border-subtle flex flex-wrap items-center justify-between gap-2 text-xs font-mono text-content-muted">
          <div className="flex items-center gap-2">
            <Clock className="w-3.5 h-3.5 text-brand" />
            <span>
              {isZh
                ? `生成时间: ${data.generated_at_et} · 每日自动汇总推送窗口: 美东 09:20–09:29 (非节假日交易日)`
                : `Generated: ${data.generated_at_et} · Scheduled Briefing Alert: 09:20–09:29 ET (Trading Days)`}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {data.gold_trend_status && (
              <span className={data.gold_trend_status.trend_on ? 'prism-badge-positive font-mono' : 'prism-badge-neutral font-mono'}>
                {data.gold_trend_status.symbol}:{' '}
                {data.gold_trend_status.trend_on ? (isZh ? '趋势门控开' : 'GOLD TREND ON') : (isZh ? '趋势门控关' : 'GOLD OFF')}{' '}
                ({data.gold_trend_status.target_gold_pct}%)
              </span>
            )}
            {data.failed_symbols.length > 0 && (
              <span className="text-warning-text">
                {isZh ? '部分回退标的: ' : 'Fallback symbols: '}
                {data.failed_symbols.join(', ')}
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Section 1: 0-100 Temperature Hero + Stand-Down & Daily Thesis */}
      <PreMarketTemperatureHero
        temperature={data.temperature}
        standDown={data.stand_down}
        thesis={data.daily_thesis}
        dateEt={data.session_clock.date_et}
        isZh={isZh}
      />

      {/* Section 2: TQQQ / TQQQ.TO & Holdings Intraday Range Predictor */}
      <PreMarketRangeTable
        assetRanges={data.asset_ranges}
        eodRegimeHint={data.eod_regime_hint}
        onSelectTicker={onSelectTicker}
        onOpenWatchlist={onOpenWatchlist}
        onOpenEodKanban={onOpenEodKanban}
        isZh={isZh}
      />

      {/* Section 3: Asia / Europe Markets + NQ=F Sessions + Cross-Asset Pulse */}
      <PreMarketGlobalPulse
        asia={data.global_markets.asia}
        europe={data.global_markets.europe}
        crossAssets={data.global_markets.cross_assets}
        nqSessions={data.nq_sessions}
        isZh={isZh}
      />

      {/* Section 4: Knowable Calendar, Overnight Headlines, Risks & Opportunities */}
      <PreMarketCatalystsAndThesis
        calendarEvents={data.calendar_events}
        calendarSource={data.calendar_source}
        calendarVerified={data.calendar_verified}
        risks={data.risks}
        opportunities={data.opportunities}
        overnightNews={data.overnight_news}
        isZh={isZh}
      />

      {/* Section 5: Pre-Market Forecast Accuracy Scorecard Ledger */}
      <PreMarketScorecardPanel
        market={market}
        onSelectTicker={onSelectTicker}
        isZh={isZh}
        briefingGeneratedAt={data.generated_at_et}
      />

      <GlossaryModal
        isOpen={showGlossary}
        onClose={() => setShowGlossary(false)}
        titleEn="Pre-Market Kanban & Vol18 Terms Glossary"
        titleZh="盘前看板、Vol18 降波与区间预测词典"
        subtitleEn="Includes Vol18 inverse-volatility weighting, ±0.5σ tactical band vs ±1.0σ risk envelope, Gap_Sigma, and VIX Term Structure."
        subtitleZh="涵盖 Vol18 靶向波动定仓、±0.5σ 精细带宽 vs ±1.0σ 包络、跳空标准差 (Gap_Sigma) 与 VIX 期限结构。"
        termKeys={['Vol18_Target', 'Half_Sigma_Band', 'Range_Hit_Rate_1Sigma', 'Gap_Sigma_Threshold', 'RVol_10D', 'VIX_Contango', 'TNX_10Y', 'DXY_Index', 'MinHold_5D']}
        isZh={isZh}
      />
    </div>
  );
};
