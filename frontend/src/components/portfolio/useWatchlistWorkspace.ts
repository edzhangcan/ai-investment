import { useState, useEffect, useMemo, useCallback, useRef } from 'react';
import { useLanguage } from '../../context/LanguageContext';
import {
  fetchWatchlistApi,
  deleteWatchlistApi,
  syncWatchlistTargetsApi,
  setStockBucketApi,
  refreshRecommendationsApi,
  fetchValuationAlertSettings,
  saveValuationAlertSettings,
  fetchAlertHistoryApi,
  triggerPriceAlertCheckApi,
  fetchPortfolioNewsAnalysis,
  fetchLiveFxRateApi,
  validateWatchlistSymbolApi,
} from '../../api/client';
import {
  StockTrackingItem,
  StockBucket,
  ValuationAlertSettings,
  PriceAlertHistoryItem,
  PortfolioNewsAnalysisResponse,
} from '../../types';
import { useVisibilityPolling } from '../../hooks/useVisibilityPolling';

export function useWatchlistWorkspace(onWatchlistChange?: () => void) {
  const { language, t } = useLanguage();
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


  return {
    isZh,
    activeBucketTab,
    setActiveBucketTab,
    items,
    displayedOpps,
    alertHistory,
    setAlertHistory,
    valSettings,
    overrideDrafts,
    updateDraftField,
    savedSymbolFeedback,
    loading,
    isFetchingOpps,
    isSyncing,
    isScanningAlerts,
    fxRateCad,
    fxProvenance,
    showCatalystStrip,
    loadingCatalysts,
    catalystData,
    notice,
    newBucket,
    setNewBucket,
    newSymbol,
    setNewSymbol,
    newName,
    setNewName,
    newTarget,
    setNewTarget,
    newBuyPrice,
    setNewBuyPrice,
    newAlloc,
    setNewAlloc,
    newShares,
    setNewShares,
    activeModalItem,
    setActiveModalItem,
    isBuyInModalOpen,
    setIsBuyInModalOpen,
    isSellOffModalOpen,
    setIsSellOffModalOpen,
    holdings,
    watchlist,
    portfolioTotalValue,
    portfolioPnlDollar,
    portfolioPnlPct,
    holdingsAtRisk,
    rightSideBuyReady,
    loadWorkspaceData,
    handleSaveInlineOverride,
    handleToggleCatalystStrip,
    handleAddSubmit,
    handleDelete,
    handleSyncTargets,
    handleScanAlertsNow,
    handleAddOpportunity,
  };
}
