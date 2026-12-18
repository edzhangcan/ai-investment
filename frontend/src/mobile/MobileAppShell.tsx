import React, { useState, useEffect, useCallback, Suspense, lazy } from 'react';
import {
  Sunrise,
  Timer,
  Server,
  Sun,
  Moon,
  Bell,
  BellOff,
  WifiOff,
  Languages,
  Download,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { useTheme } from '../context/ThemeContext';
import { QuantStrategyProfile } from '../types';
import { QUANT_STRATEGY_STORAGE_KEY } from '../components/QuantStrategySwitcher';
import { PrismLoopLogo } from '../components/PrismLoopLogo';
import {
  getApiBaseUrl,
  getSavedApiToken,
  probeBackendHealth,
} from '../api/http';
import { ServerConnectionModal } from './ServerConnectionModal';
import { useNativeAndroidBridge } from './useNativeAndroidBridge';

const PreMarketView = lazy(() =>
  import('../components/PreMarketView').then((m) => ({ default: m.PreMarketView }))
);
const TooBusyView = lazy(() =>
  import('../components/TooBusyView').then((m) => ({ default: m.TooBusyView }))
);
const DiscordAlertSettingsModal = lazy(() =>
  import('../components/DiscordAlertSettingsModal').then((m) => ({
    default: m.DiscordAlertSettingsModal,
  }))
);

type MobileTab = 'premarket' | 'toobusy';

const getSmartEtDefaultTab = (): MobileTab => {
  try {
    const now = new Date();
    const parts = new Intl.DateTimeFormat('en-US', {
      timeZone: 'America/New_York',
      hour12: false,
      hour: '2-digit',
      minute: '2-digit',
    }).formatToParts(now);
    const hh = Number(parts.find((p) => p.type === 'hour')?.value ?? '12');
    const mm = Number(parts.find((p) => p.type === 'minute')?.value ?? '0');
    const hhmm = hh * 100 + mm;
    if (hhmm >= 400 && hhmm <= 1030) return 'premarket';
  } catch {
    // ignore
  }
  return 'toobusy';
};

export const MobileAppShell: React.FC = () => {
  const { language, setLanguage } = useLanguage();
  const { theme, toggleTheme } = useTheme();
  const isZh = language === 'zh';
  const isDark = theme === 'dark';

  const [activeTab, setActiveTab] = useState<MobileTab>(() => {
    if (typeof window !== 'undefined') {
      const t = new URLSearchParams(window.location.search).get('tab');
      if (t === 'premarket' || t === 'toobusy') return t;
    }
    return getSmartEtDefaultTab();
  });

  const [activeQuantStrategy, setActiveQuantStrategy] = useState<QuantStrategyProfile>(() => {
    if (typeof window !== 'undefined') {
      try {
        const saved = (window.localStorage.getItem(QUANT_STRATEGY_STORAGE_KEY) || '')
          .toUpperCase()
          .trim();
        if (
          saved === 'PRISM_SHIELD_2X' ||
          saved === 'TOO_BUSY_3X_GROWTH' ||
          saved === 'CORE_1X_DEFENSIVE' ||
          saved === 'MULTI_ASSET_1X_CONSERVATIVE'
        ) {
          return saved;
        }
      } catch {
        // ignore
      }
    }
    return 'PRISM_SHIELD_2X';
  });

  const [serverModalOpen, setServerModalOpen] = useState<boolean>(false);
  const [discordModalOpen, setDiscordModalOpen] = useState<boolean>(false);
  const [connectionState, setConnectionState] = useState<'CHECKING' | 'OK' | 'OFFLINE' | 'UNCONFIGURED' | 'AUTH_REQUIRED'>('CHECKING');
  const [installPromptEvent, setInstallPromptEvent] = useState<{ prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> } | null>(null);
  const [connectionLatencyMs, setConnectionLatencyMs] = useState<number | null>(null);
  const [reloadNonce, setReloadNonce] = useState<number>(0);
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const showToast = useCallback((msg: string) => {
    setToastMsg(msg);
  }, []);

  useEffect(() => {
    if (!toastMsg) return;
    const t = setTimeout(() => setToastMsg(null), 3500);
    return () => clearTimeout(t);
  }, [toastMsg]);

  useEffect(() => {
    try {
      window.localStorage.setItem(QUANT_STRATEGY_STORAGE_KEY, activeQuantStrategy);
    } catch {
      // ignore
    }
  }, [activeQuantStrategy]);

  const handleHardwareBack = useCallback((): boolean => {
    if (serverModalOpen) {
      setServerModalOpen(false);
      return true;
    }
    if (discordModalOpen) {
      setDiscordModalOpen(false);
      return true;
    }
    const defaultTab = getSmartEtDefaultTab();
    if (activeTab !== defaultTab) {
      setActiveTab(defaultTab);
      return true;
    }
    return false;
  }, [serverModalOpen, discordModalOpen, activeTab]);

  const {
    isNative,
    isOnline,
    resumeTick,
    localAlertsEnabled,
    triggerHaptic,
    toggleLocalReminders,
  } = useNativeAndroidBridge({
    isDarkTheme: isDark,
    onHardwareBack: handleHardwareBack,
  });

  useEffect(() => {
    if (isNative) return;
    const onBeforeInstall = (e: Event) => {
      e.preventDefault();
      setInstallPromptEvent(e as unknown as { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> });
    };
    const onInstalled = () => setInstallPromptEvent(null);
    window.addEventListener('beforeinstallprompt', onBeforeInstall);
    window.addEventListener('appinstalled', onInstalled);
    return () => {
      window.removeEventListener('beforeinstallprompt', onBeforeInstall);
      window.removeEventListener('appinstalled', onInstalled);
    };
  }, [isNative]);

  const handleInstallPwa = async () => {
    if (!installPromptEvent) return;
    triggerHaptic();
    await installPromptEvent.prompt();
    const choice = await installPromptEvent.userChoice.catch(() => ({ outcome: 'dismissed' }));
    if (choice.outcome === 'accepted') {
      setInstallPromptEvent(null);
      showToast(isZh ? '已安装 Prism Loop 到主屏幕！' : 'Prism Loop installed to home screen!');
    }
  };

  const checkServer = useCallback(async () => {
    const baseUrl = getApiBaseUrl();
    if (!baseUrl && isNative) {
      setConnectionState('UNCONFIGURED');
      setServerModalOpen(true);
      return;
    }
    setConnectionState('CHECKING');
    const res = await probeBackendHealth(baseUrl, getSavedApiToken(), !isNative);
    if (res.ok) {
      setConnectionState('OK');
      setConnectionLatencyMs(res.latencyMs);
    } else if (res.status === 401) {
      setConnectionState('AUTH_REQUIRED');
      setConnectionLatencyMs(null);
      setServerModalOpen(true);
    } else {
      setConnectionState('OFFLINE');
      setConnectionLatencyMs(null);
    }
  }, [isNative]);

  useEffect(() => {
    checkServer();
  }, [checkServer, reloadNonce, resumeTick]);

  const handleSelectTab = (tab: MobileTab) => {
    triggerHaptic();
    setActiveTab(tab);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleCycleLanguage = () => {
    triggerHaptic();
    setLanguage(language === 'en' ? 'zh' : language === 'zh' ? 'hybrid' : 'en');
  };

  const handleToggleReminders = async () => {
    triggerHaptic();
    const res = await toggleLocalReminders(!localAlertsEnabled, isZh);
    showToast(res.message);
  };

  const handleDeferredV2Notice = useCallback(
    (contextLabel?: string) => {
      showToast(
        isZh
          ? `${contextLabel ? `${contextLabel} · ` : ''}个股研报与持仓账本将在 Android v2 上线`
          : `${contextLabel ? `${contextLabel} · ` : ''}Full Equity Lab & Portfolio Ledger coming in Android v2`
      );
    },
    [isZh, showToast]
  );

  const serverDotClass =
    connectionState === 'OK'
      ? 'bg-positive'
      : connectionState === 'CHECKING'
      ? 'bg-warning'
      : 'bg-brand';

  return (
    <div className="min-h-screen bg-canvas text-content-primary font-sans flex flex-col overflow-x-hidden selection:bg-brand selection:text-white">
      {/* Compact Sticky Mobile Header */}
      <header className="sticky top-0 z-30 bg-surface border-b-2 border-border-ink prism-safe-top">
        <div className="max-w-3xl mx-auto px-3 py-2 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <PrismLoopLogo size="sm" className="shrink-0" />
            <div className="flex flex-col leading-none">
              <div className="flex items-baseline gap-1">
                <span className="text-sm font-semibold tracking-tight text-content-primary">PRISM</span>
                <span className="text-sm font-semibold tracking-tight text-brand">LOOP</span>
              </div>
              <span className="text-xs font-mono text-content-muted mt-0.5">
                {activeTab === 'premarket'
                  ? (isZh ? '盘前看板' : 'Pre-Market')
                  : (isZh ? '尾盘看板' : 'EoD Kanban')}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            {installPromptEvent && (
              <button
                type="button"
                onClick={handleInstallPwa}
                className="min-h-[44px] px-2.5 rounded-[4px] bg-brand hover:bg-brand-hover text-white text-xs font-semibold inline-flex items-center gap-1 cursor-pointer"
                title={isZh ? '安装到手机主屏幕' : 'Install to Home Screen'}
              >
                <Download className="w-3.5 h-3.5" />
                <span>{isZh ? '安装' : 'Install'}</span>
              </button>
            )}
            {/* Server Connection Status Pill */}
            <button
              type="button"
              onClick={() => {
                triggerHaptic();
                setServerModalOpen(true);
              }}
              className="min-h-[44px] px-2.5 rounded-[4px] border border-border-subtle bg-surface-subtle text-xs font-mono text-content-primary inline-flex items-center gap-1.5 cursor-pointer"
              title={isZh ? '服务器连接设置' : 'Server Connection Settings'}
            >
              <span className={`w-2 h-2 rounded-full ${serverDotClass}`} />
              <Server className="w-3.5 h-3.5 text-content-secondary" />
              <span className="hidden xs:inline">
                {connectionState === 'OK' && connectionLatencyMs !== null
                  ? `${connectionLatencyMs}ms`
                  : connectionState === 'UNCONFIGURED'
                  ? (isZh ? '未配置' : 'Setup')
                  : connectionState === 'OFFLINE'
                  ? (isZh ? '离线' : 'Offline')
                  : '...'}
              </span>
            </button>

            {/* Weekday Local 09:20 / 15:50 ET Reminders */}
            <button
              type="button"
              onClick={handleToggleReminders}
              className={`min-w-[44px] min-h-[44px] flex items-center justify-center rounded-[4px] border cursor-pointer ${
                localAlertsEnabled
                  ? 'border-brand-border bg-brand-bg/40 text-brand'
                  : 'border-border-subtle bg-surface-subtle text-content-secondary'
              }`}
              aria-label={isZh ? '本地交易提醒' : 'Local Trading Reminders'}
              title={isZh ? '开启/关闭 09:20 & 15:50 ET 本地提醒' : 'Toggle 09:20 & 15:50 ET Local Alerts'}
            >
              {localAlertsEnabled ? <Bell className="w-4 h-4" /> : <BellOff className="w-4 h-4" />}
            </button>

            {/* Language Cycle */}
            <button
              type="button"
              onClick={handleCycleLanguage}
              className="min-w-[44px] min-h-[44px] px-2 flex items-center justify-center gap-1 rounded-[4px] border border-border-subtle bg-surface-subtle text-xs font-mono text-content-primary cursor-pointer"
              aria-label="Toggle Language"
            >
              <Languages className="w-3.5 h-3.5 text-brand" />
              <span>{language === 'zh' ? '中' : language === 'hybrid' ? '双' : 'EN'}</span>
            </button>

            {/* Theme Toggle */}
            <button
              type="button"
              onClick={() => {
                triggerHaptic();
                toggleTheme();
              }}
              className="min-w-[44px] min-h-[44px] flex items-center justify-center rounded-[4px] border border-border-subtle bg-surface-subtle text-content-primary cursor-pointer"
              aria-label="Toggle Theme"
            >
              {isDark ? <Sun className="w-4 h-4 text-brand" /> : <Moon className="w-4 h-4 text-content-secondary" />}
            </button>
          </div>
        </div>
      </header>

      {/* Network / Server Banner */}
      {!isOnline && (
        <div className="bg-brand-bg/50 border-b border-brand-border px-3 py-2 text-xs text-content-primary flex items-center justify-center gap-2">
          <WifiOff className="w-4 h-4 text-brand shrink-0" />
          <span>{isZh ? '当前无网络连接 — 联网后自动恢复同步' : 'Offline — live signals will resume once connected'}</span>
        </div>
      )}

      {isOnline && (connectionState === 'UNCONFIGURED' || connectionState === 'OFFLINE' || connectionState === 'AUTH_REQUIRED') && (
        <div className="bg-warning-bg/40 border-b border-warning-border px-3 py-2.5 text-xs text-content-primary">
          <div className="max-w-3xl mx-auto flex items-center justify-between gap-2">
            <span>
              {connectionState === 'AUTH_REQUIRED'
                ? (isZh ? '此云端服务已启用令牌保护，请输入您的 API 访问令牌。' : 'This server is token-protected — enter your API Access Token to unlock.')
                : connectionState === 'UNCONFIGURED'
                ? (isZh ? '请先配置您的后端地址（云端 HTTPS 或 Tailscale）。' : 'Configure your backend URL (Cloud HTTPS or Tailscale) to load live data.')
                : (isZh ? '无法连接到已配置的后端服务器。' : 'Cannot reach configured backend server.')}
            </span>
            <button
              type="button"
              onClick={() => setServerModalOpen(true)}
              className="min-h-[36px] px-3 rounded-[4px] bg-brand text-white font-medium shrink-0 cursor-pointer"
            >
              {isZh ? '设置' : 'Configure'}
            </button>
          </div>
        </div>
      )}

      {/* Main Scrollable Content (Leaves room for fixed bottom tab bar) */}
      <main className="flex-1 w-full max-w-3xl mx-auto px-3 pt-4 pb-24">
        {activeTab === 'premarket' && (
          <Suspense
            fallback={
              <div className="prism-card p-8 text-center text-xs font-mono text-content-muted">
                {isZh ? '正在加载盘前看板...' : 'Loading Pre-Market Kanban...'}
              </div>
            }
          >
            <PreMarketView
              key={`pm-${reloadNonce}-${resumeTick}`}
              activeStrategy={activeQuantStrategy}
              onChangeStrategy={setActiveQuantStrategy}
              onSelectTicker={(sym) => handleDeferredV2Notice(sym)}
              onOpenWatchlist={() => handleDeferredV2Notice(isZh ? '持仓账本' : 'Watchlist')}
              onOpenEodKanban={() => handleSelectTab('toobusy')}
              onOpenDiscord={() => setDiscordModalOpen(true)}
            />
          </Suspense>
        )}

        {activeTab === 'toobusy' && (
          <Suspense
            fallback={
              <div className="prism-card p-8 text-center text-xs font-mono text-content-muted">
                {isZh ? '正在加载尾盘看板...' : 'Loading EoD Kanban...'}
              </div>
            }
          >
            <TooBusyView
              key={`tb-${reloadNonce}-${resumeTick}`}
              activeStrategy={activeQuantStrategy}
              onChangeStrategy={setActiveQuantStrategy}
            />
          </Suspense>
        )}
      </main>

      {/* Non-Blocking Toast */}
      {toastMsg && (
        <div className="fixed left-3 right-3 bottom-20 z-40 flex justify-center pointer-events-none">
          <div className="max-w-md px-4 py-2.5 rounded-[4px] bg-surface border border-border-ink shadow-xl text-xs text-content-primary text-center">
            {toastMsg}
          </div>
        </div>
      )}

      {/* Native-Style Bottom Navigation Bar (2 Scoped Tabs) */}
      <nav
        aria-label="Mobile Navigation"
        className="fixed bottom-0 left-0 right-0 z-30 bg-surface border-t border-border-strong prism-safe-bottom"
      >
        <div className="max-w-3xl mx-auto grid grid-cols-2">
          <button
            type="button"
            onClick={() => handleSelectTab('premarket')}
            aria-current={activeTab === 'premarket' ? 'page' : undefined}
            className={`min-h-[56px] flex flex-col items-center justify-center gap-1 text-xs font-medium transition-colors border-t-2 cursor-pointer ${
              activeTab === 'premarket'
                ? 'border-brand text-brand bg-brand-bg/20'
                : 'border-transparent text-content-muted hover:text-content-primary'
            }`}
          >
            <Sunrise className="w-5 h-5" />
            <span>{isZh ? '盘前看板 (09:20)' : 'Pre-Market'}</span>
          </button>

          <button
            type="button"
            onClick={() => handleSelectTab('toobusy')}
            aria-current={activeTab === 'toobusy' ? 'page' : undefined}
            className={`min-h-[56px] flex flex-col items-center justify-center gap-1 text-xs font-medium transition-colors border-t-2 cursor-pointer ${
              activeTab === 'toobusy'
                ? 'border-brand text-brand bg-brand-bg/20'
                : 'border-transparent text-content-muted hover:text-content-primary'
            }`}
          >
            <Timer className="w-5 h-5" />
            <span>{isZh ? '尾盘看板 (15:50)' : 'EoD Kanban'}</span>
          </button>
        </div>
      </nav>

      {/* Modals */}
      <ServerConnectionModal
        isOpen={serverModalOpen}
        onClose={() => setServerModalOpen(false)}
        onConnected={() => {
          setReloadNonce((n) => n + 1);
          showToast(isZh ? '服务器已保存并刷新行情' : 'Server saved — refreshing live signals');
        }}
        isZh={isZh}
      />

      {discordModalOpen && (
        <Suspense fallback={null}>
          <DiscordAlertSettingsModal
            isOpen={discordModalOpen}
            onClose={() => setDiscordModalOpen(false)}
          />
        </Suspense>
      )}
    </div>
  );
};
