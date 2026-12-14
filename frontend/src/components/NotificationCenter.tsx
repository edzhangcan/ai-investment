import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { Bell, X, RefreshCw, Trash2, CheckCircle2, Plus, ChevronDown, ChevronUp } from 'lucide-react';
import {
  fetchAlertHistoryApi,
  deleteAlertHistoryItemApi,
  clearAllAlertHistoryApi,
  triggerPriceAlertCheckApi,
  setStockBucketApi,
} from '../api/client';
import { useLanguage } from '../context/LanguageContext';

export interface AlertNotificationItem {
  id: number;
  symbol: string;
  company_name: string;
  current_price: number;
  target_buy_price: number;
  status?: string;
  message?: string;
  triggered_at?: string;
  notification_channel?: string;
}

type AlertCategory = 'BUY' | 'EXIT' | 'DISCOVERY' | 'PREMARKET';

interface CompactAlertBadgeConfig {
  tagText: string;
  badgeClass: string;
  comparator: string;
  category: AlertCategory;
  isDiscovery?: boolean;
}

const getAlertConfig = (status: string | undefined, language: string): CompactAlertBadgeConfig => {
  const isZh = language === 'zh';
  switch (status) {
    case 'REGULAR_DISCOVERY_TRIGGERED':
      return {
        tagText: isZh ? '折价' : 'VALUE',
        badgeClass: 'prism-badge-positive',
        comparator: '≤',
        category: 'DISCOVERY',
        isDiscovery: true,
      };
    case 'FALSIFICATION_TRIGGERED':
      return {
        tagText: isZh ? '破位' : 'EXIT',
        badgeClass: 'prism-badge-negative',
        comparator: '<',
        category: 'EXIT',
      };
    case 'STOP_LOSS_TRIGGERED':
      return {
        tagText: isZh ? '止损' : 'STOP',
        badgeClass: 'prism-badge-warning',
        comparator: '<',
        category: 'EXIT',
      };
    case 'PREMARKET_BRIEFING':
      return {
        tagText: isZh ? '盘前' : 'PRE-MKT',
        badgeClass: 'prism-badge-warning',
        comparator: '≥',
        category: 'PREMARKET',
      };
    case 'SELL_TRIGGERED':
      return {
        tagText: isZh ? '止盈' : 'PROFIT',
        badgeClass: 'prism-badge-positive',
        comparator: '≥',
        category: 'EXIT',
      };
    case 'BUY_TRIGGERED':
    case 'TRIGGERED':
    default:
      return {
        tagText: isZh ? '买入' : 'BUY',
        badgeClass: 'prism-badge-brand',
        comparator: '≤',
        category: 'BUY',
      };
  }
};

interface NotificationCenterProps {
  onSelectTicker: (symbol: string) => void;
  onOpenPreMarket?: () => void;
  onWatchlistChange?: () => void;
}

/**
 * Compact, Tall Editorial Notification Ledger (`PL-739.2`).
 * Extends vertical height up to min(72vh, 640px) with clickable ~60px 2-line ledger rows
 * and instant category filters so 9–10 notifications are scannable without scrolling.
 */
