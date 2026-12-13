import React, { useEffect, useState } from 'react';
import {
  X,
  Star,
  Bell,
  Sliders,
  Calculator,
  ChevronRight,
  User,
  ExternalLink,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { PrismLoopLogo } from './PrismLoopLogo';
import { fetchPushAlertConfig, fetchValuationAlertSettings } from '../api/client';

export type NavigationTab = 'premarket' | 'toobusy' | 'portfolio' | 'equity' | 'macro' | 'sizing' | 'watchlist' | 'news' | 'picks' | 'stock';

interface NavigationDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  onOpenWatchlist: () => void;
  onOpenCalculator: () => void;
  onOpenDiscord: () => void;
  onOpenValuationSettings: () => void;
  activeTab: NavigationTab;
  watchlistCount: number;
}

/**
 * Streamlined Editorial Hamburger Hub (`NavigationDrawer.tsx` — PL-738.1).
 * Purges redundant Quick Search, Quick Jump Tabs, and Preferences to focus cleanly on the
 * 4 Core Workstation Modules split into Full-Page Execution Workspaces & Calibration Modals.
 */
export const NavigationDrawer: React.FC<NavigationDrawerProps> = ({
  isOpen,
  onClose,
  onOpenWatchlist,
  onOpenCalculator,
  onOpenDiscord,
  onOpenValuationSettings,
  activeTab,
  watchlistCount,
}) => {
  const { t, language } = useLanguage();
  const isZh = language === 'zh';

  const [discordActive, setDiscordActive] = useState<boolean>(false);
  const [globalMosPct, setGlobalMosPct] = useState<number>(15);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    if (isOpen) document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!isOpen) return;
    fetchPushAlertConfig()
      .then((cfg) => setDiscordActive(Boolean(cfg.is_discord_enabled && cfg.discord_webhook_url)))
      .catch(() => {});
    fetchValuationAlertSettings()
      .then((s) => {
        if (typeof s.global_mos_pct === 'number') setGlobalMosPct(s.global_mos_pct);
      })
      .catch(() => {});
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 overflow-hidden bg-black/60 animate-fade-in flex justify-start"
      role="dialog"
      aria-modal="true"
      aria-labelledby="nav-drawer-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-sm sm:max-w-md prism-modal-content rounded-none border-y-0 border-l-0 border-r border-border-subtle h-full p-5 sm:p-6 flex flex-col justify-between overflow-y-auto z-10 transition-colors duration-150"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="space-y-6">
          {/* Drawer Masthead */}
          <div className="flex items-center justify-between border-b-2 border-border-ink pb-4">
            <div className="flex items-center gap-3">
              <PrismLoopLogo size="md" />
              <div className="flex flex-col">
                <div className="flex items-center gap-1.5 leading-none">
                  <span id="nav-drawer-title" className="text-lg font-semibold tracking-tight text-content-primary font-mono">
                    PRISM
                  </span>
                  <span className="text-lg font-semibold tracking-tight text-brand font-mono">
                    LOOP
                  </span>
                </div>
                <span className="text-xs font-medium text-content-muted tracking-wide mt-0.5">
                  {t.navDrawerSubtitle}
                </span>
              </div>
            </div>

            <button
              type="button"
              onClick={onClose}
              aria-label={t.navCloseDrawer}
              className="p-1.5 text-content-muted hover:text-content-primary hover:bg-surface-subtle rounded-[4px] transition-colors cursor-pointer"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Group 1: Full-Page Portfolio & Execution Workspaces */}
          <div className="space-y-2.5">
            <div className="prism-section-head">
              <span className="text-xs font-semibold uppercase text-content-muted tracking-wider">
                {isZh ? '投资组合与风控工作台' : 'Portfolio & Execution Workspaces'}
              </span>
            </div>

            {/* 1. Full-Page Watchlist & Price Alerts */}
            <button
              type="button"
              onClick={() => {
                onClose();
                onOpenWatchlist();
              }}
              className={`w-full group flex items-center justify-between p-3.5 rounded-[6px] border text-left transition-colors cursor-pointer ${
                (activeTab === 'portfolio' || activeTab === 'watchlist')
                  ? 'bg-brand-bg border-brand'
                  : 'border-border-subtle bg-surface hover:bg-surface-subtle hover:border-border-ink'
              }`}
            >
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-[4px] bg-warning-bg text-warning shrink-0">
                  <Star className="w-4 h-4 text-warning" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold text-content-primary">
                      {t.watchlistTitle}
                    </span>
                    {watchlistCount > 0 && (
                      <span className="min-w-[20px] h-[20px] px-1.5 flex items-center justify-center bg-brand text-white text-xs font-mono font-semibold rounded-[4px]">
                        {watchlistCount}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-content-muted mt-0.5 font-editorial">
                    {t.navWatchlistDesc}
                  </p>
                </div>
              </div>
              <ChevronRight className="w-4 h-4 text-content-muted group-hover:text-content-primary shrink-0" />
            </button>

            {/* 2. Full-Page Position Sizing & Risk Planner */}
            <button
              type="button"
              onClick={() => {
                onClose();
                onOpenCalculator();
              }}
              className={`w-full group flex items-center justify-between p-3.5 rounded-[6px] border text-left transition-colors cursor-pointer ${
                activeTab === 'sizing'
                  ? 'bg-brand-bg border-brand'
                  : 'border-border-subtle bg-surface hover:bg-surface-subtle hover:border-border-ink'
              }`}
            >
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-[4px] bg-positive-bg text-positive shrink-0">
                  <Calculator className="w-4 h-4 text-positive" />
                </div>
                <div>
                  <span className="text-xs font-semibold text-content-primary">
                    {t.calcButtonTitle}
                  </span>
                  <p className="text-xs text-content-muted mt-0.5 font-editorial">
                    {t.navCalcDesc}
                  </p>
                </div>
              </div>
              <ChevronRight className="w-4 h-4 text-content-muted group-hover:text-content-primary shrink-0" />
            </button>
          </div>

          {/* Group 2: Alerts & Model Calibration Modals */}
          <div className="space-y-2.5">
            <div className="prism-section-head">
              <span className="text-xs font-semibold uppercase text-content-muted tracking-wider">
                {isZh ? '实时推送与估值校准' : 'Alerts & Model Calibration'}
              </span>
            </div>

            {/* 3. Discord Action Push Alerts */}
            <button
              type="button"
              onClick={() => {
                onClose();
                onOpenDiscord();
              }}
              className="w-full group flex items-center justify-between p-3.5 rounded-[6px] border border-border-subtle bg-surface hover:bg-surface-subtle hover:border-border-ink text-left transition-colors cursor-pointer"
            >
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-[4px] bg-brand-bg text-brand shrink-0">
                  <Bell className="w-4 h-4 text-brand" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold text-content-primary">
                      {t.discordButtonTitle}
                    </span>
                    <span className={discordActive ? 'prism-badge-positive font-mono' : 'prism-badge-neutral font-mono'}>
                      {discordActive ? 'ON' : 'OFF'}
                    </span>
                  </div>
                  <p className="text-xs text-content-muted mt-0.5 font-editorial">
                    {t.navDiscordDesc}
                  </p>
                </div>
              </div>
              <ChevronRight className="w-4 h-4 text-content-muted group-hover:text-content-primary shrink-0" />
            </button>

            {/* 4. Global Valuation & MoS Calibration */}
            <button
              type="button"
              onClick={() => {
                onClose();
                onOpenValuationSettings();
              }}
              className="w-full group flex items-center justify-between p-3.5 rounded-[6px] border border-border-subtle bg-surface hover:bg-surface-subtle hover:border-border-ink text-left transition-colors cursor-pointer"
            >
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-[4px] bg-surface-subtle text-content-primary border border-border-subtle shrink-0">
                  <Sliders className="w-4 h-4 text-content-primary" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold text-content-primary">
                      {t.settingsButtonTitle}
                    </span>
                    <span className="prism-badge-neutral font-mono">
                      {globalMosPct}% MoS
                    </span>
                  </div>
                  <p className="text-xs text-content-muted mt-0.5 font-editorial">
                    {t.navValuationDesc}
                  </p>
                </div>
              </div>
              <ChevronRight className="w-4 h-4 text-content-muted group-hover:text-content-primary shrink-0" />
            </button>
          </div>
        </div>

        {/* Bottom Member Reservation (#36) + Version Attribution */}
        <div className="space-y-4 pt-6 border-t border-border-subtle">
          <div className="p-3 prism-surface-subtle flex items-center gap-3">
            <div className="w-8 h-8 rounded-[4px] bg-brand/10 text-brand flex items-center justify-center font-semibold text-xs shrink-0">
              <User className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold text-content-primary truncate">{t.navGuestAnalyst}</span>
                <span className="prism-badge-positive font-mono uppercase">{t.navFreeTier}</span>
              </div>
              <p className="text-xs text-content-muted truncate">{t.navSignInPlaceholder}</p>
            </div>
          </div>

          <div className="text-xs text-content-muted flex items-center justify-between font-mono">
            <span>Prism Loop Workstation</span>
            <a
              href="https://github.com/edzhangcan/ai-investment"
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1 hover:text-brand transition-colors font-medium"
            >
              <span>GitHub</span>
              <ExternalLink className="w-3 h-3" />
            </a>
          </div>
        </div>
      </div>
    </div>
  );
};
