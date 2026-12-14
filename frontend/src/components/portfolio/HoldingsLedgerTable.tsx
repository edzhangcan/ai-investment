import React from 'react';
import { Calculator, Check, CheckCircle2, RefreshCw, ShieldAlert, Sparkles, Trash2 } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { PortfolioNewsAnalysisResponse, StockTrackingItem } from '../../types';

export interface HoldingsLedgerTableProps {
  holdings: StockTrackingItem[];
  portfolioTotalValue: number;
  overrideDrafts: Record<string, { target_buy: string; target_sell: string }>;
  updateDraftField: (sym: string, field: 'target_buy' | 'target_sell', value: string) => void;
  handleSaveInlineOverride: (item: StockTrackingItem) => void;
  savedSymbolFeedback: string | null;
  showCatalystStrip: boolean;
  loadingCatalysts: boolean;
  catalystData: PortfolioNewsAnalysisResponse | null;
  handleToggleCatalystStrip: () => void;
  onSelectStock: (symbol: string) => void;
  onOpenSizing: (symbol: string) => void;
  onOpenBuyMore: (item: StockTrackingItem) => void;
  onOpenSellOff: (item: StockTrackingItem) => void;
  handleDelete: (symbol: string) => void;
  isZh: boolean;
}

export const HoldingsLedgerTable: React.FC<HoldingsLedgerTableProps> = ({
  holdings,
  portfolioTotalValue,
  overrideDrafts,
  updateDraftField,
  handleSaveInlineOverride,
  savedSymbolFeedback,
  showCatalystStrip,
  loadingCatalysts,
  catalystData,
  handleToggleCatalystStrip,
  onSelectStock,
  onOpenSizing,
  onOpenBuyMore,
  onOpenSellOff,
  handleDelete,
  isZh,
}) => {
  const { t } = useLanguage();
  const activeBucketTab = 'HOLDINGS' as const;
  return (
    <>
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
                              onClick={() => onOpenBuyMore(item)}
                              className="px-2.5 py-1 rounded-[4px] bg-brand-bg hover:bg-brand text-brand hover:text-white text-xs font-semibold cursor-pointer transition-colors"
                            >
                              {t.buyInBtn}
                            </button>
                            <button
                              type="button"
                              onClick={() => onOpenSellOff(item)}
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

    </>
  );
};
