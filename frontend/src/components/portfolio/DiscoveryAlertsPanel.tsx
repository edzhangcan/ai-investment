import React from 'react';
import { RefreshCw, Trash2 } from 'lucide-react';
import { PriceAlertHistoryItem } from '../../types';
import { useLanguage } from '../../context/LanguageContext';
import { clearAllAlertHistoryApi, deleteAlertHistoryItemApi } from '../../api/client';

export interface DiscoveryAlertsPanelProps {
  isFetchingOpps: boolean;
  displayedOpps: any[];
  alertHistory: PriceAlertHistoryItem[];
  setAlertHistory: React.Dispatch<React.SetStateAction<PriceAlertHistoryItem[]>>;
  onSelectStock: (symbol: string) => void;
  onOpenSizing: (symbol: string) => void;
  handleAddOpportunity: (opp: any) => void;
  isZh: boolean;
}

export const DiscoveryAlertsPanel: React.FC<DiscoveryAlertsPanelProps> = ({
  isFetchingOpps,
  displayedOpps,
  alertHistory,
  setAlertHistory,
  onSelectStock,
  onOpenSizing,
  handleAddOpportunity,
  isZh,
}) => {
  const { t } = useLanguage();
  const activeBucketTab = 'DISCOVERY' as const;
  return (
    <>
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
    </>
  );
};
