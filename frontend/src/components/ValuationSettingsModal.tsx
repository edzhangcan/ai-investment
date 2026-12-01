import React, { useState, useEffect } from 'react';
import {
  X,
  Sliders,
  CheckCircle2,
  RefreshCw,
  ShieldCheck,
  TrendingDown,
  AlertCircle,
  RotateCcw,
  Info,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { ValuationTickerOverride } from '../types';
import {
  fetchValuationAlertSettings,
  saveValuationAlertSettings,
  resetValuationAlertSettings,
} from '../api/client';

interface ValuationSettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSettingsSaved?: () => void;
}

export const ValuationSettingsModal: React.FC<ValuationSettingsModalProps> = ({
  isOpen,
  onClose,
  onSettingsSaved,
}) => {
  const { t, language } = useLanguage();
  const isZh = language === 'zh';

  const [globalMos, setGlobalMos] = useState<number>(15.0);
  const [anchorMode, setAnchorMode] = useState<string>('adaptive_balanced');
  // Preserve existing per-ticker overrides in ValuationAlertSettingsDB (Guardrail G-03)
  const [tickerOverrides, setTickerOverrides] = useState<Record<string, ValuationTickerOverride>>({});

  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [isSaving, setIsSaving] = useState<boolean>(false);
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
    loadSettings();
  }, [isOpen]);

  const loadSettings = async () => {
    setIsLoading(true);
    try {
      const settingsData = await fetchValuationAlertSettings();
      if (settingsData) {
        setGlobalMos(settingsData.global_mos_pct ?? 15.0);
        setAnchorMode(settingsData.technical_anchor_mode ?? 'adaptive_balanced');
        setTickerOverrides(settingsData.ticker_overrides ?? {});
      }
    } catch (e) {
      console.warn('Failed to load valuation settings:', e);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSave = async () => {
    setIsSaving(true);
    setToastMessage(null);
    try {
      await saveValuationAlertSettings({
        global_mos_pct: globalMos,
        technical_anchor_mode: anchorMode,
        ticker_overrides: tickerOverrides,
      });
      setToastMessage({ type: 'success', text: t.settingsSavedSuccess });
      if (onSettingsSaved) onSettingsSaved();
      setTimeout(() => setToastMessage(null), 3500);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Unknown error';
      setToastMessage({ type: 'error', text: `${t.settingsSaveFailed} ${msg}` });
    } finally {
      setIsSaving(false);
    }
  };

  const handleReset = async () => {
    if (!window.confirm(t.settingsResetConfirm)) return;
    setIsSaving(true);
    setToastMessage(null);
    try {
      const res = await resetValuationAlertSettings();
      if (res?.settings) {
        setGlobalMos(res.settings.global_mos_pct ?? 15.0);
        setAnchorMode(res.settings.technical_anchor_mode ?? 'adaptive_balanced');
        setTickerOverrides(res.settings.ticker_overrides ?? {});
      }
      setToastMessage({ type: 'success', text: t.settingsResetSuccess });
      if (onSettingsSaved) onSettingsSaved();
      setTimeout(() => setToastMessage(null), 3500);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Unknown error';
      setToastMessage({ type: 'error', text: `${t.settingsSaveFailed} ${msg}` });
    } finally {
      setIsSaving(false);
    }
  };

  if (!isOpen) return null;

  const overridesCount = Object.keys(tickerOverrides).length;

  const getMosPresetLabel = (val: number) => {
    if (val <= 12.0) return t.settingsMosAggressive;
    if (val <= 17.5) return t.settingsMosBalanced;
    if (val <= 24.5) return t.settingsMosConservative;
    return t.settingsMosDeepValue;
  };

  const getMosBadgeColor = (val: number) => {
    if (val <= 12.0) return 'prism-badge-warning';
    if (val <= 17.5) return 'prism-badge-neutral';
    if (val <= 24.5) return 'prism-badge-positive';
    return 'prism-badge-brand';
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-5 bg-black/60 animate-in fade-in duration-150"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="valuation-settings-title"
        className="relative w-full max-w-3xl max-h-[90vh] prism-modal-content flex flex-col overflow-hidden text-content-primary opacity-100 z-50 transition-colors"
      >
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-5 border-b-2 border-border-ink bg-surface-subtle">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-[4px] bg-brand-bg text-brand border border-brand-border">
              <Sliders className="w-5 h-5" />
            </div>
            <div>
              <h2 id="valuation-settings-title" className="text-base sm:text-lg font-semibold tracking-tight text-content-primary font-editorial">
                {t.settingsModalTitle}
              </h2>
              <p className="text-xs text-content-muted mt-0.5">
                {t.settingsTabGlobal}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close settings"
            className="p-2 text-content-muted hover:text-content-primary hover:bg-surface rounded-[4px] transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body: Global Margin of Safety & Anchor Mode */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {isLoading ? (
            <div className="flex flex-col items-center justify-center py-16 gap-3 text-content-muted">
              <RefreshCw className="w-6 h-6 animate-spin text-brand" />
              <span className="text-xs font-semibold">Loading global valuation calibration...</span>
            </div>
          ) : (
            <>
              {/* 1. Global Margin of Safety Slider */}
              <div className="prism-card p-5 space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <ShieldCheck className="w-4 h-4 text-brand" />
                      <h3 className="text-sm font-semibold text-content-primary font-editorial">
                        {t.settingsGlobalMosTitle}
                      </h3>
                    </div>
                    <p className="text-xs text-content-muted mt-1 max-w-xl font-editorial">
                      {t.settingsGlobalMosSubtitle}
                    </p>
                  </div>
                  <div className={`px-3 py-1.5 rounded-[4px] border text-xs font-mono font-semibold shrink-0 flex items-center gap-2 ${getMosBadgeColor(globalMos)}`}>
                    <span className="text-sm">{globalMos.toFixed(1)}%</span>
                    <span className="text-xs font-medium opacity-80">({getMosPresetLabel(globalMos)})</span>
                  </div>
                </div>

                <div className="space-y-2 pt-1">
                  <input
                    type="range"
                    min="10.0"
                    max="30.0"
                    step="0.5"
                    value={globalMos}
                    onChange={(e) => setGlobalMos(parseFloat(e.target.value))}
                    className="w-full h-2.5 bg-surface-subtle border border-border-subtle rounded-[4px] appearance-none cursor-pointer accent-brand"
                  />
                  <div className="flex justify-between text-xs font-mono font-medium text-content-muted px-1">
                    <span>10% Aggressive</span>
                    <span>15% Standard</span>
                    <span>20% Conservative</span>
                    <span>30% Deep Value</span>
                  </div>
                </div>

                <div className="flex items-center gap-2 flex-wrap pt-1">
                  <span className="text-xs font-medium text-content-muted mr-1">Presets:</span>
                  {[
                    { label: '10.0% (Aggressive)', val: 10.0 },
                    { label: '15.0% (Standard)', val: 15.0 },
                    { label: '20.0% (Conservative)', val: 20.0 },
                    { label: '30.0% (Graham Value)', val: 30.0 },
                  ].map((p) => (
                    <button
                      type="button"
                      key={p.val}
                      onClick={() => setGlobalMos(p.val)}
                      className={`px-2.5 py-1 rounded-[4px] text-xs font-mono font-semibold transition-colors cursor-pointer ${
                        globalMos === p.val
                          ? 'bg-brand text-white'
                          : 'bg-surface-subtle hover:bg-surface text-content-secondary border border-border-subtle'
                      }`}
                    >
                      {p.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* 2. Technical Pullback Anchor Mode */}
              <div className="prism-card p-5 space-y-4">
                <div>
                  <div className="flex items-center gap-2">
                    <TrendingDown className="w-4 h-4 text-brand" />
                    <h3 className="text-sm font-semibold text-content-primary font-editorial">
                      {t.settingsAnchorModeTitle}
                    </h3>
                  </div>
                  <p className="text-xs text-content-muted mt-1 max-w-xl font-editorial">
                    {t.settingsAnchorModeSubtitle}
                  </p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  {[
                    {
                      id: 'adaptive_balanced',
                      title: t.settingsAnchorAdaptive,
                      desc: t.settingsAnchorAdaptiveDesc,
                      tag: isZh ? '默认推荐' : 'Recommended for Most Users',
                      tagClass: 'text-brand',
                    },
                    {
                      id: 'strict_200d',
                      title: t.settingsAnchorStrict,
                      desc: t.settingsAnchorStrictDesc,
                      tag: isZh ? '极致防守' : 'Max Drawdown Protection',
                      tagClass: 'text-warning-text',
                    },
                    {
                      id: 'tactical_pullback',
                      title: t.settingsAnchorTactical,
                      desc: t.settingsAnchorTacticalDesc,
                      tag: isZh ? '强势复利捕捉' : 'Momentum Growth Compounders',
                      tagClass: 'text-positive',
                    },
                  ].map((mode) => (
                    <div
                      key={mode.id}
                      role="button"
                      tabIndex={0}
                      onClick={() => setAnchorMode(mode.id)}
                      onKeyDown={(e) => e.key === 'Enter' && setAnchorMode(mode.id)}
                      className={`p-4 rounded-[6px] border transition-colors cursor-pointer flex flex-col justify-between ${
                        anchorMode === mode.id
                          ? 'bg-brand-bg border-brand'
                          : 'bg-surface hover:bg-surface-subtle border-border-subtle'
                      }`}
                    >
                      <div>
                        <div className="flex items-center justify-between mb-2">
                          <span className="text-xs font-semibold text-content-primary">{mode.title}</span>
                          {anchorMode === mode.id && <CheckCircle2 className="w-4 h-4 text-brand shrink-0" />}
                        </div>
                        <p className="text-xs text-content-muted leading-relaxed font-editorial">{mode.desc}</p>
                      </div>
                      <span className={`text-xs font-semibold mt-3 block ${mode.tagClass}`}>{mode.tag}</span>
                    </div>
                  ))}
                </div>
              </div>

              {/* 3. Guidance + Inline Overrides Location Note */}
              <div className="prism-surface-subtle p-4 flex items-start gap-3">
                <Info className="w-5 h-5 text-brand shrink-0 mt-0.5" />
                <div className="space-y-1 text-xs">
                  <h4 className="font-semibold text-content-primary">{t.settingsTradeoffNoticeTitle}</h4>
                  <p className="text-content-muted leading-relaxed font-editorial">{t.settingsTradeoffNoticeDesc}</p>
                  <p className="text-content-secondary font-medium pt-1">
                    {isZh
                      ? `个股专属买卖提醒覆盖价（当前 ${overridesCount} 条）现在可直接在「自选股与价格预警」全屏页面行内编辑，保存此处全局参数不会清空个股覆盖设置。`
                      : `Per-stock buy/sell price overrides (${overridesCount} active) are now edited directly inline inside the Watchlist & Price Alerts workspace. Saving global settings here preserves all overrides.`}
                  </p>
                </div>
              </div>
            </>
          )}
        </div>

        {/* Toast */}
        {toastMessage && (
          <div
            className={`mx-6 mb-3 px-4 py-2.5 rounded-[4px] border text-xs font-semibold flex items-center justify-between ${
              toastMessage.type === 'success' ? 'prism-badge-positive' : 'prism-badge-negative'
            }`}
          >
            <div className="flex items-center gap-2">
              {toastMessage.type === 'success' ? (
                <CheckCircle2 className="w-4 h-4 shrink-0" />
              ) : (
                <AlertCircle className="w-4 h-4 shrink-0" />
              )}
              <span>{toastMessage.text}</span>
            </div>
            <button type="button" onClick={() => setToastMessage(null)} className="cursor-pointer opacity-70 hover:opacity-100">
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )}

        {/* Footer */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3 px-6 py-4 border-t border-border-subtle bg-surface-subtle">
          <button
            type="button"
            onClick={handleReset}
            disabled={isSaving}
            className="w-full sm:w-auto px-4 py-2 rounded-[4px] border border-border-subtle bg-surface hover:bg-surface-subtle text-content-secondary text-xs font-semibold transition-colors flex items-center justify-center gap-2 cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>{t.settingsResetBtn}</span>
          </button>

          <div className="flex items-center gap-2 w-full sm:w-auto justify-end">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-[4px] border border-border-subtle hover:bg-surface text-content-secondary text-xs font-semibold transition-colors cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleSave}
              disabled={isSaving}
              className="px-5 py-2 rounded-[4px] bg-brand hover:bg-brand-hover text-white text-xs font-semibold transition-colors flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
            >
              {isSaving ? (
                <>
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                  <span>{t.settingsSavingBtn}</span>
                </>
              ) : (
                <>
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>{t.settingsSaveBtn}</span>
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
