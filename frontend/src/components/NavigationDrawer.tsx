import React, { useEffect } from 'react';
import {
  X,
  Star,
  Bell,
  Sliders,
  Calculator,
  Command,
  ChevronRight,
  User,
  LayoutDashboard,
  Sparkles,
  LineChart,
  Sun,
  Moon,
  Globe,
  ExternalLink,
  ShieldCheck,
  Newspaper,
  Clock
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { useTheme } from '../context/ThemeContext';
import { PrismLoopLogo } from './PrismLoopLogo';
import { LanguageMode } from '../i18n/translations';

interface NavigationDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  // Module launchers
  onOpenWatchlist: () => void;
  onOpenDiscord: () => void;
  onOpenValuationSettings: () => void;
  onOpenCalculator: () => void;
  onOpenCommandPalette: () => void;
  // Navigation tabs
  activeTab: 'macro' | 'news' | 'picks' | 'stock' | 'toobusy';
  onSelectTab: (tab: 'macro' | 'news' | 'picks' | 'stock' | 'toobusy') => void;
  currentTicker: string;
  // Badges & Metrics
  watchlistCount: number;
  // Macro jurisdiction
  macroCountry?: 'US' | 'CA';
  onSelectMacroCountry?: (country: 'US' | 'CA') => void;
}

