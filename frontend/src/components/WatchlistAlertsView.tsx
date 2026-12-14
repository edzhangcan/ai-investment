import React, { Suspense, lazy, useState, useEffect, useMemo, useCallback, useRef } from 'react';
import {
  ArrowLeft,
  Bell,
  Briefcase,
  Calculator,
  Check,
  CheckCircle2,
  Plus,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Sparkles,
  Star,
  Trash2,
  TrendingUp,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import {
  fetchWatchlistApi,
  deleteWatchlistApi,
  syncWatchlistTargetsApi,
  setStockBucketApi,
  refreshRecommendationsApi,
  fetchValuationAlertSettings,
  saveValuationAlertSettings,
  fetchAlertHistoryApi,
  deleteAlertHistoryItemApi,
  clearAllAlertHistoryApi,
  triggerPriceAlertCheckApi,
  fetchPortfolioNewsAnalysis,
  fetchLiveFxRateApi,
  validateWatchlistSymbolApi,
} from '../api/client';
import {
  StockTrackingItem,
  StockBucket,
  ValuationAlertSettings,
  PriceAlertHistoryItem,
  PortfolioNewsAnalysisResponse,
  QuantStrategyProfile,
} from '../types';
import { useVisibilityPolling } from '../hooks/useVisibilityPolling';

const BuyInHoldingModal = lazy(() => import('./BuyInHoldingModal').then((m) => ({ default: m.BuyInHoldingModal })));
const SellOffHoldingModal = lazy(() => import('./SellOffHoldingModal').then((m) => ({ default: m.SellOffHoldingModal })));
const ExecutionLedgerPanel = lazy(() => import('./ExecutionLedgerPanel').then((m) => ({ default: m.ExecutionLedgerPanel })));

export type WatchlistItem = StockTrackingItem;

interface WatchlistAlertsViewProps {
  activeStrategy?: QuantStrategyProfile;
  onSelectStock: (symbol: string) => void;
  onOpenSizing: (symbol: string) => void;
  onOpenDiscord: () => void;
  onOpenValuationSettings: () => void;
  onBackToResearch: () => void;
  onWatchlistChange?: () => void;
}

/**
 * Full-Page Portfolio, Watchlist & Price Alerts Command Center (`PL-738.2`).
 * Replaces the cramped 512px WatchlistDrawer with Paper & Vermilion v2.0 editorial tables,
 * visual Distance-to-Buy-Zone bars, and inline per-ticker Buy/Sell target overrides.
 */
export const WatchlistAlertsView: React.FC<WatchlistAlertsViewProps> = ({
  activeStrategy,
  onSelectStock,
  onOpenSizing,
  onOpenDiscord,
  onOpenValuationSettings,
  onBackToResearch,
  onWatchlistChange,
}) => {
  const { t, language } = useLanguage();
  const isZh = language === 'zh';

  const [activeBucketTab, setActiveBucketTab] = useState<'HOLDINGS' | 'LEDGER' | 'WATCHLIST' | 'DISCOVERY'>('HOLDINGS');
  const [items, setItems] = useState<StockTrackingItem[]>([]);
  const [regularOpps, setRegularOpps] = useState<any[]>([]);
  const [alertHistory, setAlertHistory] = useState<PriceAlertHistoryItem[]>([]);
  const [valSettings, setValSettings] = useState<ValuationAlertSettings>({
    global_mos_pct: 15.0,
    technical_anchor_mode: 'adaptive_balanced',
    ticker_overrides: {},
  });

  // Inline editable price targets: { SYMBOL: { target_buy: string, target_sell: string } }
  const [overrideDrafts, setOverrideDrafts] = useState<Record<string, { target_buy: string; target_sell: string }>>({});
  const [savedSymbolFeedback, setSavedSymbolFeedback] = useState<string | null>(null);

  const [loading, setLoading] = useState(false);
  const [isFetchingOpps, setIsFetchingOpps] = useState(false);
  const [isSyncing, setIsSyncing] = useState(false);
  const [isScanningAlerts, setIsScanningAlerts] = useState(false);
  const [fxRateCad, setFxRateCad] = useState<number>(1.368);
  const [fxProvenance, setFxProvenance] = useState<string>('FALLBACK_ESTIMATE');
  const [showCatalystStrip, setShowCatalystStrip] = useState(false);
  const [loadingCatalysts, setLoadingCatalysts] = useState(false);
  const [catalystData, setCatalystData] = useState<PortfolioNewsAnalysisResponse | null>(null);
  const [notice, setNotice] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  // Inline single-row Add form state
  const [newBucket, setNewBucket] = useState<StockBucket>('WATCHLIST');
  const [newSymbol, setNewSymbol] = useState('');
  const [newName, setNewName] = useState('');
  const [newTarget, setNewTarget] = useState('');
  const [newBuyPrice, setNewBuyPrice] = useState('');
  const [newAlloc, setNewAlloc] = useState('3.0');
  const [newShares, setNewShares] = useState('10');

  // Action Modals
  const [activeModalItem, setActiveModalItem] = useState<StockTrackingItem | null>(null);
  const [isBuyInModalOpen, setIsBuyInModalOpen] = useState(false);
  const [isSellOffModalOpen, setIsSellOffModalOpen] = useState(false);
  const dirtyDraftSymbolsRef = useRef<Set<string>>(new Set());

  const updateDraftField = (sym: string, field: 'target_buy' | 'target_sell', value: string) => {
    dirtyDraftSymbolsRef.current.add(sym);
    setOverrideDrafts((prev) => ({
      ...prev,
      [sym]: { ...(prev[sym] || { target_buy: '', target_sell: '' }), [field]: value },
    }));
  };

  const syncDraftsFromData = useCallback(
    (stockItems: StockTrackingItem[], settings: ValuationAlertSettings) => {
      setOverrideDrafts((prev) => {
        const drafts: Record<string, { target_buy: string; target_sell: string }> = {};
        stockItems.forEach((it) => {
          const sym = it.symbol.toUpperCase().trim();
          if (dirtyDraftSymbolsRef.current.has(sym) && prev[sym]) {
            drafts[sym] = prev[sym];
            return;
          }
          const ov = settings.ticker_overrides?.[sym] || {};
          drafts[sym] = {
            target_buy:
              ov.target_buy != null
                ? String(ov.target_buy)
                : it.target_buy_price != null
                ? String(it.target_buy_price)
                : '',
            target_sell:
              ov.target_sell != null
                ? String(ov.target_sell)
                : it.target_sell_price != null
                ? String(it.target_sell_price)
                : '',
          };
        });
        return drafts;
      });
    },
    []
  );

  const loadWorkspaceData = useCallback(async () => {
    setLoading(true);
    try {
      const [stockItems, settings, alerts, fxRes] = await Promise.all([
        fetchWatchlistApi('ALL'),
        fetchValuationAlertSettings().catch(() => ({
          global_mos_pct: 15.0,
          technical_anchor_mode: 'adaptive_balanced',
          ticker_overrides: {},
        })),
        fetchAlertHistoryApi().catch(() => []),
        fetchLiveFxRateApi(true, false).catch(() => ({ rate: 1.368, provenance: 'FALLBACK_ESTIMATE' })),
      ]);
      if (fxRes && Number(fxRes.rate) > 0.5) {
        setFxRateCad(Number(fxRes.rate));
        setFxProvenance(String(fxRes.provenance || 'LIVE'));
      }
      setItems(stockItems);
      setValSettings(settings);
      setAlertHistory(alerts);
      syncDraftsFromData(stockItems, settings);
    } catch (e) {
      console.warn('Failed to load Watchlist & Alerts workspace:', e);
    } finally {
      setLoading(false);
    }
  }, [syncDraftsFromData]);

  const loadOpportunities = useCallback(async () => {
    setIsFetchingOpps(true);
    try {
      const savedCountry = typeof window !== 'undefined' && window.localStorage.getItem('prism_market_pref_v1') === 'CA' ? 'CA' : 'US';
      const res = await refreshRecommendationsApi('ALL', 0, language === 'zh' ? 'zh' : language === 'hybrid' ? 'hybrid' : 'en', savedCountry);
      const pool = res?.recommended_stocks || res?.overall_recommended_stocks || res?.recommendations || [];
      const opps = pool
        .filter((r: any) => {
          const ceiling = r.key_metrics?.ideal_buy_range_max || r.ideal_buy_range_max || 0;
          const price = r.current_price || 0;
          return r.symbol && ceiling > 0 && price > 0 && price <= ceiling * 0.90;
        })
        .map((r: any) => {
          const ceiling = r.key_metrics?.ideal_buy_range_max || r.ideal_buy_range_max || 0;
          const price = r.current_price || 0;
          const discountPct = ceiling > 0 ? Math.round(((ceiling - price) / ceiling) * 100) : 10;
          return { ...r, ideal_buy_range_max: ceiling, upside_discount_pct: discountPct };
        });
      setRegularOpps(opps.slice(0, 12));
    } catch (e) {
      console.debug('Discovery scan skipped:', e);
    } finally {
      setIsFetchingOpps(false);
    }
  }, [language]);

  useEffect(() => {
    loadWorkspaceData();
  }, [loadWorkspaceData]);

  useEffect(() => {
    if (activeBucketTab === 'DISCOVERY') {
      loadOpportunities();
    }
  }, [activeBucketTab, loadOpportunities]);

  useVisibilityPolling(loadWorkspaceData, 30000, { onResumeCooldownMs: 30000 });

  const holdings = useMemo(() => items.filter((it) => it.bucket === 'HOLDING'), [items]);
  const watchlist = useMemo(() => items.filter((it) => it.bucket === 'WATCHLIST' || !it.bucket), [items]);
  const trackedSet = useMemo(() => new Set(items.map((it) => it.symbol.toUpperCase().trim())), [items]);
  const displayedOpps = useMemo(
    () => regularOpps.filter((o) => !trackedSet.has(String(o.symbol).toUpperCase().trim())),
    [regularOpps, trackedSet]
  );

  // Portfolio Aggregates (FX-normalized into CAD so USD & .TO/.V CAD positions never sum 1:1)
  const toCadMultiplier = (sym: string): number => {
    const u = String(sym || '').toUpperCase().trim();
    return u.endsWith('.TO') || u.endsWith('.V') ? 1.0 : fxRateCad;
  };
  const portfolioTotalValue = holdings.reduce((sum, h) => {
    const rawVal =
      h.total_value != null
        ? h.total_value
        : (h.shares_held || 0) * (h.current_price || h.buy_in_price || 0);
    return sum + rawVal * toCadMultiplier(h.symbol);
  }, 0);
  const portfolioTotalCost = holdings.reduce((sum, h) => {
    const rawCost =
      h.total_cost != null
        ? h.total_cost
        : (h.shares_held || 0) * (h.buy_in_price || 0);
    return sum + rawCost * toCadMultiplier(h.symbol);
  }, 0);
  const portfolioPnlDollar = portfolioTotalValue - portfolioTotalCost;
  const portfolioPnlPct = portfolioTotalCost > 0 ? (portfolioPnlDollar / portfolioTotalCost) * 100 : 0;

  const holdingsAtRisk = holdings.filter((h) => {
    const px = h.current_price || 0;
    const floor = h.falsification_floor || 0;
    return px > 0 && floor > 0 && px <= floor * 1.03;
  }).length;

  const rightSideBuyReady = watchlist.filter((w) => {
    const px = w.current_price || 0;
    const sym = w.symbol.toUpperCase().trim();
    const draftBuy = parseFloat(overrideDrafts[sym]?.target_buy || '') || w.target_buy_price || 0;
    return px > 0 && draftBuy > 0 && px <= draftBuy && w.batting_zone === 'RIGHT_SIDE';
  }).length;

  const handleSaveInlineOverride = async (item: StockTrackingItem) => {
    const sym = item.symbol.toUpperCase().trim();
    const draft = overrideDrafts[sym] || { target_buy: '', target_sell: '' };
    const parsedBuy = draft.target_buy.trim() ? parseFloat(draft.target_buy) : null;
    const parsedSell = draft.target_sell.trim() ? parseFloat(draft.target_sell) : null;

    try {
      const nextOverrides = { ...(valSettings.ticker_overrides || {}) };
      if ((parsedBuy && parsedBuy > 0) || (parsedSell && parsedSell > 0)) {
        nextOverrides[sym] = {
          target_buy: parsedBuy && parsedBuy > 0 ? parsedBuy : null,
          target_sell: parsedSell && parsedSell > 0 ? parsedSell : null,
        };
      } else {
        delete nextOverrides[sym];
      }

      const [updatedSettings] = await Promise.all([
        saveValuationAlertSettings({
          ...valSettings,
          ticker_overrides: nextOverrides,
        }),
        setStockBucketApi({
          symbol: sym,
          company_name: item.company_name,
          bucket: item.bucket,
          target_buy_price: parsedBuy && parsedBuy > 0 ? parsedBuy : undefined,
          target_sell_price: parsedSell && parsedSell > 0 ? parsedSell : undefined,
          portfolio_allocation_pct: item.portfolio_allocation_pct,
        }),
      ]);

      dirtyDraftSymbolsRef.current.delete(sym);
      setValSettings(updatedSettings);
      await loadWorkspaceData();
      if (onWatchlistChange) onWatchlistChange();
      setSavedSymbolFeedback(sym);
      setTimeout(() => setSavedSymbolFeedback(null), 2500);
    } catch (e) {
      setNotice({ type: 'error', text: isZh ? `保存 ${sym} 预警阈值失败` : `Failed to save thresholds for ${sym}` });
    }
  };

  const handleToggleCatalystStrip = async () => {
    const nextOpen = !showCatalystStrip;
    setShowCatalystStrip(nextOpen);
    if (nextOpen && !catalystData && holdings.length > 0 && !loadingCatalysts) {
      setLoadingCatalysts(true);
      try {
        const res = await fetchPortfolioNewsAnalysis('ALL', false);
        setCatalystData(res);
      } catch (e) {
        console.warn('Lazy catalyst strip load failed:', e);
      } finally {
        setLoadingCatalysts(false);
      }
    }
  };

  const handleSyncTargets = async () => {
    setIsSyncing(true);
    try {
      await syncWatchlistTargetsApi();
      await loadWorkspaceData();
      if (onWatchlistChange) onWatchlistChange();
      setNotice({
        type: 'success',
        text: t.syncTargetsSuccess || 'All Watchlist targets synced to 95% Buy Ceiling!',
      });
      setTimeout(() => setNotice(null), 3500);
    } catch {
      setNotice({ type: 'error', text: isZh ? '同步目标价失败' : 'Failed to sync target prices.' });
    } finally {
      setIsSyncing(false);
    }
  };

  const handleScanAlertsNow = async () => {
    setIsScanningAlerts(true);
    try {
      await triggerPriceAlertCheckApi();
      const updatedHistory = await fetchAlertHistoryApi();
      setAlertHistory(updatedHistory);
      setNotice({
        type: 'success',
        text: isZh ? '已完成全部持仓与自选股实时预警扫描' : 'Live Watchlist & Holdings alert scan completed.',
      });
      setTimeout(() => setNotice(null), 3500);
    } catch {
      setNotice({ type: 'error', text: isZh ? '预警扫描失败' : 'Alert check failed.' });
    } finally {
      setIsScanningAlerts(false);
    }
  };

  const handleAddSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setNotice(null);
    if (!newSymbol.trim()) return;

    let sharesNum: number | undefined;
    if (newBucket === 'HOLDING') {
      sharesNum = parseFloat(newShares);
      if (isNaN(sharesNum) || sharesNum <= 0) {
        setNotice({
          type: 'error',
          text: isZh ? '请输入大于 0 的持股数量（支持小数或整股）。' : 'Please enter valid shares greater than 0.',
        });
        return;
      }
    }

    const sym = newSymbol.trim().toUpperCase();
    try {
      const valRes = await validateWatchlistSymbolApi(sym);
      if (!valRes.valid) {
        setNotice({
          type: 'error',
          text: isZh
            ? `股票代码「${sym}」无法通过实时行情校验，请核对代码（例如 NVDA、QLD、CGL.TO）。`
            : valRes.reason || `Ticker '${sym}' could not be verified. Check symbol (e.g. NVDA, CGL.TO).`,
        });
        return;
      }
      await setStockBucketApi({
        symbol: valRes.symbol || sym,
        company_name: newName.trim() || valRes.company_name || `${sym} Corp`,
        bucket: newBucket,
        target_buy_price: newTarget ? parseFloat(newTarget) : undefined,
        buy_in_price: newBuyPrice ? parseFloat(newBuyPrice) : undefined,
        shares_held: sharesNum,
        portfolio_allocation_pct: newBucket === 'WATCHLIST' ? parseFloat(newAlloc) || 3.0 : undefined,
        validate_symbol: true,
      });
      setNewSymbol('');
      setNewName('');
      setNewTarget('');
      setNewBuyPrice('');
      setNewShares('10');
      await loadWorkspaceData();
      if (onWatchlistChange) onWatchlistChange();
      setActiveBucketTab(newBucket === 'HOLDING' ? 'HOLDINGS' : 'WATCHLIST');
    } catch {
      setNotice({ type: 'error', text: isZh ? `添加 ${sym} 失败` : `Failed to add ${sym}` });
    }
  };

  const handleDelete = async (symbol: string) => {
    try {
      await deleteWatchlistApi(symbol);
      setItems((prev) => prev.filter((i) => i.symbol.toUpperCase() !== symbol.toUpperCase()));
      if (onWatchlistChange) onWatchlistChange();
    } catch {
      console.warn('Delete failed for', symbol);
    }
  };

  const handleAddOpportunity = async (opp: any) => {
    const sym = opp.symbol.toUpperCase().trim();
    try {
      await setStockBucketApi({
        symbol: sym,
        company_name: opp.company_name,
        bucket: 'WATCHLIST',
      });
      await loadWorkspaceData();
      if (onWatchlistChange) onWatchlistChange();
      setActiveBucketTab('WATCHLIST');
    } catch {
      console.warn('Failed to promote opportunity:', sym);
    }
  };

  return (
    <div className="space-y-6">
      {/* Masthead */}
      <div className="prism-card p-6">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b-2 border-border-ink">
          <div className="flex items-start gap-3">
            <div className="p-2.5 rounded-[4px] bg-warning-bg text-warning border border-warning-border shrink-0">
              <Briefcase className="w-5 h-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl md:text-2xl font-semibold text-content-primary font-editorial">
                  {t.watchlistTitle}
                </h1>
                <span className="prism-badge-neutral font-mono">
                  {isZh ? '三桶持仓台账' : '3-Bucket Ledger'}
                </span>
              </div>
              <p className="text-xs md:text-sm text-content-secondary font-editorial mt-1">
                {isZh
                  ? '全屏管理持仓盈亏、自选股距离买点进度、以及行内买卖提醒覆盖价，无需反复切换弹窗。'
                  : 'Full-width command ledger for active holdings P&L, watchlist distance-to-buy bars, and inline per-ticker price alert thresholds.'}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={onBackToResearch}
              className="px-3 py-1.5 rounded-[4px] bg-surface border border-border-subtle hover:border-border-ink text-xs font-medium text-content-secondary hover:text-content-primary flex items-center gap-1.5 cursor-pointer transition-colors"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>{isZh ? '返回投研主视图' : 'Back to Research'}</span>
            </button>
            <button
              type="button"
              onClick={handleSyncTargets}
              disabled={isSyncing}
              className="px-3 py-1.5 rounded-[4px] bg-surface-subtle hover:bg-surface-hover border border-border-subtle text-xs font-medium text-brand flex items-center gap-1.5 cursor-pointer transition-colors disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${isSyncing ? 'animate-spin' : ''}`} />
              <span>{isSyncing ? (isZh ? '同步中...' : 'Syncing...') : isZh ? '同步 95% 买入上限' : 'Sync 95% Ceilings'}</span>
            </button>
            <button
              type="button"
              onClick={onOpenValuationSettings}
              className="px-3 py-1.5 rounded-[4px] bg-surface border border-border-subtle hover:border-brand text-xs font-medium text-content-primary flex items-center gap-1.5 cursor-pointer transition-colors"
            >
              <Sliders className="w-3.5 h-3.5 text-brand" />
              <span className="font-mono">{valSettings.global_mos_pct}% MoS</span>
            </button>
            <button
              type="button"
              onClick={onOpenDiscord}
              className="px-3 py-1.5 rounded-[4px] bg-brand hover:bg-brand-hover text-white text-xs font-medium flex items-center gap-1.5 cursor-pointer transition-colors"
            >
              <Bell className="w-3.5 h-3.5" />
              <span>{t.discordButtonTitle}</span>
            </button>
          </div>
        </div>

        {/* 4-Card KPI Masthead */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-4">
          <div className="p-4 rounded bg-surface-subtle border border-border-subtle">
            <div className="flex items-center justify-between gap-1 text-xs text-content-muted font-medium">
              <span>{isZh ? '已追踪持仓总市值 (CAD)' : 'Tracked Portfolio Value (CAD)'}</span>
              <span className="font-mono text-content-muted">1 USD={fxRateCad.toFixed(3)} · {fxProvenance === 'FALLBACK_ESTIMATE' ? 'EST' : 'LIVE'}</span>
            </div>
            <div className="text-xl font-semibold font-mono text-content-primary mt-1">
              C${portfolioTotalValue.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div className={`text-xs font-mono mt-1 ${portfolioPnlDollar >= 0 ? 'text-positive' : 'text-negative'}`}>
              {portfolioPnlDollar >= 0 ? '+' : ''}C${portfolioPnlDollar.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ({portfolioPnlPct >= 0 ? '+' : ''}{portfolioPnlPct.toFixed(2)}%)
            </div>
          </div>

          <div className="p-4 rounded bg-surface-subtle border border-border-subtle">
            <div className="text-xs text-content-muted font-medium">
              {isZh ? '持仓风控保护盾' : 'Holdings Exit Guardrail'}
            </div>
            <div className="text-xl font-semibold font-mono text-content-primary mt-1">
              {holdings.length - holdingsAtRisk} / {holdings.length} {isZh ? '健康' : 'Safe'}
            </div>
            <div className={`text-xs mt-1 ${holdingsAtRisk > 0 ? 'text-brand font-semibold' : 'text-positive'}`}>
              {holdingsAtRisk > 0
                ? isZh
                  ? `${holdingsAtRisk} 只持仓接近或跌破证伪底线`
                  : `${holdingsAtRisk} near or below 200D floor`
                : isZh
                ? '全部持仓处于安全边际之上'
                : 'All holdings above exit floor'}
            </div>
          </div>

          <div className="p-4 rounded bg-surface-subtle border border-border-subtle">
            <div className="text-xs text-content-muted font-medium">
              {isZh ? '自选股右侧买点雷达' : 'Watchlist Right-Side Ready'}
            </div>
            <div className="text-xl font-semibold font-mono text-positive mt-1">
              {rightSideBuyReady} / {watchlist.length}
            </div>
            <div className="text-xs text-content-secondary mt-1">
              {isZh ? '满足价格 ≤ 买入线且处于右侧击球区' : 'At target price + Right-Side momentum'}
            </div>
          </div>

          <div className="p-4 rounded bg-surface-subtle border border-border-subtle">
            <div className="text-xs text-content-muted font-medium">
              {isZh ? '常规池深折扣挖掘' : 'Deep-Value Discoveries'}
            </div>
            <div className="text-xl font-semibold font-mono text-brand mt-1">
              {displayedOpps.length}
            </div>
            <div className="text-xs text-content-secondary mt-1">
              {isZh ? '当前折价 ≥10% 且未纳入自选股' : '≥10% below Buy Ceiling (Untracked)'}
            </div>
          </div>
        </div>
      </div>

      {/* Notice Banner */}
      {notice && (
        <div
          className={`p-3.5 rounded-[4px] border text-xs font-semibold flex items-center gap-2 ${
            notice.type === 'success' ? 'prism-badge-positive' : 'prism-badge-negative'
          }`}
        >
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{notice.text}</span>
        </div>
      )}

      {/* Single-Row Inline Quick-Track Bar */}
      <form onSubmit={handleAddSubmit} className="prism-card p-4">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center p-1 bg-surface-subtle border border-border-subtle rounded-[4px] text-xs font-semibold shrink-0">
            <button
              type="button"
              onClick={() => setNewBucket('WATCHLIST')}
              className={`px-2.5 py-1 rounded-[4px] cursor-pointer transition-colors ${
                newBucket === 'WATCHLIST' ? 'bg-warning-bg text-warning border border-warning-border' : 'text-content-muted'
              }`}
            >
              Watchlist
            </button>
            <button
              type="button"
              onClick={() => setNewBucket('HOLDING')}
              className={`px-2.5 py-1 rounded-[4px] cursor-pointer transition-colors ${
                newBucket === 'HOLDING' ? 'bg-brand text-white' : 'text-content-muted'
              }`}
            >
              Holding
            </button>
          </div>

          <input
            type="text"
            value={newSymbol}
            onChange={(e) => setNewSymbol(e.target.value)}
            placeholder={t.tickerPlaceholder || 'Ticker (e.g. NVDA)'}
            className="w-32 bg-surface border border-border-subtle focus:border-brand rounded-[4px] px-3 py-1.5 text-xs font-mono text-content-primary focus:outline-none"
          />
          <input
            type="text"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder={t.companyPlaceholder || 'Company Name (Optional)'}
            className="w-44 flex-1 min-w-[140px] bg-surface border border-border-subtle focus:border-brand rounded-[4px] px-3 py-1.5 text-xs text-content-primary focus:outline-none"
          />

          {newBucket === 'HOLDING' ? (
            <>
              <input
                type="number"
                step="0.01"
                min="0.01"
                value={newBuyPrice}
                onChange={(e) => setNewBuyPrice(e.target.value)}
                placeholder="Buy Price ($)"
                className="w-32 bg-surface border border-border-subtle focus:border-brand rounded-[4px] px-3 py-1.5 text-xs font-mono text-content-primary focus:outline-none"
              />
              <input
                type="number"
                step="any"
                min="0"
                value={newShares}
                onChange={(e) => setNewShares(e.target.value)}
                placeholder="Shares"
                className="w-28 bg-surface border border-border-subtle focus:border-brand rounded-[4px] px-3 py-1.5 text-xs font-mono text-content-primary focus:outline-none"
              />
            </>
          ) : (
            <>
              <input
                type="number"
                step="0.01"
                value={newTarget}
                onChange={(e) => setNewTarget(e.target.value)}
                placeholder="Target Buy ($)"
                className="w-32 bg-surface border border-border-subtle focus:border-brand rounded-[4px] px-3 py-1.5 text-xs font-mono text-content-primary focus:outline-none"
              />
              <input
                type="number"
                step="0.5"
                value={newAlloc}
                onChange={(e) => setNewAlloc(e.target.value)}
                placeholder="Alloc %"
                className="w-24 bg-surface border border-border-subtle focus:border-brand rounded-[4px] px-3 py-1.5 text-xs font-mono text-content-primary focus:outline-none"
              />
            </>
          )}

          <button
            type="submit"
            disabled={loading}
            className="px-4 py-1.5 bg-brand hover:bg-brand-hover text-white rounded-[4px] text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition-colors disabled:opacity-50"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>{newBucket === 'HOLDING' ? t.logHoldingTitle : t.addWatchlistBtn}</span>
          </button>
        </div>
      </form>

      {/* Main Bucket Switcher & Content Ledger */}
      <div className="prism-card p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b-2 border-border-ink pb-3">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setActiveBucketTab('HOLDINGS')}
              className={`px-3.5 py-1.5 rounded-[4px] text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition-colors ${
                activeBucketTab === 'HOLDINGS'
                  ? 'bg-brand text-white'
                  : 'bg-surface-subtle text-content-secondary hover:text-content-primary'
              }`}
            >
              <Briefcase className="w-3.5 h-3.5" />
              <span>{t.bucketHolding} ({holdings.length})</span>
            </button>
            <button
              type="button"
              onClick={() => setActiveBucketTab('LEDGER')}
              className={`px-3.5 py-1.5 rounded-[4px] text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition-colors ${
                activeBucketTab === 'LEDGER'
                  ? 'bg-brand text-white'
                  : 'bg-surface-subtle text-content-secondary hover:text-content-primary'
              }`}
            >
              <ShieldCheck className="w-3.5 h-3.5" />
              <span>{isZh ? 'TFSA 台账与风险预算' : 'Execution Ledger & CRA'}</span>
            </button>
            <button
              type="button"
              onClick={() => setActiveBucketTab('WATCHLIST')}
              className={`px-3.5 py-1.5 rounded-[4px] text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition-colors ${
                activeBucketTab === 'WATCHLIST'
                  ? 'bg-brand text-white'
                  : 'bg-surface-subtle text-content-secondary hover:text-content-primary'
              }`}
            >
              <Star className="w-3.5 h-3.5" />
              <span>{t.bucketWatchlist} ({watchlist.length})</span>
            </button>
            <button
              type="button"
              onClick={() => setActiveBucketTab('DISCOVERY')}
              className={`px-3.5 py-1.5 rounded-[4px] text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition-colors ${
                activeBucketTab === 'DISCOVERY'
                  ? 'bg-brand text-white'
                  : 'bg-surface-subtle text-content-secondary hover:text-content-primary'
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>{isZh ? `价值挖掘与预警日志 (${displayedOpps.length} / ${alertHistory.length})` : `Discoveries & Alert Log (${displayedOpps.length} / ${alertHistory.length})`}</span>
            </button>
          </div>

          <button
            type="button"
            onClick={handleScanAlertsNow}
            disabled={isScanningAlerts}
            className="px-3 py-1.5 rounded-[4px] bg-surface-subtle border border-border-subtle hover:border-brand text-xs font-medium text-content-primary flex items-center gap-1.5 cursor-pointer transition-colors"
          >
            <Bell className={`w-3.5 h-3.5 text-brand ${isScanningAlerts ? 'animate-spin' : ''}`} />
            <span>{isScanningAlerts ? t.checkingAlerts : t.checkAlertsNow}</span>
          </button>
        </div>

        {/* TAB 0: CLOSED-LOOP TFSA EXECUTION LEDGER & FAMILY RISK BUDGET */}
        {activeBucketTab === 'LEDGER' && (
          <Suspense fallback={<div className="p-6 text-center text-xs text-content-muted">Loading Execution Ledger...</div>}>
            <ExecutionLedgerPanel
              activeStrategy={activeStrategy}
              onSelectStock={onSelectStock}
            />
          </Suspense>
        )}

        {/* TAB A: ACTIVE HOLDINGS LEDGER */}
        {activeBucketTab === 'HOLDINGS' && (
          holdings.length === 0 ? (
            <div className="prism-surface-subtle p-8 text-center text-xs text-content-muted font-editorial">
              {isZh
                ? '暂无持仓记录。可在上方快捷录入真实持仓，或从自选股点击“买入建仓”。'
                : 'No active holdings recorded. Log a position above or click Buy In from your Watchlist.'}
            </div>
          ) : (
            <div className="space-y-4">
              {/* Compact Lazy Collapsible Holdings 5-Day Catalyst & Risk Strip */}
              <div className="rounded-[4px] border border-border-subtle bg-surface-subtle overflow-hidden">
                <button
                  type="button"
                  onClick={handleToggleCatalystStrip}
                  className="w-full px-3.5 py-2.5 flex items-center justify-between gap-2 text-xs font-medium text-content-primary hover:bg-surface-hover cursor-pointer transition-colors"
                >
                  <div className="flex items-center gap-2">
                    <Sparkles className="w-3.5 h-3.5 text-brand" />
                    <span>{isZh ? '持仓近 5 日催化与风险摘要 (按需加载)' : 'Holdings 5-Day Catalyst & Risk Strip'}</span>
                    <span className="prism-badge-neutral font-mono">{holdings.length} {isZh ? '只持仓' : 'Holdings'}</span>
                  </div>
                  <span className="font-mono text-content-muted">
                    {showCatalystStrip ? (isZh ? '收起 ▲' : 'Hide ▲') : (isZh ? '展开 ▼' : 'Expand ▼')}
                  </span>
                </button>
                {showCatalystStrip && (
                  <div className="px-3.5 py-3 border-t border-border-subtle bg-surface space-y-2.5 text-xs">
                    {loadingCatalysts ? (
                      <div className="flex items-center gap-2 text-content-muted font-mono">
                        <RefreshCw className="w-3.5 h-3.5 animate-spin text-brand" />
                        <span>{isZh ? '正在汇总持仓催化与新闻风险...' : 'Loading holdings catalysts & risks...'}</span>
                      </div>
                    ) : catalystData ? (
                      <div className="space-y-2">
                        {[...(catalystData.briefing?.risks || []), ...(catalystData.briefing?.opportunities || [])]
                          .slice(0, 4)
                          .map((adv, idx) => (
                            <div key={idx} className="flex flex-wrap items-center justify-between gap-2 py-1 border-b border-border-subtle last:border-b-0">
                              <div className="flex items-center gap-2">
                                <button
                                  type="button"
                                  onClick={() => onSelectStock(adv.symbol)}
                                  className="font-mono font-semibold text-brand hover:underline cursor-pointer"
                                >
                                  {adv.symbol}
                                </button>
                                <span className="text-content-secondary">{adv.headline}</span>
                              </div>
                              <span className={adv.category === 'RISK' ? 'prism-badge-brand font-mono' : 'prism-badge-positive font-mono'}>
                                {adv.category}
                              </span>
                            </div>
                          ))}
                        {(catalystData.news_feed || []).slice(0, 3).map((item, idx) => (
                          <div key={idx} className="flex items-start justify-between gap-2 text-xs text-content-secondary">
                            <span className="font-editorial">• {item.title}</span>
                            <span className="font-mono text-content-muted shrink-0">{item.symbol || item.source}</span>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-content-muted">{isZh ? '暂无最新持仓催化摘要。' : 'No recent catalysts found for active holdings.'}</p>
                    )}
                  </div>
                )}
              </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b-2 border-border-ink text-content-muted uppercase tracking-wider">
                    <th className="py-2.5 px-3 font-semibold">Ticker</th>
                    <th className="py-2.5 px-3 font-semibold">Shares &amp; Avg Cost</th>
                    <th className="py-2.5 px-3 font-semibold">Live Price &amp; Weight</th>
                    <th className="py-2.5 px-3 font-semibold">Unrealized P&amp;L</th>
                    <th className="py-2.5 px-3 font-semibold">Exit Floor (200D)</th>
                    <th className="py-2.5 px-3 font-semibold">Profit Alert ($)</th>
                    <th className="py-2.5 px-3 font-semibold text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle">
                  {holdings.map((item) => {
                    const sym = item.symbol.toUpperCase().trim();
                    const stockValue = item.total_value ?? (item.shares_held || 0) * (item.current_price || item.buy_in_price || 0);
                    const stockCost = item.total_cost ?? (item.shares_held || 0) * (item.buy_in_price || 0);
                    const pnlDollar = item.unrealized_pnl_dollar ?? stockValue - stockCost;
                    const pnlPct = item.unrealized_pnl_pct ?? (stockCost > 0 ? ((stockValue - stockCost) / stockCost) * 100 : 0);
                    const weightPct = portfolioTotalValue > 0 ? (stockValue / portfolioTotalValue) * 100 : 0;
                    const draft = overrideDrafts[sym] || { target_buy: '', target_sell: '' };

                    return (
                      <tr key={sym} className="hover:bg-surface-subtle transition-colors">
                        <td className="py-3 px-3">
                          <button
                            type="button"
                            onClick={() => onSelectStock(sym)}
                            className="font-mono font-semibold text-sm text-content-primary hover:text-brand cursor-pointer block"
                          >
                            ${sym}
                          </button>
                          <span className="text-xs text-content-muted truncate max-w-[160px] block">
                            {item.company_name}
                          </span>
                        </td>
                        <td className="py-3 px-3 font-mono">
                          <div className="font-semibold text-content-primary">{item.shares_held ?? '--'} sh</div>
                          <div className="text-content-muted">Avg ${item.buy_in_price?.toFixed(2) ?? '--'}</div>
                        </td>
                        <td className="py-3 px-3 font-mono">
                          <div className="font-semibold text-content-primary">${item.current_price?.toFixed(2) ?? '--'}</div>
                          <div className="text-content-muted">{weightPct.toFixed(1)}% wt (${stockValue.toLocaleString(undefined, { maximumFractionDigits: 0 })})</div>
                        </td>
                        <td className="py-3 px-3 font-mono">
                          <div className={`font-semibold ${pnlDollar >= 0 ? 'text-positive' : 'text-negative'}`}>
                            {pnlDollar >= 0 ? '+' : ''}${pnlDollar.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                          </div>
                          <div className={pnlPct >= 0 ? 'text-positive' : 'text-negative'}>
                            {pnlPct >= 0 ? '+' : ''}{pnlPct.toFixed(2)}%
                          </div>
                        </td>
                        <td className="py-3 px-3 font-mono">
                          <span className="inline-flex items-center gap-1 text-content-secondary">
                            <ShieldAlert className="w-3.5 h-3.5 text-brand shrink-0" />
                            ${item.falsification_floor?.toFixed(2) ?? '--'}
                          </span>
                        </td>
                        <td className="py-3 px-3">
                          <div className="flex items-center gap-1.5">
                            <input
                              type="number"
                              step="0.01"
                              placeholder="Auto"
                              value={draft.target_sell}
                              onChange={(e) => updateDraftField(sym, 'target_sell', e.target.value)}
                              className="w-24 bg-surface border border-border-subtle focus:border-brand rounded-[4px] px-2 py-1 text-xs font-mono text-content-primary focus:outline-none"
                            />
                            <button
                              type="button"
                              onClick={() => handleSaveInlineOverride(item)}
                              title="Save inline alert price"
                              className="p-1.5 rounded-[4px] bg-surface-subtle border border-border-subtle hover:border-positive text-positive cursor-pointer transition-colors"
                            >
                              {savedSymbolFeedback === sym ? <Check className="w-3.5 h-3.5" /> : <CheckCircle2 className="w-3.5 h-3.5" />}
                            </button>
                          </div>
                        </td>
                        <td className="py-3 px-3 text-right">
                          <div className="flex items-center justify-end gap-1.5">
                            <button
                              type="button"
                              onClick={() => onOpenSizing(sym)}
                              className="px-2 py-1 rounded-[4px] bg-surface-subtle border border-border-subtle hover:border-brand text-content-primary text-xs font-medium cursor-pointer transition-colors"
                              title="Size Trade"
                            >
                              <Calculator className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setActiveModalItem(item);
                                setIsBuyInModalOpen(true);
                              }}
                              className="px-2.5 py-1 rounded-[4px] bg-brand-bg hover:bg-brand text-brand hover:text-white text-xs font-semibold cursor-pointer transition-colors"
                            >
                              {t.buyInBtn}
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setActiveModalItem(item);
                                setIsSellOffModalOpen(true);
                              }}
                              className="px-2.5 py-1 rounded-[4px] bg-negative-bg hover:bg-negative text-negative hover:text-white text-xs font-semibold cursor-pointer transition-colors"
                            >
                              {t.sellOffBtn}
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                const ok = window.confirm(
                                  isZh
                                    ? `确认直接删除误录的持仓 ${sym}？（此操作不记为卖出流水，如已误录执行账本请同步删除对应台账）`
                                    : `Remove mistakenly logged holding ${sym}? (Does not log a sell; also remove any matching entry in Execution Ledger if needed.)`
                                );
                                if (ok) void handleDelete(sym);
                              }}
                              aria-label={`Remove holding ${sym}`}
                              title={isZh ? `删除误录持仓 ${sym}` : `Remove holding ${sym}`}
                              className="p-1.5 text-content-muted hover:text-brand rounded-[4px] border border-transparent hover:border-brand cursor-pointer transition-colors"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            </div>
          )
        )}

        {/* TAB B: WATCHLIST & INLINE PRICE ALERTS TABLE */}
        {activeBucketTab === 'WATCHLIST' && (
          watchlist.length === 0 ? (
            <div className="prism-surface-subtle p-8 text-center text-xs text-content-muted font-editorial">
              {isZh
                ? '暂无自选股。可在全站任意标的旁点击关注星标，或使用上方快捷栏添加。'
                : 'No stocks in watchlist yet. Star candidates anywhere or add a ticker above.'}
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b-2 border-border-ink text-content-muted uppercase tracking-wider">
                    <th className="py-2.5 px-3 font-semibold">Ticker</th>
                    <th className="py-2.5 px-3 font-semibold">Live vs DCF</th>
                    <th className="py-2.5 px-3 font-semibold">Distance to Buy Zone</th>
                    <th className="py-2.5 px-3 font-semibold">Batting Zone</th>
                    <th className="py-2.5 px-3 font-semibold">Target Buy ($)</th>
                    <th className="py-2.5 px-3 font-semibold">Target Sell ($)</th>
                    <th className="py-2.5 px-3 font-semibold text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle">
                  {watchlist.map((item) => {
                    const sym = item.symbol.toUpperCase().trim();
                    const draft = overrideDrafts[sym] || { target_buy: '', target_sell: '' };
                    const targetBuy = parseFloat(draft.target_buy) || item.target_buy_price || 0;
                    const curr = item.current_price || 0;
                    const gapPct = curr > 0 && targetBuy > 0 ? ((curr - targetBuy) / targetBuy) * 100 : null;
                    const inZone = gapPct !== null && gapPct <= 0;
                    const barPct =
                      gapPct === null
                        ? 0
                        : inZone
                        ? 100
                        : Math.max(8, Math.min(95, 100 - gapPct * 2.5));

                    return (
                      <tr key={sym} className="hover:bg-surface-subtle transition-colors">
                        <td className="py-3 px-3">
                          <button
                            type="button"
                            onClick={() => onSelectStock(sym)}
                            className="font-mono font-semibold text-sm text-content-primary hover:text-brand cursor-pointer block"
                          >
                            ${sym}
                          </button>
                          <span className="text-xs text-content-muted truncate max-w-[160px] block">
                            {item.company_name}
                          </span>
                        </td>
                        <td className="py-3 px-3 font-mono">
                          <div className="font-semibold text-content-primary">${curr ? curr.toFixed(2) : '--'}</div>
                          <div className="text-content-muted">
                            DCF: ${item.dcf_fair_value ? item.dcf_fair_value.toFixed(2) : '--'}
                          </div>
                        </td>
                        <td className="py-3 px-3 min-w-[170px]">
                          {gapPct !== null ? (
                            <div className="space-y-1">
                              <div className="flex items-center justify-between font-mono text-xs">
                                <span className={inZone ? 'text-positive font-semibold' : 'text-content-secondary'}>
                                  {inZone ? (isZh ? '已进买入区' : 'IN BUY ZONE') : `+${gapPct.toFixed(1)}% above`}
                                </span>
                                <span className="text-content-muted">${targetBuy.toFixed(2)}</span>
                              </div>
                              <div className="h-1.5 w-full bg-surface-subtle border border-border-subtle rounded-full overflow-hidden">
                                <div
                                  className={`h-full rounded-full ${inZone ? 'bg-positive' : 'bg-warning'}`}
                                  style={{ width: `${barPct}%` }}
                                />
                              </div>
                            </div>
                          ) : (
                            <span className="text-content-muted font-mono">--</span>
                          )}
                        </td>
                        <td className="py-3 px-3">
                          {item.batting_zone === 'RIGHT_SIDE' ? (
                            <span className="prism-badge-positive">{isZh ? '🎯 右侧击球区' : '🎯 Right Side'}</span>
                          ) : (
                            <span className="prism-badge-neutral">{isZh ? '等待右侧确认' : 'Awaiting Right-Side'}</span>
                          )}
                        </td>
                        <td className="py-3 px-3">
                          <input
                            type="number"
                            step="0.01"
                            placeholder="Dynamic"
                            value={draft.target_buy}
                            onChange={(e) => updateDraftField(sym, 'target_buy', e.target.value)}
                            className="w-24 bg-surface border border-border-subtle focus:border-brand rounded-[4px] px-2 py-1 text-xs font-mono text-content-primary focus:outline-none"
                          />
                        </td>
                        <td className="py-3 px-3">
                          <div className="flex items-center gap-1.5">
                            <input
                              type="number"
                              step="0.01"
                              placeholder="Dynamic"
                              value={draft.target_sell}
                              onChange={(e) => updateDraftField(sym, 'target_sell', e.target.value)}
                              className="w-24 bg-surface border border-border-subtle focus:border-brand rounded-[4px] px-2 py-1 text-xs font-mono text-content-primary focus:outline-none"
                            />
                            <button
                              type="button"
                              onClick={() => handleSaveInlineOverride(item)}
                              title="Save inline thresholds"
                              className="p-1.5 rounded-[4px] bg-surface-subtle border border-border-subtle hover:border-positive text-positive cursor-pointer transition-colors"
                            >
                              {savedSymbolFeedback === sym ? <Check className="w-3.5 h-3.5" /> : <CheckCircle2 className="w-3.5 h-3.5" />}
                            </button>
                          </div>
                        </td>
                        <td className="py-3 px-3 text-right">
                          <div className="flex items-center justify-end gap-1.5">
                            <button
                              type="button"
                              onClick={() => onOpenSizing(sym)}
                              className="px-2.5 py-1 rounded-[4px] bg-surface-subtle border border-border-subtle hover:border-brand text-content-primary text-xs font-medium flex items-center gap-1 cursor-pointer transition-colors"
                            >
                              <Calculator className="w-3.5 h-3.5 text-positive" />
                              <span>{isZh ? '算仓位' : 'Size'}</span>
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setActiveModalItem(item);
                                setIsBuyInModalOpen(true);
                              }}
                              className="px-2.5 py-1 rounded-[4px] bg-brand-bg hover:bg-brand text-brand hover:text-white text-xs font-semibold cursor-pointer transition-colors"
                            >
                              {t.buyInBtn}
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDelete(sym)}
                              aria-label={`Remove ${sym}`}
                              className="p-1.5 text-content-muted hover:text-negative rounded-[4px] cursor-pointer transition-colors"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )
        )}

        {/* TAB C: DEEP-VALUE DISCOVERIES + TRIGGERED ALERT LOG */}
        {activeBucketTab === 'DISCOVERY' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-7 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-content-primary font-editorial">
                  {isZh ? '深度折价精选发现 (P ≤ 90% 买入上限)' : 'Deep-Value Candidates (P ≤ 90% Buy Ceiling)'}
                </h3>
                <span className="prism-badge-positive font-mono">10%+ Discount</span>
              </div>

              {isFetchingOpps ? (
                <div className="prism-surface-subtle p-6 text-center text-xs text-content-muted flex items-center justify-center gap-2">
                  <RefreshCw className="w-4 h-4 animate-spin text-brand" />
                  <span>Scanning North American universe...</span>
                </div>
              ) : displayedOpps.length === 0 ? (
                <div className="prism-surface-subtle p-6 text-center text-xs text-content-muted font-editorial">
                  {isZh ? '所有高折价标的均已加入自选或持仓，或当前暂无新增折价候选。' : 'All discovered deep-value candidates are already tracked.'}
                </div>
              ) : (
                <div className="space-y-2.5">
                  {displayedOpps.map((opp) => (
                    <div
                      key={opp.symbol}
                      className="p-3.5 rounded-[6px] border border-border-subtle bg-surface hover:border-brand transition-colors flex flex-wrap items-center justify-between gap-3"
                    >
                      <div className="cursor-pointer" onClick={() => onSelectStock(opp.symbol)}>
                        <div className="flex items-center gap-2">
                          <span className="font-mono font-semibold text-sm text-content-primary hover:text-brand">
                            ${opp.symbol}
                          </span>
                          <span className="prism-badge-positive font-mono">-{opp.upside_discount_pct}% below ceiling</span>
                        </div>
                        <div className="text-xs text-content-muted mt-0.5">
                          {opp.company_name} · <span className="font-mono">Price ${opp.current_price} / Max ${opp.ideal_buy_range_max}</span>
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => onOpenSizing(opp.symbol)}
                          className="px-2.5 py-1 rounded-[4px] bg-surface-subtle border border-border-subtle hover:border-brand text-xs font-medium cursor-pointer"
                        >
                          {isZh ? '算仓位' : 'Size'}
                        </button>
                        <button
                          type="button"
                          onClick={() => handleAddOpportunity(opp)}
                          className="px-2.5 py-1 rounded-[4px] bg-warning-bg text-warning border border-warning-border hover:bg-warning hover:text-white text-xs font-semibold cursor-pointer transition-colors"
                        >
                          + Watchlist
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="lg:col-span-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-content-primary font-editorial">
                  {isZh ? '最近触发的价格与风控警报' : 'Recent Triggered Price Alerts'}
                </h3>
                {alertHistory.length > 0 && (
                  <button
                    type="button"
                    onClick={async () => {
                      await clearAllAlertHistoryApi();
                      setAlertHistory([]);
                    }}
                    className="text-xs text-negative hover:underline cursor-pointer"
                  >
                    {t.clearAllNotifications}
                  </button>
                )}
              </div>

              {alertHistory.length === 0 ? (
                <div className="prism-surface-subtle p-6 text-center text-xs text-content-muted font-editorial">
                  {t.noNotificationsDesc}
                </div>
              ) : (
                <div className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
                  {alertHistory.map((al) => (
                    <div key={al.id} className="p-3 rounded-[6px] bg-surface-subtle border border-border-subtle space-y-1.5 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <button
                          type="button"
                          onClick={() => onSelectStock(al.symbol)}
                          className="font-mono font-semibold text-content-primary hover:text-brand cursor-pointer"
                        >
                          ${al.symbol} · {al.status}
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            await deleteAlertHistoryItemApi(al.id);
                            setAlertHistory((prev) => prev.filter((x) => x.id !== al.id));
                          }}
                          className="text-content-muted hover:text-negative cursor-pointer"
                          aria-label="Delete alert log"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                      <p className="text-content-secondary font-editorial leading-relaxed">{al.message}</p>
                      <div className="font-mono text-content-muted flex items-center justify-between">
                        <span>Price ${al.current_price} / Target ${al.target_buy_price}</span>
                        <span>{al.triggered_at ? new Date(al.triggered_at).toLocaleDateString() : ''}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Action Modals (lazy-loaded only when opened) */}
      {activeModalItem && (
        <Suspense fallback={null}>
          {isBuyInModalOpen && (
            <BuyInHoldingModal
              isOpen={isBuyInModalOpen}
              onClose={() => setIsBuyInModalOpen(false)}
              symbol={activeModalItem.symbol}
              companyName={activeModalItem.company_name}
              currentPrice={activeModalItem.current_price || activeModalItem.target_buy_price || 0}
              existingShares={activeModalItem.bucket === 'HOLDING' ? activeModalItem.shares_held : undefined}
              existingBuyInPrice={activeModalItem.bucket === 'HOLDING' ? activeModalItem.buy_in_price : undefined}
              onSuccess={() => {
                loadWorkspaceData();
                setActiveBucketTab('HOLDINGS');
                if (onWatchlistChange) onWatchlistChange();
              }}
            />
          )}

          {isSellOffModalOpen && (
            <SellOffHoldingModal
              isOpen={isSellOffModalOpen}
              onClose={() => setIsSellOffModalOpen(false)}
              symbol={activeModalItem.symbol}
              companyName={activeModalItem.company_name}
              buyInPrice={activeModalItem.buy_in_price}
              buyInDate={activeModalItem.buy_in_date}
              currentPrice={activeModalItem.current_price || 0}
              onSuccess={() => {
                loadWorkspaceData();
                if (onWatchlistChange) onWatchlistChange();
              }}
            />
          )}
        </Suspense>
      )}
    </div>
  );
};
