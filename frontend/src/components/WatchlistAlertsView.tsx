import React, { Suspense, lazy } from 'react';
import { Bell, Briefcase, CheckCircle2, RefreshCw, ShieldCheck, Sparkles, Star } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { QuantStrategyProfile, StockTrackingItem } from '../types';
import { PortfolioKpiMasthead } from './portfolio/PortfolioKpiMasthead';
import { QuickAddPositionForm } from './portfolio/QuickAddPositionForm';
import { HoldingsLedgerTable } from './portfolio/HoldingsLedgerTable';
import { WatchlistTable } from './portfolio/WatchlistTable';
import { DiscoveryAlertsPanel } from './portfolio/DiscoveryAlertsPanel';
import { useWatchlistWorkspace } from './portfolio/useWatchlistWorkspace';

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

export const WatchlistAlertsView: React.FC<WatchlistAlertsViewProps> = ({
  activeStrategy,
  onSelectStock,
  onOpenSizing,
  onOpenDiscord,
  onOpenValuationSettings,
  onBackToResearch,
  onWatchlistChange,
}) => {
  const { t } = useLanguage();
  const ws = useWatchlistWorkspace(onWatchlistChange);

  return (
    <div className="space-y-6 animate-fade-in">
      <PortfolioKpiMasthead
        fxRateCad={ws.fxRateCad}
        fxProvenance={ws.fxProvenance}
        portfolioTotalValue={ws.portfolioTotalValue}
        portfolioPnlDollar={ws.portfolioPnlDollar}
        portfolioPnlPct={ws.portfolioPnlPct}
        holdings={ws.holdings}
        holdingsAtRisk={ws.holdingsAtRisk}
        rightSideBuyReady={ws.rightSideBuyReady}
        watchlistCount={ws.watchlist.length}
        displayedOppsCount={ws.displayedOpps.length}
        valSettings={ws.valSettings}
        isSyncing={ws.isSyncing}
        onSyncTargets={ws.handleSyncTargets}
        onBackToResearch={onBackToResearch}
        onOpenValuationSettings={onOpenValuationSettings}
        onOpenDiscord={onOpenDiscord}
        isZh={ws.isZh}
      />

      {ws.notice && (
        <div
          className={`p-3.5 rounded-[4px] border text-xs font-semibold flex items-center gap-2 ${
            ws.notice.type === 'success' ? 'prism-badge-positive' : 'prism-badge-negative'
          }`}
        >
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{ws.notice.text}</span>
        </div>
      )}

      <QuickAddPositionForm
        newBucket={ws.newBucket}
        setNewBucket={ws.setNewBucket}
        newSymbol={ws.newSymbol}
        setNewSymbol={ws.setNewSymbol}
        newName={ws.newName}
        setNewName={ws.setNewName}
        newTarget={ws.newTarget}
        setNewTarget={ws.setNewTarget}
        newBuyPrice={ws.newBuyPrice}
        setNewBuyPrice={ws.setNewBuyPrice}
        newAlloc={ws.newAlloc}
        setNewAlloc={ws.setNewAlloc}
        newShares={ws.newShares}
        setNewShares={ws.setNewShares}
        loading={ws.loading}
        onSubmit={ws.handleAddSubmit}
      />

      <div className="prism-card p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b-2 border-border-ink pb-3">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => ws.setActiveBucketTab('HOLDINGS')}
              className={`px-3.5 py-1.5 rounded-[4px] text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition-colors ${
                ws.activeBucketTab === 'HOLDINGS' ? 'bg-brand text-white' : 'bg-surface-subtle text-content-secondary hover:text-content-primary'
              }`}
            >
              <Briefcase className="w-3.5 h-3.5" />
              <span>{ws.isZh ? `实盘持仓 (${ws.holdings.length})` : `Active Holdings (${ws.holdings.length})`}</span>
            </button>
            <button
              type="button"
              onClick={() => ws.setActiveBucketTab('LEDGER')}
              className={`px-3.5 py-1.5 rounded-[4px] text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition-colors ${
                ws.activeBucketTab === 'LEDGER' ? 'bg-brand text-white' : 'bg-surface-subtle text-content-secondary hover:text-content-primary'
              }`}
            >
              <ShieldCheck className="w-3.5 h-3.5" />
              <span>{ws.isZh ? '策略执行账本 & 家庭风险' : 'Execution Ledger & Family Budget'}</span>
            </button>
            <button
              type="button"
              onClick={() => ws.setActiveBucketTab('WATCHLIST')}
              className={`px-3.5 py-1.5 rounded-[4px] text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition-colors ${
                ws.activeBucketTab === 'WATCHLIST' ? 'bg-brand text-white' : 'bg-surface-subtle text-content-secondary hover:text-content-primary'
              }`}
            >
              <Star className="w-3.5 h-3.5" />
              <span>{ws.isZh ? `自选监测 (${ws.watchlist.length})` : `Watchlist & Alerts (${ws.watchlist.length})`}</span>
            </button>
            <button
              type="button"
              onClick={() => ws.setActiveBucketTab('DISCOVERY')}
              className={`px-3.5 py-1.5 rounded-[4px] text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition-colors ${
                ws.activeBucketTab === 'DISCOVERY' ? 'bg-brand text-white' : 'bg-surface-subtle text-content-secondary hover:text-content-primary'
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>{ws.isZh ? `价值发现 (${ws.displayedOpps.length})` : `Deep-Value Radar (${ws.displayedOpps.length})`}</span>
            </button>
          </div>

          <button
            type="button"
            onClick={ws.handleScanAlertsNow}
            disabled={ws.isScanningAlerts}
            className="px-3 py-1.5 rounded-[4px] bg-surface-subtle border border-border-subtle hover:border-brand text-xs font-medium text-content-primary flex items-center gap-1.5 cursor-pointer transition-colors"
          >
            <Bell className={`w-3.5 h-3.5 text-brand ${ws.isScanningAlerts ? 'animate-spin' : ''}`} />
            <span>{ws.isScanningAlerts ? t.checkingAlerts : t.checkAlertsNow}</span>
          </button>
        </div>

        {ws.loading && ws.items.length === 0 && (
          <div className="p-8 text-center text-xs text-content-muted flex items-center justify-center gap-2">
            <RefreshCw className="w-4 h-4 animate-spin text-brand" />
            <span>Loading portfolio...</span>
          </div>
        )}

        {ws.activeBucketTab === 'LEDGER' && (
          <Suspense fallback={<div className="p-6 text-center text-xs text-content-muted">Loading Execution Ledger...</div>}>
            <ExecutionLedgerPanel activeStrategy={activeStrategy} onSelectStock={onSelectStock} />
          </Suspense>
        )}

        {ws.activeBucketTab === 'HOLDINGS' && (
          <HoldingsLedgerTable
            holdings={ws.holdings}
            portfolioTotalValue={ws.portfolioTotalValue}
            overrideDrafts={ws.overrideDrafts}
            updateDraftField={ws.updateDraftField}
            handleSaveInlineOverride={ws.handleSaveInlineOverride}
            savedSymbolFeedback={ws.savedSymbolFeedback}
            showCatalystStrip={ws.showCatalystStrip}
            loadingCatalysts={ws.loadingCatalysts}
            catalystData={ws.catalystData}
            handleToggleCatalystStrip={ws.handleToggleCatalystStrip}
            onSelectStock={onSelectStock}
            onOpenSizing={onOpenSizing}
            onOpenBuyMore={(item) => {
              ws.setActiveModalItem(item);
              ws.setIsBuyInModalOpen(true);
            }}
            onOpenSellOff={(item) => {
              ws.setActiveModalItem(item);
              ws.setIsSellOffModalOpen(true);
            }}
            handleDelete={ws.handleDelete}
            isZh={ws.isZh}
          />
        )}

        {ws.activeBucketTab === 'WATCHLIST' && (
          <WatchlistTable
            watchlist={ws.watchlist}
            overrideDrafts={ws.overrideDrafts}
            updateDraftField={ws.updateDraftField}
            handleSaveInlineOverride={ws.handleSaveInlineOverride}
            savedSymbolFeedback={ws.savedSymbolFeedback}
            onSelectStock={onSelectStock}
            onOpenSizing={onOpenSizing}
            onOpenBuyIn={(item) => {
              ws.setActiveModalItem(item);
              ws.setIsBuyInModalOpen(true);
            }}
            handleDelete={ws.handleDelete}
            isZh={ws.isZh}
          />
        )}

        {ws.activeBucketTab === 'DISCOVERY' && (
          <DiscoveryAlertsPanel
            isFetchingOpps={ws.isFetchingOpps}
            displayedOpps={ws.displayedOpps}
            alertHistory={ws.alertHistory}
            setAlertHistory={ws.setAlertHistory}
            onSelectStock={onSelectStock}
            onOpenSizing={onOpenSizing}
            handleAddOpportunity={ws.handleAddOpportunity}
            isZh={ws.isZh}
          />
        )}
      </div>

      {ws.activeModalItem && (
        <Suspense fallback={null}>
          {ws.isBuyInModalOpen && (
            <BuyInHoldingModal
              isOpen={ws.isBuyInModalOpen}
              onClose={() => ws.setIsBuyInModalOpen(false)}
              symbol={ws.activeModalItem.symbol}
              companyName={ws.activeModalItem.company_name}
              currentPrice={ws.activeModalItem.current_price || ws.activeModalItem.target_buy_price || 0}
              existingShares={ws.activeModalItem.bucket === 'HOLDING' ? ws.activeModalItem.shares_held : undefined}
              existingBuyInPrice={ws.activeModalItem.bucket === 'HOLDING' ? ws.activeModalItem.buy_in_price : undefined}
              onSuccess={() => {
                ws.loadWorkspaceData();
                ws.setActiveBucketTab('HOLDINGS');
                if (onWatchlistChange) onWatchlistChange();
              }}
            />
          )}

          {ws.isSellOffModalOpen && (
            <SellOffHoldingModal
              isOpen={ws.isSellOffModalOpen}
              onClose={() => ws.setIsSellOffModalOpen(false)}
              symbol={ws.activeModalItem.symbol}
              companyName={ws.activeModalItem.company_name}
              buyInPrice={ws.activeModalItem.buy_in_price}
              buyInDate={ws.activeModalItem.buy_in_date}
              currentPrice={ws.activeModalItem.current_price || 0}
              onSuccess={() => {
                ws.loadWorkspaceData();
                if (onWatchlistChange) onWatchlistChange();
              }}
            />
          )}
        </Suspense>
      )}
    </div>
  );
};
