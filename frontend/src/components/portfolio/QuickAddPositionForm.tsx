import React from 'react';
import { Plus } from 'lucide-react';
import { StockBucket } from '../../types';
import { useLanguage } from '../../context/LanguageContext';

export interface QuickAddPositionFormProps {
  newBucket: StockBucket;
  setNewBucket: (b: StockBucket) => void;
  newSymbol: string;
  setNewSymbol: (v: string) => void;
  newName: string;
  setNewName: (v: string) => void;
  newTarget: string;
  setNewTarget: (v: string) => void;
  newBuyPrice: string;
  setNewBuyPrice: (v: string) => void;
  newAlloc: string;
  setNewAlloc: (v: string) => void;
  newShares: string;
  setNewShares: (v: string) => void;
  loading: boolean;
  onSubmit: (e: React.FormEvent) => void;
}

export const QuickAddPositionForm: React.FC<QuickAddPositionFormProps> = ({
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
  loading,
  onSubmit: handleAddSubmit,
}) => {
  const { t } = useLanguage();
  return (
    <>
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

    </>
  );
};