export const NotificationCenter: React.FC<NotificationCenterProps> = ({ onSelectTicker, onOpenPreMarket, onWatchlistChange }) => {
  const { t, language } = useLanguage();
  const isZh = language === 'zh';

  const [isOpen, setIsOpen] = useState(false);
  const [alerts, setAlerts] = useState<AlertNotificationItem[]>([]);
  const [filterType, setFilterType] = useState<'ALL' | AlertCategory>('ALL');
  const [expandedIds, setExpandedIds] = useState<Set<number>>(new Set());
  const [isChecking, setIsChecking] = useState(false);
  const [isClearing, setIsClearing] = useState(false);
  const [addingSymbols, setAddingSymbols] = useState<string[]>([]);
  const [addedSymbols, setAddedSymbols] = useState<string[]>([]);

  const containerRef = useRef<HTMLDivElement>(null);

  const loadAlerts = useCallback(async () => {
    try {
      const data = await fetchAlertHistoryApi();
      if (Array.isArray(data)) {
        setAlerts(data);
      }
    } catch {
      // Background poll fails gracefully
    }
  }, []);

  useEffect(() => {
    loadAlerts();
    const interval = setInterval(() => {
      if (document.visibilityState === 'visible') {
        loadAlerts();
      }
    }, 20000);
    const onVis = () => {
      if (document.visibilityState === 'visible') {
        loadAlerts();
      }
    };
    document.addEventListener('visibilitychange', onVis);
    return () => {
      clearInterval(interval);
      document.removeEventListener('visibilitychange', onVis);
    };
  }, [loadAlerts]);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setIsOpen(false);
    };
    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
      document.addEventListener('keydown', handleKeyDown);
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen]);

  const handleCheckNow = async () => {
    setIsChecking(true);
    try {
      await triggerPriceAlertCheckApi();
      await loadAlerts();
    } catch (e) {
      console.warn('Failed to trigger alert check:', e);
    } finally {
      setIsChecking(false);
    }
  };

  const handleClearAll = async () => {
    setIsClearing(true);
    try {
      await clearAllAlertHistoryApi();
      setAlerts([]);
    } catch (e) {
      console.warn('Failed to clear alerts:', e);
    } finally {
      setIsClearing(false);
    }
  };

  const handleDeleteItem = async (e: React.MouseEvent, alertId: number) => {
    e.stopPropagation();
    try {
      await deleteAlertHistoryItemApi(alertId);
      setAlerts((prev) => prev.filter((item) => item.id !== alertId));
    } catch (e) {
      console.warn('Failed to delete alert item:', e);
    }
  };

  const handleToggleExpand = (e: React.MouseEvent, alertId: number) => {
    e.stopPropagation();
    setExpandedIds((prev) => {
      const next = new Set(prev);
      if (next.has(alertId)) next.delete(alertId);
      else next.add(alertId);
      return next;
    });
  };

  const handleAddToWatchlist = async (e: React.MouseEvent, symbol: string, alertId?: number) => {
    e.stopPropagation();
    if (addingSymbols.includes(symbol) || addedSymbols.includes(symbol)) return;
    setAddingSymbols((prev) => [...prev, symbol]);
    try {
      await setStockBucketApi({ symbol, bucket: 'WATCHLIST' });
      setAddedSymbols((prev) => [...prev, symbol]);
      if (onWatchlistChange) onWatchlistChange();
      if (alertId) {
        setTimeout(async () => {
          try {
            await deleteAlertHistoryItemApi(alertId);
            setAlerts((prev) => prev.filter((item) => item.id !== alertId));
          } catch {
            // best-effort cleanup
          }
        }, 1200);
      }
    } catch (err) {
      console.warn('Failed to add to watchlist:', err);
    } finally {
      setAddingSymbols((prev) => prev.filter((s) => s !== symbol));
    }
  };

  const handleRowAction = (alert: AlertNotificationItem) => {
    setIsOpen(false);
    if (alert.status === 'PREMARKET_BRIEFING' && onOpenPreMarket) {
      onOpenPreMarket();
      return;
    }
    onSelectTicker(alert.symbol);
  };

  const formatTimestamp = (dateStr?: string) => {
    if (!dateStr) return '';
    try {
      const d = new Date(dateStr);
      return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    } catch {
      return '';
    }
  };

  const categoryCounts = useMemo(() => {
    const counts: Record<AlertCategory, number> = { BUY: 0, EXIT: 0, DISCOVERY: 0, PREMARKET: 0 };
    alerts.forEach((al) => {
      counts[getAlertConfig(al.status, language).category] += 1;
    });
    return counts;
  }, [alerts, language]);

  const filteredAlerts = useMemo(() => {
    if (filterType === 'ALL') return alerts;
    return alerts.filter((al) => getAlertConfig(al.status, language).category === filterType);
  }, [alerts, filterType, language]);

  const unreadCount = alerts.length;

  return (
    <div className="relative inline-block" ref={containerRef}>
      {/* Crisp Bell Icon Trigger Button (Paper & Vermilion v2.0) */}
      <button
        type="button"
        onClick={() => setIsOpen((prev) => !prev)}
        aria-label={t.notificationCenterAria}
        aria-expanded={isOpen}
        className={`relative h-9 w-9 rounded-[4px] border transition-colors cursor-pointer flex items-center justify-center ${
          isOpen
            ? 'bg-brand-bg border-brand text-brand'
            : unreadCount > 0
            ? 'bg-brand-bg/50 border-brand-border text-brand hover:bg-brand-bg'
            : 'bg-surface hover:bg-surface-subtle border-border-subtle text-content-secondary hover:text-content-primary'
        }`}
        title={t.notificationCenterTitle}
      >
        <Bell className="w-4 h-4" />
        {unreadCount > 0 && (
          <span className="absolute -top-1.5 -right-1.5 min-w-[18px] h-[18px] px-1 bg-brand text-white text-xs font-mono font-semibold rounded-[4px] flex items-center justify-center leading-none">
            {unreadCount > 99 ? '99+' : unreadCount}
          </span>
        )}
      </button>

      {/* Tall, High-Density Ledger Popover */}
      {isOpen && (
        <div className="absolute right-0 top-full mt-2 w-[calc(100vw-2rem)] sm:w-[420px] md:w-[480px] prism-modal-content z-50 overflow-hidden">
          {/* Compact Masthead Bar */}
          <div className="px-3.5 py-2.5 border-b-2 border-border-ink flex items-center justify-between gap-2 bg-surface-subtle">
            <div className="flex items-center gap-2 min-w-0">
              <Bell className="w-4 h-4 text-brand shrink-0" />
              <h3 className="text-xs font-semibold text-content-primary truncate">
                {t.notificationCenterTitle}
              </h3>
              {unreadCount > 0 && (
                <span className="prism-badge-brand font-mono">{unreadCount}</span>
              )}
            </div>

            <div className="flex items-center gap-1 shrink-0">
              <button
                type="button"
                onClick={handleCheckNow}
                disabled={isChecking}
                aria-label={t.checkAlertsNow}
                title={t.checkAlertsNow}
                className="p-1.5 text-content-muted hover:text-brand hover:bg-surface rounded-[4px] transition-colors cursor-pointer disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${isChecking ? 'animate-spin text-brand' : ''}`} />
              </button>

              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={handleClearAll}
                  disabled={isClearing}
                  className="px-2 py-1 text-xs font-semibold text-negative hover:bg-negative-bg rounded-[4px] transition-colors flex items-center gap-1 cursor-pointer disabled:opacity-50"
                  title={t.clearAllNotifications}
                >
                  <Trash2 className="w-3 h-3" />
                  <span>{t.clearAllNotifications}</span>
                </button>
              )}
            </div>
          </div>

          {/* Inline Category Filter Strip */}
          {unreadCount > 0 && (
            <div className="px-3.5 py-1.5 bg-surface border-b border-border-subtle flex items-center gap-1.5 text-xs overflow-x-auto">
              {(
                [
                  { id: 'ALL' as const, label: isZh ? `全部 (${unreadCount})` : `All (${unreadCount})` },
                  { id: 'BUY' as const, label: isZh ? `买入 (${categoryCounts.BUY})` : `Buy (${categoryCounts.BUY})` },
                  { id: 'EXIT' as const, label: isZh ? `风控 (${categoryCounts.EXIT})` : `Exit (${categoryCounts.EXIT})` },
                  { id: 'PREMARKET' as const, label: isZh ? `盘前 (${categoryCounts.PREMARKET})` : `Pre-Market (${categoryCounts.PREMARKET})` },
                  {
                    id: 'DISCOVERY' as const,
                    label: isZh ? `发现 (${categoryCounts.DISCOVERY})` : `Value (${categoryCounts.DISCOVERY})`,
                  },
                ]
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setFilterType(tab.id)}
                  className={`px-2 py-0.5 rounded-[4px] font-mono transition-colors cursor-pointer whitespace-nowrap ${
                    filterType === tab.id
                      ? 'bg-brand text-white font-semibold'
                      : 'bg-surface-subtle text-content-secondary hover:text-content-primary'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          )}

          {/* Scrollable Extended Ledger Feed */}
          <div className="max-h-[min(72vh,640px)] overflow-y-auto overscroll-contain divide-y divide-border-subtle">
            {filteredAlerts.length === 0 ? (
              <div className="p-8 text-center flex flex-col items-center justify-center gap-2 text-content-muted">
                <div className="p-2.5 rounded-[4px] bg-surface-subtle border border-border-subtle">
                  <CheckCircle2 className="w-5 h-5 text-positive" />
                </div>
                <h4 className="text-xs font-semibold text-content-primary mt-1">
                  {unreadCount === 0 ? t.noNotificationsTitle : isZh ? '该分类暂无通知' : 'No alerts in this filter'}
                </h4>
                <p className="text-xs text-content-secondary max-w-[280px] leading-relaxed font-editorial">
                  {t.noNotificationsDesc}
                </p>
                <button
                  type="button"
                  onClick={handleCheckNow}
                  disabled={isChecking}
                  className="mt-2 px-3 py-1.5 bg-surface-subtle hover:bg-surface border border-border-subtle text-content-primary rounded-[4px] text-xs font-semibold transition-colors flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  <RefreshCw className={`w-3 h-3 ${isChecking ? 'animate-spin text-brand' : ''}`} />
                  <span>{isChecking ? t.checkingAlerts : t.checkAlertsNow}</span>
                </button>
              </div>
            ) : (
              filteredAlerts.map((alert) => {
                const config = getAlertConfig(alert.status, language);
                const isExpanded = expandedIds.has(alert.id);

                return (
                  <div
                    key={alert.id}
                    role="button"
                    tabIndex={0}
                    onClick={() => handleRowAction(alert)}
                    onKeyDown={(e) => e.key === 'Enter' && handleRowAction(alert)}
                    className="px-3.5 py-2 hover:bg-surface-subtle transition-colors cursor-pointer group"
                    title={isZh ? `点击查看 $${alert.symbol} 深度研报` : `Click to open $${alert.symbol} Deep-Dive`}
                  >
                    {/* Line 1: Tag + Symbol + Company | Price comparator Target */}
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-1.5 min-w-0">
                        <span className={`px-1.5 py-0.5 text-xs font-mono leading-none shrink-0 ${config.badgeClass}`}>
                          {config.tagText}
                        </span>
                        <span className="text-xs font-semibold font-mono text-content-primary group-hover:text-brand shrink-0">
                          ${alert.symbol}
                        </span>
                        <span className="text-xs text-content-muted truncate">
                          {alert.company_name}
                        </span>
                      </div>

                      <div className="flex items-center gap-1 font-mono text-xs shrink-0">
                        <span className="font-semibold text-content-primary">
                          ${Number(alert.current_price).toFixed(2)}
                        </span>
                        <span className="text-content-muted">{config.comparator}</span>
                        <span className="font-medium text-content-secondary">
                          ${Number(alert.target_buy_price).toFixed(2)}
                        </span>
                      </div>
                    </div>

                    {/* Line 2: 1-line Expandable Summary + Time + Inline Quick Actions */}
                    <div className="flex items-start justify-between gap-2 mt-1">
                      <div className="min-w-0 flex-1 flex items-start gap-1">
                        <p
                          className={`text-xs text-content-secondary font-editorial leading-snug ${
                            isExpanded ? '' : 'line-clamp-1'
                          }`}
                        >
                          {alert.message || `${alert.company_name} (${alert.status})`}
                        </p>
                        {alert.message && alert.message.length > 55 && (
                          <button
                            type="button"
                            onClick={(e) => handleToggleExpand(e, alert.id)}
                            className="p-0.5 text-content-muted hover:text-content-primary shrink-0 cursor-pointer"
                            aria-label={isExpanded ? 'Collapse note' : 'Expand note'}
                          >
                            {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                          </button>
                        )}
                      </div>

                      <div className="flex items-center gap-1 shrink-0">
                        {alert.triggered_at && (
                          <span className="text-xs font-mono text-content-muted">
                            {formatTimestamp(alert.triggered_at)}
                          </span>
                        )}

                        {config.isDiscovery && (
                          <button
                            type="button"
                            onClick={(e) => handleAddToWatchlist(e, alert.symbol, alert.id)}
                            disabled={addingSymbols.includes(alert.symbol) || addedSymbols.includes(alert.symbol)}
                            className="px-1.5 py-0.5 bg-positive-bg hover:bg-positive/20 text-positive border border-positive-border font-mono font-semibold rounded-[4px] text-xs leading-none transition-colors flex items-center gap-0.5 cursor-pointer disabled:opacity-50"
                            title={isZh ? '移至自选股观察池' : 'Add to Watchlist'}
                          >
                            {addedSymbols.includes(alert.symbol) ? (
                              <CheckCircle2 className="w-3 h-3" />
                            ) : (
                              <>
                                <Plus className="w-3 h-3" />
                                <span>★</span>
                              </>
                            )}
                          </button>
                        )}

                        <button
                          type="button"
                          onClick={(e) => handleDeleteItem(e, alert.id)}
                          className="p-0.5 text-content-muted hover:text-negative hover:bg-negative-bg rounded-[4px] transition-colors cursor-pointer"
                          title={t.dismissNotification}
                          aria-label={t.dismissNotification}
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {/* Compact Footer Bar */}
          <div className="px-3.5 py-2 bg-surface-subtle border-t border-border-subtle flex items-center justify-between text-xs text-content-muted">
            <span>{t.notificationInbox}</span>
            <span>
              {isZh ? '点击任意行直达个股深度研报' : 'Click any row for Deep-Dive'}
            </span>
          </div>
        </div>
      )}
    </div>
  );
};
