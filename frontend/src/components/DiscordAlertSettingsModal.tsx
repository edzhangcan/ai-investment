import React, { useState, useEffect } from 'react';
import {
  X,
  Bell,
  Send,
  CheckCircle2,
  Radio,
  RefreshCw,
  TrendingUp,
  ShieldAlert,
  Clock,
  Sunrise,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { QuantStrategyProfile } from '../types';
import { QUANT_STRATEGY_OPTIONS } from './QuantStrategySwitcher';
import {
  fetchPushAlertConfig,
  savePushAlertConfig,
  testDiscordWebhook,
  testBundledBuyAlert,
  testSellDangerAlert,
  testEodKanbanAlert,
  testPreMarketAlert,
} from '../api/client';

interface DiscordAlertSettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfigSaved?: () => void;
  activeStrategy?: QuantStrategyProfile;
}

export const DiscordAlertSettingsModal: React.FC<DiscordAlertSettingsModalProps> = ({
  isOpen,
  onClose,
  onConfigSaved,
  activeStrategy,
}) => {
  const { language, t } = useLanguage();
  const isZh = language === 'zh';

  const [webhookUrl, setWebhookUrl] = useState('');
  const [isEnabled, setIsEnabled] = useState(false);
  const [enableBuyAlerts, setEnableBuyAlerts] = useState(true);
  const [enableExitAlerts, setEnableExitAlerts] = useState(true);
  const [enableEodKanbanAlerts, setEnableEodKanbanAlerts] = useState(true);
  const [eodKanbanMode, setEodKanbanMode] = useState<'DAILY_1550' | 'CHANGE_ONLY'>('DAILY_1550');
  const [eodKanbanMarket, setEodKanbanMarket] = useState<'US' | 'CA' | 'BOTH'>('US');
  const [enablePreMarketAlerts, setEnablePreMarketAlerts] = useState(true);
  const [preMarketMode, setPreMarketMode] = useState<'DAILY_0920' | 'HIGH_RISK_ONLY'>('DAILY_0920');
  const [preMarketMarket, setPreMarketMarket] = useState<'US' | 'CA' | 'BOTH'>('US');
  const [activeStrategyProfile, setActiveStrategyProfile] = useState<QuantStrategyProfile>(activeStrategy || 'PRISM_SHIELD_2X');

  const [isLoading, setIsLoading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [activeTest, setActiveTest] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isOpen) onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!isOpen) return;
    loadConfig();
  }, [isOpen]);

  const loadConfig = async () => {
    setIsLoading(true);
    try {
      const data = await fetchPushAlertConfig();
      setWebhookUrl(data.discord_webhook_url || '');
      setIsEnabled(Boolean(data.is_discord_enabled));
      setEnableBuyAlerts(data.enable_buy_alerts !== false);
      setEnableExitAlerts(data.enable_exit_alerts !== false);
      setEnableEodKanbanAlerts(data.enable_eod_kanban_alerts !== false);
      setEodKanbanMode(data.eod_kanban_mode === 'CHANGE_ONLY' ? 'CHANGE_ONLY' : 'DAILY_1550');
      setEodKanbanMarket(
        data.eod_kanban_market === 'CA' || data.eod_kanban_market === 'BOTH'
          ? data.eod_kanban_market
          : 'US'
      );
      setEnablePreMarketAlerts(data.enable_premarket_alerts !== false);
      setPreMarketMode(data.premarket_mode === 'HIGH_RISK_ONLY' ? 'HIGH_RISK_ONLY' : 'DAILY_0920');
      setPreMarketMarket(
        data.premarket_market === 'CA' || data.premarket_market === 'BOTH'
          ? data.premarket_market
          : 'US'
      );
      if (
        data.active_strategy_profile === 'PRISM_SHIELD_2X' ||
        data.active_strategy_profile === 'TOO_BUSY_3X_GROWTH' ||
        data.active_strategy_profile === 'CORE_1X_DEFENSIVE' ||
        data.active_strategy_profile === 'MULTI_ASSET_1X_CONSERVATIVE'
      ) {
        setActiveStrategyProfile(data.active_strategy_profile);
      } else if (activeStrategy) {
        setActiveStrategyProfile(activeStrategy);
      }
    } catch (e) {
      console.warn('Failed to load Discord push alert config:', e);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSave = async () => {
    setIsSaving(true);
    setToastMessage(null);
    try {
      await savePushAlertConfig({
        discord_webhook_url: webhookUrl,
        is_discord_enabled: isEnabled,
        enable_buy_alerts: enableBuyAlerts,
        enable_exit_alerts: enableExitAlerts,
        enable_eod_kanban_alerts: enableEodKanbanAlerts,
        eod_kanban_mode: eodKanbanMode,
        eod_kanban_market: eodKanbanMarket,
        enable_premarket_alerts: enablePreMarketAlerts,
        premarket_mode: preMarketMode,
        premarket_market: preMarketMarket,
        active_strategy_profile: activeStrategyProfile,
      });
      setToastMessage({ type: 'success', text: t.discordSavedSuccess });
      if (onConfigSaved) onConfigSaved();
      setTimeout(() => setToastMessage(null), 4000);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Unknown error';
      setToastMessage({ type: 'error', text: `${t.discordSaveFailed} ${msg}` });
    } finally {
      setIsSaving(false);
    }
  };

  const handleRunTest = async (testType: 'conn' | 'buy' | 'sell' | 'eod' | 'premarket') => {
    if (!webhookUrl.trim()) {
      setToastMessage({ type: 'error', text: t.discordEnterUrlFirst });
      return;
    }

    const activeLang = language === 'zh' ? 'zh' : 'en';
    setActiveTest(testType);
    setToastMessage(null);

    try {
      let res;
      if (testType === 'conn') {
        res = await testDiscordWebhook(webhookUrl, activeLang);
      } else if (testType === 'buy') {
        res = await testBundledBuyAlert(webhookUrl, activeLang);
      } else if (testType === 'sell') {
        res = await testSellDangerAlert(webhookUrl, activeLang);
      } else if (testType === 'eod') {
        res = await testEodKanbanAlert(webhookUrl, eodKanbanMarket, activeLang, undefined, activeStrategyProfile);
      } else {
        res = await testPreMarketAlert(webhookUrl, preMarketMarket, activeLang, undefined, activeStrategyProfile);
      }

      const isSuccess = Boolean(res && (res.status === 'ok' || res.success === true || res.details?.success));
      if (isSuccess) {
        const msg =
          testType === 'conn'
            ? t.discordConnTestSuccess
            : testType === 'buy'
            ? t.discordBuySuccess
            : testType === 'sell'
            ? t.discordSellSuccess
            : testType === 'eod'
            ? t.discordEodSuccess
            : t.discordPreMarketSuccess;
        setToastMessage({ type: 'success', text: msg });
      } else {
        setToastMessage({
          type: 'error',
          text: `${t.discordDispatchFailed} ${res?.error || res?.detail || 'Unknown error'}`,
        });
      }
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Unknown error';
      setToastMessage({ type: 'error', text: `${t.discordDispatchFailed} ${msg}` });
    } finally {
      setActiveTest(null);
      setTimeout(() => setToastMessage(null), 5000);
    }
  };

  if (!isOpen) return null;

  const isConfigured = Boolean(webhookUrl.trim() && webhookUrl.startsWith('http'));

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 animate-fade-in"
      role="dialog"
      aria-modal="true"
      aria-labelledby="discord-modal-title"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div className="relative w-full max-w-2xl prism-modal-content p-6 md:p-7 overflow-hidden max-h-[90vh] overflow-y-auto z-10 transition-colors duration-150">
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b-2 border-border-ink mb-5">
          <div className="flex items-center gap-3">
            <div className="p-2.5 prism-badge-brand rounded-[4px]">
              <Bell className="w-5 h-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 id="discord-modal-title" className="text-lg font-semibold text-content-primary font-editorial">
                  {t.discordModalTitle}
                </h2>
                <span className="prism-badge-brand flex items-center gap-1">
                  <Radio className="w-3 h-3 text-brand" />
                  <span>{t.discordDirectWebhookBadge}</span>
                </span>
              </div>
              <p className="text-xs text-content-muted mt-0.5">
                {t.discordModalSubtitle}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close Discord Settings"
            className="p-2 text-content-muted hover:text-content-primary hover:bg-surface-subtle rounded-[4px] transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Toast Feedback */}
        {toastMessage && (
          <div
            className={`mb-5 p-3 rounded-[4px] text-xs font-semibold border flex items-center gap-2 ${
              toastMessage.type === 'success' ? 'prism-badge-positive' : 'prism-badge-negative'
            }`}
          >
            <span>{toastMessage.text}</span>
          </div>
        )}

        {isLoading ? (
          <div className="py-12 flex flex-col items-center gap-2 text-xs text-content-muted">
            <RefreshCw className="w-5 h-5 animate-spin text-brand" />
            <span>{isZh ? '加载 Discord 推送配置中...' : 'Loading Discord alert settings...'}</span>
          </div>
        ) : (
          <div className="space-y-5">
            {/* Webhook Setup + Master Switch */}
            <div className="prism-surface-subtle p-4 space-y-4">
              <div className="flex items-center justify-between text-xs">
                <span className="text-content-secondary font-medium">{t.discordChannelStatus}</span>
                <span
                  className={`px-2.5 py-1 rounded-[4px] font-semibold font-mono ${
                    isConfigured && isEnabled ? 'prism-badge-positive' : 'prism-badge-neutral'
                  }`}
                >
                  {isConfigured && isEnabled ? t.discordConnected : t.discordNotConfigured}
                </span>
              </div>

              <div>
                <label className="block text-xs font-semibold text-content-primary mb-1.5">
                  {t.discordWebhookInputLabel}
                </label>
                <input
                  type="text"
                  value={webhookUrl}
                  onChange={(e) => setWebhookUrl(e.target.value)}
                  placeholder="https://discord.com/api/webhooks/123456789/AbCdEfGh..."
                  className="w-full bg-surface border border-border-subtle rounded-[4px] px-3.5 py-2 text-xs text-content-primary placeholder:text-content-muted focus:outline-none focus:border-brand transition-colors font-mono"
                />
                <p className="text-xs text-content-muted mt-1.5 font-editorial">
                  {t.discordGuideStep1} {t.discordGuideStep2} {t.discordGuideStep3}
                </p>
              </div>

              <div className="flex items-center justify-between pt-3 border-t border-border-subtle gap-4">
                <div>
                  <div className="text-xs font-semibold text-content-primary">{t.discordEnableToggleTitle}</div>
                  <div className="text-xs text-content-muted font-editorial mt-0.5">{t.discordEnableToggleDesc}</div>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={isEnabled}
                  onClick={() => setIsEnabled((prev) => !prev)}
                  className={`w-12 h-6 rounded-full transition-colors relative p-1 cursor-pointer shrink-0 ${
                    isEnabled ? 'bg-positive' : 'bg-surface border border-border-subtle'
                  }`}
                >
                  <div
                    className={`w-4 h-4 rounded-full bg-white transition-transform ${
                      isEnabled ? 'translate-x-6' : 'translate-x-0'
                    }`}
                  />
                </button>
              </div>
            </div>

            {/* 4 High-Signal Action Channels */}
            <div className="space-y-3">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <span className="text-xs font-semibold text-content-primary uppercase tracking-wider flex items-center gap-1.5">
                  <Send className="w-3.5 h-3.5 text-brand" />
                  <span>{t.discordTestChannelsTitle}</span>
                </span>
                <span className="text-xs text-content-muted">{t.discordTestChannelsSub}</span>
              </div>

              {/* Channel 1: Watchlist Right-Side Buy-In */}
              <div className="prism-card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <TrendingUp className="w-4 h-4 text-positive shrink-0" />
                    <span className="text-xs font-semibold text-content-primary">{t.discordTestBuyBtn}</span>
                    <span className={enableBuyAlerts ? 'prism-badge-positive' : 'prism-badge-neutral'}>
                      {enableBuyAlerts ? (isZh ? '开启' : 'Active') : (isZh ? '暂停' : 'Muted')}
                    </span>
                  </div>
                  <p className="text-xs text-content-secondary font-editorial">
                    {isZh
                      ? '当自选股跌入目标买入价/95%买点上限且趋势确认处于右侧击球区时，附带 DCF 安全边际与 2%–4% 试仓建议合并推送。'
                      : 'Fires when a Watchlist stock enters Target Buy / 95% ceiling with Right-Side momentum, including DCF MoS % & 2%–4% starter sizing.'}
                  </p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => setEnableBuyAlerts((p) => !p)}
                    className={`px-2.5 py-1.5 rounded-[4px] text-xs font-semibold border cursor-pointer transition-colors ${
                      enableBuyAlerts
                        ? 'bg-positive-bg border-positive-border text-positive-text'
                        : 'bg-surface-subtle border-border-subtle text-content-muted'
                    }`}
                  >
                    {enableBuyAlerts ? 'ON' : 'OFF'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleRunTest('buy')}
                    disabled={Boolean(activeTest) || !isConfigured}
                    className="px-3 py-1.5 bg-surface hover:bg-surface-subtle border border-border-subtle hover:border-positive text-positive rounded-[4px] text-xs font-semibold transition-colors flex items-center gap-1.5 disabled:opacity-40 cursor-pointer"
                  >
                    {activeTest === 'buy' ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                    <span>{isZh ? '测试预览' : 'Preview'}</span>
                  </button>
                </div>
              </div>

              {/* Channel 2: Holdings Exit & Profit Guard */}
              <div className="prism-card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <ShieldAlert className="w-4 h-4 text-brand shrink-0" />
                    <span className="text-xs font-semibold text-content-primary">{t.discordTestSellBtn}</span>
                    <span className={enableExitAlerts ? 'prism-badge-positive' : 'prism-badge-neutral'}>
                      {enableExitAlerts ? (isZh ? '开启' : 'Active') : (isZh ? '暂停' : 'Muted')}
                    </span>
                  </div>
                  <p className="text-xs text-content-secondary font-editorial">
                    {isZh
                      ? '全面监控已持仓标的：跌破 200D 均线证伪底线、触及 -7% 硬止损或到达自定义止盈目标价时，附带股数与浮盈亏强制提醒。'
                      : 'Monitors Holdings across all 3 exit triggers: 200D SMA falsification breach, -7% hard stop-loss, and Profit Target ceiling with live P&L.'}
                  </p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => setEnableExitAlerts((p) => !p)}
                    className={`px-2.5 py-1.5 rounded-[4px] text-xs font-semibold border cursor-pointer transition-colors ${
                      enableExitAlerts
                        ? 'bg-positive-bg border-positive-border text-positive-text'
                        : 'bg-surface-subtle border-border-subtle text-content-muted'
                    }`}
                  >
                    {enableExitAlerts ? 'ON' : 'OFF'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleRunTest('sell')}
                    disabled={Boolean(activeTest) || !isConfigured}
                    className="px-3 py-1.5 bg-surface hover:bg-surface-subtle border border-border-subtle hover:border-brand text-brand rounded-[4px] text-xs font-semibold transition-colors flex items-center gap-1.5 disabled:opacity-40 cursor-pointer"
                  >
                    {activeTest === 'sell' ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                    <span>{isZh ? '测试预览' : 'Preview'}</span>
                  </button>
                </div>
              </div>

              <div className="prism-card p-3.5 space-y-2">
                <span className="text-xs font-semibold text-content-primary block">
                  {isZh ? '盘前 & 尾盘推送绑定主策略档案 (Channel 3 & 4)' : 'Quant Strategy Profile for Scheduled Pre-Market & EOD Alerts'}
                </span>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-1.5 bg-surface-subtle p-1 rounded-[4px] border border-border-subtle text-xs">
                  {QUANT_STRATEGY_OPTIONS.map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => setActiveStrategyProfile(opt.id)}
                      className={`py-1.5 px-2 rounded-[4px] font-medium cursor-pointer transition-colors ${
                        activeStrategyProfile === opt.id
                          ? 'bg-brand text-white'
                          : 'text-content-secondary hover:text-content-primary'
                      }`}
                    >
                      {isZh ? opt.titleZh : opt.titleEn}
                    </button>
                  ))}
                </div>
              </div>

              {/* Channel 3: EOD Kanban 15:50 EST Signal */}
              <div className="prism-card p-4 space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <Clock className="w-4 h-4 text-warning shrink-0" />
                      <span className="text-xs font-semibold text-content-primary">{t.discordTestEodBtn}</span>
                      <span className={enableEodKanbanAlerts ? 'prism-badge-positive' : 'prism-badge-neutral'}>
                        {enableEodKanbanAlerts ? '15:50 ET' : (isZh ? '暂停' : 'Muted')}
                      </span>
                    </div>
                    <p className="text-xs text-content-secondary font-editorial">
                      {isZh
                        ? '美股交易日美东时间 15:50–15:59 自动校准夏令时推送，含 TQQQ/SGOV 目标比例、10D 波动率及 S1–S7 生效规则。'
                        : 'Timezone-aware Mon–Fri 15:50–15:59 America/New_York dispatch with TQQQ/SGOV or HQU/CASH target weights & ^NDX telemetry.'}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => setEnableEodKanbanAlerts((p) => !p)}
                      className={`px-2.5 py-1.5 rounded-[4px] text-xs font-semibold border cursor-pointer transition-colors ${
                        enableEodKanbanAlerts
                          ? 'bg-positive-bg border-positive-border text-positive-text'
                          : 'bg-surface-subtle border-border-subtle text-content-muted'
                      }`}
                    >
                      {enableEodKanbanAlerts ? 'ON' : 'OFF'}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleRunTest('eod')}
                      disabled={Boolean(activeTest) || !isConfigured}
                      className="px-3 py-1.5 bg-surface hover:bg-surface-subtle border border-border-subtle hover:border-warning text-warning-text rounded-[4px] text-xs font-semibold transition-colors flex items-center gap-1.5 disabled:opacity-40 cursor-pointer"
                    >
                      {activeTest === 'eod' ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                      <span>{isZh ? '测试预览' : 'Preview'}</span>
                    </button>
                  </div>
                </div>

                {/* Cadence + Jurisdiction Controls */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-3 border-t border-border-subtle text-xs">
                  <div>
                    <span className="text-xs text-content-muted font-medium block mb-1.5">
                      {isZh ? '推送频率 (Cadence)' : 'Dispatch Cadence'}
                    </span>
                    <div className="grid grid-cols-2 gap-1 bg-surface-subtle p-1 rounded-[4px] border border-border-subtle">
                      <button
                        type="button"
                        onClick={() => setEodKanbanMode('DAILY_1550')}
                        className={`py-1 px-2 rounded-[4px] font-medium cursor-pointer transition-colors ${
                          eodKanbanMode === 'DAILY_1550'
                            ? 'bg-brand text-white'
                            : 'text-content-secondary hover:text-content-primary'
                        }`}
                      >
                        {isZh ? '每日 15:50 检查' : 'Daily 15:50 Check'}
                      </button>
                      <button
                        type="button"
                        onClick={() => setEodKanbanMode('CHANGE_ONLY')}
                        className={`py-1 px-2 rounded-[4px] font-medium cursor-pointer transition-colors ${
                          eodKanbanMode === 'CHANGE_ONLY'
                            ? 'bg-brand text-white'
                            : 'text-content-secondary hover:text-content-primary'
                        }`}
                      >
                        {isZh ? '仅调仓变化时' : 'Weight Change Only'}
                      </button>
                    </div>
                  </div>

                  <div>
                    <span className="text-xs text-content-muted font-medium block mb-1.5">
                      {isZh ? '包含账户标的 (Vehicles)' : 'Target Vehicles'}
                    </span>
                    <div className="grid grid-cols-3 gap-1 bg-surface-subtle p-1 rounded-[4px] border border-border-subtle font-mono">
                      {(['US', 'CA', 'BOTH'] as const).map((mkt) => (
                        <button
                          key={mkt}
                          type="button"
                          onClick={() => setEodKanbanMarket(mkt)}
                          className={`py-1 px-2 rounded-[4px] font-medium cursor-pointer transition-colors ${
                            eodKanbanMarket === mkt
                              ? 'bg-brand text-white'
                              : 'text-content-secondary hover:text-content-primary'
                          }`}
                        >
                          {mkt === 'US' ? 'US' : mkt === 'CA' ? 'CA' : 'US+CA'}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              </div>

              {/* Channel 4: Pre-Market Kanban 09:20 EST Briefing */}
              <div className="prism-card p-4 space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <Sunrise className="w-4 h-4 text-brand shrink-0" />
                      <span className="text-xs font-semibold text-content-primary">{t.discordTestPreMarketBtn}</span>
                      <span className={enablePreMarketAlerts ? 'prism-badge-positive' : 'prism-badge-neutral'}>
                        {enablePreMarketAlerts ? '09:20 ET' : (isZh ? '暂停' : 'Muted')}
                      </span>
                    </div>
                    <p className="text-xs text-content-secondary font-editorial">
                      {isZh
                        ? '非节假日交易日美东 09:20–09:29 推送全球隔夜温度、TQQQ 与持仓预测区间、财报及宏观风险日历，并同步写入站内消息中心。'
                        : 'Non-holiday Mon–Fri 09:20–09:29 ET dispatch with global temperature, TQQQ & Holdings ranges, calendar risks, and In-App ledger sync.'}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => setEnablePreMarketAlerts((p) => !p)}
                      className={`px-2.5 py-1.5 rounded-[4px] text-xs font-semibold border cursor-pointer transition-colors ${
                        enablePreMarketAlerts
                          ? 'bg-positive-bg border-positive-border text-positive-text'
                          : 'bg-surface-subtle border-border-subtle text-content-muted'
                      }`}
                    >
                      {enablePreMarketAlerts ? 'ON' : 'OFF'}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleRunTest('premarket')}
                      disabled={Boolean(activeTest) || !isConfigured}
                      className="px-3 py-1.5 bg-surface hover:bg-surface-subtle border border-border-subtle hover:border-brand text-brand rounded-[4px] text-xs font-semibold transition-colors flex items-center gap-1.5 disabled:opacity-40 cursor-pointer"
                    >
                      {activeTest === 'premarket' ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                      <span>{isZh ? '测试预览' : 'Preview'}</span>
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-3 border-t border-border-subtle text-xs">
                  <div>
                    <span className="text-xs text-content-muted font-medium block mb-1.5">
                      {isZh ? '推送策略 (Mode)' : 'Dispatch Mode'}
                    </span>
                    <div className="grid grid-cols-2 gap-1 bg-surface-subtle p-1 rounded-[4px] border border-border-subtle">
                      <button
                        type="button"
                        onClick={() => setPreMarketMode('DAILY_0920')}
                        className={`py-1 px-2 rounded-[4px] font-medium cursor-pointer transition-colors ${
                          preMarketMode === 'DAILY_0920'
                            ? 'bg-brand text-white'
                            : 'text-content-secondary hover:text-content-primary'
                        }`}
                      >
                        {isZh ? '每日 09:20 简报' : 'Daily 09:20 ET'}
                      </button>
                      <button
                        type="button"
                        onClick={() => setPreMarketMode('HIGH_RISK_ONLY')}
                        className={`py-1 px-2 rounded-[4px] font-medium cursor-pointer transition-colors ${
                          preMarketMode === 'HIGH_RISK_ONLY'
                            ? 'bg-brand text-white'
                            : 'text-content-secondary hover:text-content-primary'
                        }`}
                      >
                        {isZh ? '仅高风险警戒时' : 'High-Risk Only'}
                      </button>
                    </div>
                  </div>

                  <div>
                    <span className="text-xs text-content-muted font-medium block mb-1.5">
                      {isZh ? '涵盖市场 (Markets)' : 'Target Market'}
                    </span>
                    <div className="grid grid-cols-3 gap-1 bg-surface-subtle p-1 rounded-[4px] border border-border-subtle font-mono">
                      {(['US', 'CA', 'BOTH'] as const).map((mkt) => (
                        <button
                          key={mkt}
                          type="button"
                          onClick={() => setPreMarketMarket(mkt)}
                          className={`py-1 px-2 rounded-[4px] font-medium cursor-pointer transition-colors ${
                            preMarketMarket === mkt
                              ? 'bg-brand text-white'
                              : 'text-content-secondary hover:text-content-primary'
                          }`}
                        >
                          {mkt === 'US' ? 'US' : mkt === 'CA' ? 'CA' : 'US+CA'}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Footer Action Buttons */}
            <div className="flex items-center justify-between pt-4 border-t border-border-subtle">
              <button
                type="button"
                onClick={() => handleRunTest('conn')}
                disabled={Boolean(activeTest) || !isConfigured}
                className="px-3.5 py-2 bg-surface border border-border-subtle hover:border-brand text-brand rounded-[4px] text-xs font-semibold transition-colors flex items-center gap-1.5 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
              >
                {activeTest === 'conn' ? (
                  <RefreshCw className="w-3.5 h-3.5 animate-spin text-brand" />
                ) : (
                  <Send className="w-3.5 h-3.5 text-brand" />
                )}
                <span>{t.discordConnTestBtn}</span>
              </button>

              <button
                type="button"
                onClick={handleSave}
                disabled={isSaving}
                className="px-5 py-2.5 bg-brand hover:bg-brand-hover text-white font-semibold rounded-[4px] text-xs transition-colors flex items-center gap-1.5 disabled:opacity-50 cursor-pointer"
              >
                {isSaving ? (
                  <RefreshCw className="w-4 h-4 animate-spin" />
                ) : (
                  <CheckCircle2 className="w-4 h-4" />
                )}
                <span>{isSaving ? t.discordSavingBtn : t.discordSaveConfigBtn}</span>
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
