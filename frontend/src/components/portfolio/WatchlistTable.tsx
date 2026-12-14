import React from 'react';
import { Calculator, Check, CheckCircle2, Trash2 } from 'lucide-react';
import { StockTrackingItem } from '../../types';
import { useLanguage } from '../../context/LanguageContext';

export interface WatchlistTableProps {
  watchlist: StockTrackingItem[];
  overrideDrafts: Record<string, { target_buy: string; target_sell: string }>;
  updateDraftField: (sym: string, field: 'target_buy' | 'target_sell', value: string) => void;
  handleSaveInlineOverride: (item: StockTrackingItem) => void;
  savedSymbolFeedback: string | null;
  onSelectStock: (symbol: string) => void;
  onOpenSizing: (symbol: string) => void;
  onOpenBuyIn: (item: StockTrackingItem) => void;
  handleDelete: (symbol: string) => void;
  isZh: boolean;
}

export const WatchlistTable: React.FC<WatchlistTableProps> = ({
  watchlist,
  overrideDrafts,
  updateDraftField,
  handleSaveInlineOverride,
  savedSymbolFeedback,
  onSelectStock,
  onOpenSizing,
  onOpenBuyIn,
  handleDelete,
  isZh,
}) => {
  const { t } = useLanguage();
  const activeBucketTab = 'WATCHLIST' as const;
  return (
    <>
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
                              onClick={() => onOpenBuyIn(item)}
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

    </>
  );
};