export const NavigationDrawer: React.FC<NavigationDrawerProps> = ({
  isOpen,
  onClose,
  onOpenWatchlist,
  onOpenDiscord,
  onOpenValuationSettings,
  onOpenCalculator,
  onOpenCommandPalette,
  activeTab,
  onSelectTab,
  currentTicker,
  watchlistCount,
  macroCountry = 'US',
  onSelectMacroCountry,
}) => {
  const { t, language, setLanguage } = useLanguage();
  const { theme, toggleTheme } = useTheme();

  // Close on Escape key
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };
    if (isOpen) {
      document.addEventListener('keydown', handleKeyDown);
    }
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const isDark = theme === 'dark';

  const languageOptions: { mode: LanguageMode; label: string; badge: string }[] = [
    { mode: 'en', label: 'English', badge: 'EN' },
    { mode: 'zh', label: '简体中文', badge: '中' },
    { mode: 'hybrid', label: '混合 (Hybrid)', badge: '中/EN' }
  ];

  return (
    <div
      className="fixed inset-0 z-50 overflow-hidden bg-black/60 animate-fade-in flex justify-start"
      role="dialog"
      aria-modal="true"
      aria-labelledby="nav-drawer-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-sm sm:max-w-md prism-modal-content rounded-none border-y-0 border-l-0 border-r border-border-subtle h-full p-5 sm:p-6 flex flex-col justify-between overflow-y-auto z-10 transition-colors duration-150 animate-in slide-in-from-left duration-200"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="space-y-6">
          {/* Drawer Top Header: Logo + Close Button */}
          <div className="flex items-center justify-between border-b-2 border-border-ink pb-4">
            <div className="flex items-center gap-3">
              <PrismLoopLogo size="md" className="hover:scale-105 transition-transform duration-200" />
              <div className="flex flex-col">
                <div className="flex items-center gap-1.5 leading-none">
                  <span className="text-lg font-semibold tracking-tight text-content-primary font-mono">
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
              onClick={onClose}
              aria-label={t.navCloseDrawer}
              className="p-1.5 text-content-muted hover:text-content-primary hover:bg-surface-subtle rounded-[4px] transition-colors cursor-pointer"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Section 1: Member Profile & Auth Area (Reserved for Issue #36) */}
          <div className="p-3.5 prism-surface-subtle flex items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-[4px] bg-brand/10 text-brand flex items-center justify-center font-semibold text-xs shrink-0">
                <User className="w-4 h-4" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold text-content-primary">
                    {t.navGuestAnalyst}
                  </span>
                  <span className="prism-badge-positive font-mono uppercase">
                    {t.navFreeTier}
                  </span>
                </div>
                <p className="text-xs text-content-muted mt-0.5">
                  {t.navSignInPlaceholder}
                </p>
              </div>
            </div>
          </div>

          {/* Section 2: Core Workstation Modules (Unified Editorial Hub) */}
          <div className="space-y-2">
            <div className="prism-section-head">
              <span className="text-xs font-semibold uppercase text-content-muted tracking-wider">
                {t.navCoreModules}
              </span>
            </div>

            {/* 1. Watchlist & Price Alerts */}
            <button
              onClick={() => {
                onClose();
                onOpenWatchlist();
              }}
              className="w-full group flex items-center justify-between p-3 rounded-[6px] border border-border-subtle bg-surface hover:bg-surface-subtle hover:border-border-ink text-left transition-colors cursor-pointer"
            >
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-[4px] bg-warning-bg text-warning shrink-0">
                  <Star className="w-4 h-4 text-warning group-hover:scale-110 transition-transform" />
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
                  <p className="text-xs text-content-muted mt-0.5">
                    {t.navWatchlistDesc}
                  </p>
                </div>
              </div>
              <ChevronRight className="w-4 h-4 text-content-muted group-hover:text-content-primary group-hover:translate-x-0.5 transition-all shrink-0" />
            </button>

            {/* 2. Discord Push Alerts */}
            <button
              onClick={() => {
                onClose();
                onOpenDiscord();
              }}
              className="w-full group flex items-center justify-between p-3 rounded-[6px] border border-border-subtle bg-surface hover:bg-surface-subtle hover:border-border-ink text-left transition-colors cursor-pointer"
            >
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-[4px] bg-brand-bg text-brand shrink-0">
                  <Bell className="w-4 h-4 text-brand group-hover:scale-110 transition-transform" />
                </div>
                <div>
                  <span className="text-xs font-semibold text-content-primary">
                    {t.discordButtonTitle}
                  </span>
                  <p className="text-xs text-content-muted mt-0.5">
                    {t.navDiscordDesc}
                  </p>
                </div>
              </div>
              <ChevronRight className="w-4 h-4 text-content-muted group-hover:text-content-primary group-hover:translate-x-0.5 transition-all shrink-0" />
            </button>

            {/* 3. Valuation Range & MoS Settings */}
            <button
              onClick={() => {
                onClose();
                onOpenValuationSettings();
              }}
              className="w-full group flex items-center justify-between p-3 rounded-[6px] border border-border-subtle bg-surface hover:bg-surface-subtle hover:border-border-ink text-left transition-colors cursor-pointer"
            >
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-[4px] bg-surface-subtle text-content-primary border border-border-subtle shrink-0">
                  <Sliders className="w-4 h-4 text-content-primary group-hover:scale-110 transition-transform" />
                </div>
                <div>
                  <span className="text-xs font-semibold text-content-primary">
                    {t.settingsButtonTitle}
                  </span>
                  <p className="text-xs text-content-muted mt-0.5">
                    {t.navValuationDesc}
                  </p>
                </div>
              </div>
              <ChevronRight className="w-4 h-4 text-content-muted group-hover:text-content-primary group-hover:translate-x-0.5 transition-all shrink-0" />
            </button>

            {/* 4. Position Sizing & Kelly Calculator */}
            <button
              onClick={() => {
                onClose();
                onOpenCalculator();
              }}
              className="w-full group flex items-center justify-between p-3 rounded-[6px] border border-border-subtle bg-surface hover:bg-surface-subtle hover:border-border-ink text-left transition-colors cursor-pointer"
            >
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-[4px] bg-positive-bg text-positive shrink-0">
                  <Calculator className="w-4 h-4 text-positive group-hover:scale-110 transition-transform" />
                </div>
                <div>
                  <span className="text-xs font-semibold text-content-primary">
                    {t.calcButtonTitle}
                  </span>
                  <p className="text-xs text-content-muted mt-0.5">
                    {t.navCalcDesc}
                  </p>
                </div>
              </div>
              <ChevronRight className="w-4 h-4 text-content-muted group-hover:text-content-primary group-hover:translate-x-0.5 transition-all shrink-0" />
            </button>

            {/* 5. Command Palette */}
            <button
              onClick={() => {
                onClose();
                onOpenCommandPalette();
              }}
              className="w-full group flex items-center justify-between p-3 rounded-[6px] border border-border-subtle bg-surface hover:bg-surface-subtle hover:border-border-ink text-left transition-colors cursor-pointer"
            >
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-[4px] bg-surface-subtle text-content-primary border border-border-subtle shrink-0">
                  <Command className="w-4 h-4 text-content-primary group-hover:scale-110 transition-transform" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold text-content-primary">
                      {t.commandPaletteTitle}
                    </span>
                    <span className="px-1.5 py-0.5 bg-surface border border-border-subtle text-xs font-mono font-medium text-content-muted rounded-[4px]">
                      Ctrl+K
                    </span>
                  </div>
                  <p className="text-xs text-content-muted mt-0.5">
                    {t.navCommandDesc}
                  </p>
                </div>
              </div>
              <ChevronRight className="w-4 h-4 text-content-muted group-hover:text-content-primary group-hover:translate-x-0.5 transition-all shrink-0" />
            </button>
          </div>

          {/* Section 3: Research Perspectives (5-Tab Quick Jump — Unified Single-Accent) */}
          <div className="space-y-2">
            <div className="prism-section-head">
              <span className="text-xs font-semibold uppercase text-content-muted tracking-wider">
                {t.navQuickTabs}
              </span>
            </div>

            <div className="grid grid-cols-1 gap-2">
              {/* Tab 1: Macro Dashboard with US / CA Selection */}
              <div className="space-y-1.5 p-1.5 rounded-[6px] bg-surface-subtle border border-border-subtle">
                <button
                  onClick={() => {
                    onSelectTab('macro');
                    onClose();
                  }}
                  className={`w-full p-2.5 rounded-[4px] text-xs font-semibold transition-colors flex items-center justify-between cursor-pointer ${
                    activeTab === 'macro'
                      ? 'bg-brand text-white'
                      : 'bg-surface hover:bg-surface-subtle text-content-secondary hover:text-content-primary'
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <LayoutDashboard className="w-4 h-4" />
                    <span>1. {t.tabMacro}</span>
                    <span className="text-xs">{macroCountry === 'CA' ? '🇨🇦' : '🇺🇸'}</span>
                  </div>
                  {activeTab === 'macro' && <ShieldCheck className="w-4 h-4" />}
                </button>

                {/* Sub-selector: US vs CA Macro */}
                <div className="grid grid-cols-2 gap-1.5 px-1 pb-1">
                  <button
                    onClick={() => {
                      onSelectMacroCountry?.('US');
                      onSelectTab('macro');
                      onClose();
                    }}
                    className={`px-2.5 py-1.5 rounded-[4px] text-xs font-semibold flex items-center justify-between transition-colors cursor-pointer border ${
                      activeTab === 'macro' && macroCountry === 'US'
                        ? 'bg-brand-bg border-brand text-brand'
                        : 'bg-surface border-border-subtle text-content-secondary hover:text-content-primary hover:border-border-ink'
                    }`}
                  >
                    <div className="flex items-center gap-1.5">
                      <span>🇺🇸</span>
                      <span>{t.macroMarketUS}</span>
                    </div>
                    {activeTab === 'macro' && macroCountry === 'US' && (
                      <span className="w-1.5 h-1.5 rounded-full bg-brand" />
                    )}
                  </button>
                  <button
                    onClick={() => {
                      onSelectMacroCountry?.('CA');
                      onSelectTab('macro');
                      onClose();
                    }}
                    className={`px-2.5 py-1.5 rounded-[4px] text-xs font-semibold flex items-center justify-between transition-colors cursor-pointer border ${
                      activeTab === 'macro' && macroCountry === 'CA'
                        ? 'bg-brand-bg border-brand text-brand'
                        : 'bg-surface border-border-subtle text-content-secondary hover:text-content-primary hover:border-border-ink'
                    }`}
                  >
                    <div className="flex items-center gap-1.5">
                      <span>🇨🇦</span>
                      <span>{t.macroMarketCA}</span>
                    </div>
                    {activeTab === 'macro' && macroCountry === 'CA' && (
                      <span className="w-1.5 h-1.5 rounded-full bg-brand" />
                    )}
                  </button>
                </div>
              </div>

              {/* Tab 2: News & Portfolio Analysis */}
              <button
                onClick={() => {
                  onSelectTab('news');
                  onClose();
                }}
                className={`p-2.5 rounded-[6px] text-xs font-semibold transition-colors flex items-center justify-between cursor-pointer ${
                  activeTab === 'news'
                    ? 'bg-brand text-white'
                    : 'bg-surface hover:bg-surface-subtle text-content-secondary hover:text-content-primary border border-border-subtle'
                }`}
              >
                <div className="flex items-center gap-2">
                  <Newspaper className="w-4 h-4" />
                  <span>2. {t.tabNewsPortfolio}</span>
                </div>
                {activeTab === 'news' && <ShieldCheck className="w-4 h-4" />}
              </button>

              {/* Tab 3: Stock Picks */}
              <button
                onClick={() => {
                  onSelectTab('picks');
                  onClose();
                }}
                className={`p-2.5 rounded-[6px] text-xs font-semibold transition-colors flex items-center justify-between cursor-pointer ${
                  activeTab === 'picks'
                    ? 'bg-brand text-white'
                    : 'bg-surface hover:bg-surface-subtle text-content-secondary hover:text-content-primary border border-border-subtle'
                }`}
              >
                <div className="flex items-center gap-2">
                  <Sparkles className="w-4 h-4" />
                  <span>3. {t.tabPicks}</span>
                </div>
                {activeTab === 'picks' && <ShieldCheck className="w-4 h-4" />}
              </button>

              {/* Tab 4: Deep-Dive */}
              <button
                onClick={() => {
                  onSelectTab('stock');
                  onClose();
                }}
                className={`p-2.5 rounded-[6px] text-xs font-semibold transition-colors flex items-center justify-between cursor-pointer ${
                  activeTab === 'stock'
                    ? 'bg-brand text-white'
                    : 'bg-surface hover:bg-surface-subtle text-content-secondary hover:text-content-primary border border-border-subtle'
                }`}
              >
                <div className="flex items-center gap-2">
                  <LineChart className="w-4 h-4" />
                  <span>4. {t.tabStock} (${currentTicker})</span>
                </div>
                {activeTab === 'stock' && <ShieldCheck className="w-4 h-4" />}
              </button>

              {/* Tab 5: Too Busy (10-Min EOD) */}
              <button
                onClick={() => {
                  onSelectTab('toobusy');
                  onClose();
                }}
                className={`p-2.5 rounded-[6px] text-xs font-semibold transition-colors flex items-center justify-between cursor-pointer ${
                  activeTab === 'toobusy'
                    ? 'bg-brand text-white'
                    : 'bg-surface hover:bg-surface-subtle text-content-secondary hover:text-content-primary border border-border-subtle'
                }`}
              >
                <div className="flex items-center gap-2">
                  <Clock className="w-4 h-4" />
                  <span>5. {t.tabTooBusy}</span>
                </div>
                {activeTab === 'toobusy' && <ShieldCheck className="w-4 h-4" />}
              </button>
            </div>
          </div>

          {/* Section 4: Preferences & Appearance */}
          <div className="space-y-2 pt-2 border-t border-border-subtle">
            <div className="text-xs font-semibold uppercase text-content-muted tracking-wider px-1">
              {t.navPreferences}
            </div>

            {/* Theme Switcher Segmented Control */}
            <div className="flex items-center justify-between p-2.5 bg-surface-subtle border border-border-subtle rounded-[6px]">
              <div className="flex items-center gap-2 text-xs font-semibold text-content-primary">
                {isDark ? (
                  <Moon className="w-4 h-4 text-brand" />
                ) : (
                  <Sun className="w-4 h-4 text-warning" />
                )}
                <span>{isDark ? t.themeDark : t.themeLight}</span>
              </div>
              <button
                onClick={toggleTheme}
                className="px-3 py-1 bg-surface hover:bg-surface-subtle border border-border-subtle rounded-[4px] text-xs font-semibold text-content-primary transition-colors cursor-pointer"
              >
                {isDark ? '☀️ Light' : '🌙 Dark'}
              </button>
            </div>

            {/* Language Segmented Control */}
            <div className="p-2.5 bg-surface-subtle border border-border-subtle rounded-[6px] space-y-1.5">
              <div className="flex items-center gap-2 text-xs font-semibold text-content-primary">
                <Globe className="w-3.5 h-3.5 text-brand" />
                <span>Language / 语言</span>
              </div>
              <div className="grid grid-cols-3 gap-1 pt-1">
                {languageOptions.map((opt) => (
                  <button
                    key={opt.mode}
                    onClick={() => setLanguage(opt.mode)}
                    className={`py-1.5 px-2 rounded-[4px] text-xs font-semibold transition-colors cursor-pointer text-center ${
                      language === opt.mode
                        ? 'bg-brand text-white'
                        : 'bg-surface hover:bg-surface-subtle text-content-secondary border border-border-subtle'
                    }`}
                  >
                    {opt.badge}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Footer Area: Platform Attribution & Version */}
        <div className="pt-6 border-t border-border-subtle text-xs text-content-muted flex items-center justify-between font-mono">
          <span>Prism Loop v7.0.0</span>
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
  );
};
