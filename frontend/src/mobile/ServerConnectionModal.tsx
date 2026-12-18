import React, { useState, useEffect } from 'react';
import { X, Server, CheckCircle2, AlertTriangle, RefreshCw, KeyRound, ShieldCheck } from 'lucide-react';
import {
  getApiBaseUrl,
  getSavedApiToken,
  setSavedApiBaseUrl,
  setSavedApiToken,
  probeBackendHealth,
  BackendHealthProbeResult,
} from '../api/http';

interface ServerConnectionModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConnected: (newUrl: string) => void;
  isZh: boolean;
}

export const ServerConnectionModal: React.FC<ServerConnectionModalProps> = ({
  isOpen,
  onClose,
  onConnected,
  isZh,
}) => {
  const getInitialUrl = () => {
    const saved = getApiBaseUrl();
    if (saved) return saved;
    if (typeof window !== 'undefined' && window.location?.origin && !window.location.origin.startsWith('capacitor:')) {
      return window.location.origin;
    }
    return '';
  };
  const [urlInput, setUrlInput] = useState<string>(getInitialUrl);
  const [tokenInput, setTokenInput] = useState<string>(() => getSavedApiToken());
  const [testing, setTesting] = useState<boolean>(false);
  const [probeResult, setProbeResult] = useState<BackendHealthProbeResult | null>(null);

  useEffect(() => {
    if (isOpen) {
      setUrlInput(getInitialUrl());
      setTokenInput(getSavedApiToken());
      setProbeResult(null);
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const handleTest = async () => {
    setTesting(true);
    setProbeResult(null);
    const res = await probeBackendHealth(urlInput, tokenInput);
    setProbeResult(res);
    setTesting(false);
  };

  const handleSave = async () => {
    setTesting(true);
    const res = await probeBackendHealth(urlInput, tokenInput);
    setProbeResult(res);
    setTesting(false);
    const saved = setSavedApiBaseUrl(urlInput);
    setSavedApiToken(tokenInput);
    if (res.ok) {
      onConnected(saved);
      onClose();
    }
  };

  const handleForceSave = () => {
    const saved = setSavedApiBaseUrl(urlInput);
    setSavedApiToken(tokenInput);
    onConnected(saved);
    onClose();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/70 p-3 sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-label={isZh ? '后端服务器连接设置' : 'Backend Server Connection'}
    >
      <div className="w-full max-w-md bg-surface border border-border-strong rounded-[6px] shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-4 py-3.5 border-b border-border-subtle bg-surface-subtle">
          <div className="flex items-center gap-2">
            <Server className="w-4 h-4 text-brand shrink-0" />
            <h2 className="text-sm font-semibold text-content-primary">
              {isZh ? '后端服务器连接（外网 / Tailscale / 云端）' : 'Backend Server Connection'}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="min-w-[44px] min-h-[44px] flex items-center justify-center rounded text-content-muted hover:text-content-primary cursor-pointer"
            aria-label="Close"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Body */}
        <div className="p-4 space-y-4 text-xs">
          <p className="text-content-secondary leading-relaxed">
            {isZh
              ? '要在家外（4G/5G）正常使用，请输入您的云端 HTTPS 地址（如 Render / Fly.io）或 Tailscale 私有地址（http://100.x.y.z:8000）。'
              : 'To use Prism Loop outside your home LAN (4G/5G), enter your Cloud HTTPS URL (Render / Fly.io) or private Tailscale IP (http://100.x.y.z:8000).'}
          </p>

          <div className="space-y-1.5">
            <label className="block font-medium text-content-primary">
              {isZh ? 'FastAPI 后端地址 (Server URL)' : 'FastAPI Backend URL'}
            </label>
            <input
              type="url"
              value={urlInput}
              onChange={(e) => setUrlInput(e.target.value)}
              placeholder="https://prism-loop-api.onrender.com or http://100.x.y.z:8000"
              className="w-full min-h-[44px] px-3 py-2 rounded-[4px] bg-canvas border border-border-strong text-content-primary font-mono text-xs focus:border-brand focus:outline-none"
              autoCapitalize="none"
              autoCorrect="off"
            />
          </div>

          <div className="space-y-1.5">
            <label className="flex items-center gap-1.5 font-medium text-content-primary">
              <KeyRound className="w-3.5 h-3.5 text-brand" />
              <span>{isZh ? 'API 访问令牌 (可选，云端部署必填)' : 'API Access Token (Optional for Cloud)'}</span>
            </label>
            <input
              type="password"
              value={tokenInput}
              onChange={(e) => setTokenInput(e.target.value)}
              placeholder={isZh ? '对应后端 MOBILE_API_TOKEN 环境变量' : 'Matches backend MOBILE_API_TOKEN env var'}
              className="w-full min-h-[44px] px-3 py-2 rounded-[4px] bg-canvas border border-border-strong text-content-primary font-mono text-xs focus:border-brand focus:outline-none"
              autoCapitalize="none"
              autoCorrect="off"
            />
          </div>

          {/* Connection Guidance Box */}
          <div className="p-3 rounded-[4px] bg-surface-subtle border border-border-subtle space-y-1.5 text-content-secondary">
            <div className="flex items-center gap-1.5 font-semibold text-content-primary">
              <ShieldCheck className="w-3.5 h-3.5 text-positive-text" />
              <span>{isZh ? '两种外网接入方式' : 'Two Outside-LAN Options'}</span>
            </div>
            <p className="leading-relaxed">
              <span className="font-mono font-semibold text-content-primary">1. Tailscale (Free):</span>{' '}
              {isZh
                ? '电脑运行 start-lan.bat + 手机安装 Tailscale，填入 http://100.x.y.z:8000，无需公网端口转发。'
                : 'Run start-lan.bat on PC + install Tailscale on PC & Pixel, then enter http://100.x.y.z:8000.'}
            </p>
            <p className="leading-relaxed">
              <span className="font-mono font-semibold text-content-primary">2. 24/7 Cloud (HTTPS):</span>{' '}
              {isZh
                ? '用仓库自带 render.yaml / Dockerfile.backend 部署至 Render/Fly.io 并填写上方 Token。'
                : 'Deploy repo render.yaml / Dockerfile.backend to Render/Fly.io and set MOBILE_API_TOKEN.'}
            </p>
          </div>

          {probeResult && (
            <div
              className={`p-3 rounded-[4px] border flex items-start gap-2 ${
                probeResult.ok
                  ? 'bg-positive-bg border-positive-border text-positive-text'
                  : 'bg-brand-bg/40 border-brand-border text-brand-text'
              }`}
            >
              {probeResult.ok ? (
                <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
              ) : (
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              )}
              <div className="space-y-0.5 font-mono">
                <div className="font-semibold">
                  {probeResult.ok
                    ? (isZh ? `连接成功 (${probeResult.latencyMs}ms)` : `Connected (${probeResult.latencyMs}ms)`)
                    : (isZh ? '连接失败' : 'Connection Failed')}
                </div>
                <div className="text-content-secondary">
                  {probeResult.ok ? probeResult.service : probeResult.error}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex flex-wrap items-center justify-end gap-2 px-4 py-3 border-t border-border-subtle bg-surface-subtle">
          <button
            type="button"
            onClick={handleTest}
            disabled={testing || !urlInput.trim()}
            className="min-h-[44px] px-3.5 rounded-[4px] border border-border-strong bg-surface text-content-primary text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${testing ? 'animate-spin' : ''}`} />
            <span>{isZh ? '测试连接' : 'Test'}</span>
          </button>
          {probeResult && !probeResult.ok && (
            <button
              type="button"
              onClick={handleForceSave}
              className="min-h-[44px] px-3.5 rounded-[4px] border border-warning-border bg-warning-bg/40 text-content-primary text-xs font-medium cursor-pointer"
            >
              {isZh ? '仍然保存' : 'Save Anyway'}
            </button>
          )}
          <button
            type="button"
            onClick={handleSave}
            disabled={testing || !urlInput.trim()}
            className="min-h-[44px] px-4 rounded-[4px] bg-brand hover:bg-brand-hover text-white text-xs font-semibold cursor-pointer disabled:opacity-50"
          >
            {isZh ? '验证并保存' : 'Verify & Save'}
          </button>
        </div>
      </div>
    </div>
  );
};
