import React, { useState, useEffect, useCallback } from 'react';
import {
  Plus,
  Upload,
  Trash2,
  ShieldCheck,
  ShieldAlert,
  Bell,
  RefreshCw,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import {
  fetchLedgerExecutionsApi,
  createLedgerExecutionApi,
  deleteLedgerExecutionApi,
  importLedgerCsvApi,
  fetchLedgerAttributionApi,
  fetchUnifiedRiskBudgetApi,
  checkBarbellRiskAlertApi,
  reconcileHoldingsToLedgerApi,
} from '../api/client';
import {
  LedgerAccountBucket,
  LedgerAttributionResponse,
  QuantStrategyProfile,
  TradeExecutionLogItem,
  UnifiedRiskBudgetResponse,
} from '../types';

interface ExecutionLedgerPanelProps {
  activeStrategy?: QuantStrategyProfile;
  onSelectStock: (symbol: string) => void;
}

export const ExecutionLedgerPanel: React.FC<ExecutionLedgerPanelProps> = ({
  activeStrategy = 'PRISM_SHIELD_2X',
  onSelectStock,
}) => {
  const { language } = useLanguage();
  const isZh = language === 'zh';

  const [bucketFilter, setBucketFilter] = useState<'ALL' | LedgerAccountBucket>('ALL');
  const [executions, setExecutions] = useState<TradeExecutionLogItem[]>([]);
  const [attribution, setAttribution] = useState<LedgerAttributionResponse | null>(null);
  const [riskBudget, setRiskBudget] = useState<UnifiedRiskBudgetResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [checkingRisk, setCheckingRisk] = useState<boolean>(false);
  const [showCsvImport, setShowCsvImport] = useState<boolean>(false);
  const [csvText, setCsvText] = useState<string>('');
  const [statusMsg, setStatusMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const [indexEquityCad, setIndexEquityCad] = useState<number>(() => {
    if (typeof window !== 'undefined') {
      const saved = parseFloat(window.localStorage.getItem('prism_family_index_equity_cad_v1') || '');
      if (Number.isFinite(saved) && saved >= 0) return saved;
    }
    return 25000;
  });

  useEffect(() => {
    try {
      window.localStorage.setItem('prism_family_index_equity_cad_v1', String(indexEquityCad));
    } catch {
      // ignore
    }
  }, [indexEquityCad]);

  // Quick Execution Form State
  const [tradeDate, setTradeDate] = useState<string>(() => new Date().toISOString().slice(0, 10));
  const [accountBucket, setAccountBucket] = useState<LedgerAccountBucket>('TFSA_SELF');
  const [symbol, setSymbol] = useState<string>('');
  const [action, setAction] = useState<'BUY' | 'SELL'>('BUY');
  const [shares, setShares] = useState<string>('');
  const [fillPrice, setFillPrice] = useState<string>('');
  const [currency, setCurrency] = useState<'CAD' | 'USD'>('CAD');
  const [followedModel, setFollowedModel] = useState<boolean>(true);
  const [overrideReason, setOverrideReason] = useState<string>('');

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [exRes, attrRes, riskRes] = await Promise.all([
        fetchLedgerExecutionsApi(bucketFilter),
        fetchLedgerAttributionApi(bucketFilter, indexEquityCad),
        fetchUnifiedRiskBudgetApi(activeStrategy, indexEquityCad),
      ]);
      setExecutions(exRes.items || []);
      setAttribution(attrRes);
      setRiskBudget(riskRes);
    } catch (e) {
      console.warn('Ledger load error:', e);
    } finally {
      setLoading(false);
    }
  }, [bucketFilter, activeStrategy, indexEquityCad]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleLogExecution = async (e: React.FormEvent) => {
    e.preventDefault();
    const sh = parseFloat(shares);
    const px = parseFloat(fillPrice);
    if (!symbol.trim() || !(sh > 0) || !(px > 0)) return;
    setSubmitting(true);
    setStatusMsg(null);
    try {
      await createLedgerExecutionApi({
        trade_date: tradeDate,
        account_bucket: accountBucket,
        symbol: symbol.trim().toUpperCase(),
        action,
        shares: sh,
        fill_price: px,
        currency,
        strategy_profile: activeStrategy,
        followed_model: followedModel,
        override_reason: !followedModel && overrideReason.trim() ? overrideReason.trim() : null,
      });
      setOverrideReason('');
      setStatusMsg({ type: 'ok', text: isZh ? '成交记录已入账。' : 'Execution logged.' });
      await loadAll();
    } catch (err) {
      setStatusMsg({ type: 'err', text: err instanceof Error ? err.message : 'Failed to log trade' });
    } finally {
      setSubmitting(false);
    }
  };

  const handleImportCsv = async () => {
    if (!csvText.trim()) return;
    setSubmitting(true);
    setStatusMsg(null);
    try {
      const res = await importLedgerCsvApi(csvText, accountBucket);
      setStatusMsg({
        type: 'ok',
        text: isZh
          ? `CSV 导入完成：新增 ${res.inserted_count} 条，跳过 ${res.skipped_count} 条。`
          : `CSV imported: ${res.inserted_count} added, ${res.skipped_count} skipped.`,
      });
      setCsvText('');
      setShowCsvImport(false);
      await loadAll();
    } catch (err) {
      setStatusMsg({ type: 'err', text: err instanceof Error ? err.message : 'CSV import failed' });
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteLog = async (id: number) => {
    try {
      await deleteLedgerExecutionApi(id);
      await loadAll();
    } catch {
      // ignore
    }
  };

  const handleCheckBarbellRisk = async () => {
    setCheckingRisk(true);
    try {
      const res = await checkBarbellRiskAlertApi(activeStrategy, indexEquityCad, language);
      setRiskBudget(res.budget);
      setStatusMsg({
        type: res.budget.is_barbell_compliant ? 'ok' : 'err',
        text: res.budget.is_barbell_compliant
          ? isZh
            ? '杠铃风控全面合规（单只<=4% · 卫星<=20% · Beta<=2.0x）。'
            : 'Barbell & Beta guardrails pass cleanly (<=4% single, <=20% satellite, <=2.0x Beta).'
          : isZh
            ? `发现 ${res.budget.breaches.length} 项超限${res.dispatched ? '，已推送 Discord 警报' : '（已记入站内警报）'}。`
            : `${res.budget.breaches.length} guardrail breach(es) detected${res.dispatched ? ' & sent to Discord' : ' & logged'}.`,
      });
    } catch {
      // ignore
    } finally {
      setCheckingRisk(false);
    }
  };

  const cra = attribution?.cra_tfsa_counter;
  const beh = attribution?.behavioral_attribution;

  return (
    <div className="space-y-5">
      {statusMsg && (
        <div
          className={`p-3 rounded-[4px] border text-xs ${
            statusMsg.type === 'ok'
              ? 'bg-positive-bg/40 border-positive-border text-positive-text'
              : 'bg-brand-bg/40 border-brand-border text-brand-text'
          }`}
        >
          {statusMsg.text}
        </div>
      )}

      {/* Account Bucket Filter Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex flex-wrap bg-surface-subtle p-1 rounded-[4px] border border-border-subtle text-xs font-mono">
          {(['ALL', 'TFSA_SELF', 'TFSA_SPOUSE', 'RRSP'] as const).map((b) => (
            <button
              key={b}
              type="button"
              onClick={() => setBucketFilter(b)}
              className={`px-3 py-1 rounded-[4px] font-medium cursor-pointer transition-colors ${
                bucketFilter === b ? 'bg-brand text-white' : 'text-content-secondary hover:text-content-primary'
              }`}
            >
              {b === 'ALL'
                ? isZh ? '全部账户' : 'ALL ACCOUNTS'
                : b === 'TFSA_SELF'
                  ? 'TFSA (Self)'
                  : b === 'TFSA_SPOUSE'
                    ? 'TFSA (Spouse)'
                    : 'RRSP'}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="inline-flex items-center gap-1.5 text-xs font-mono bg-surface-subtle border border-border-subtle rounded-[4px] px-2.5 py-1">
            <span className="text-content-muted">{isZh ? '指数核心仓位 C$:' : 'Index Core C$:'}</span>
            <input
              type="number"
              min="0"
              step="500"
              value={indexEquityCad}
              onChange={(e) => {
                const v = parseFloat(e.target.value);
                if (Number.isFinite(v) && v >= 0) setIndexEquityCad(v);
              }}
              className="w-24 bg-surface border border-border-subtle rounded-[4px] px-2 py-0.5 text-xs font-mono text-content-primary focus:border-brand focus:outline-none"
            />
          </label>
          <button
            type="button"
            onClick={async () => {
              const r = await reconcileHoldingsToLedgerApi(accountBucket, activeStrategy);
              setStatusMsg({
                type: 'ok',
                text: isZh
                  ? `已同步 ${r.inserted_count} 条实盘持仓记录到交易台账。`
                  : `Reconciled ${r.inserted_count} active holding(s) into ledger.`,
              });
              await loadAll();
            }}
            className="px-3 py-1.5 rounded-[4px] bg-surface-subtle border border-border-subtle hover:border-brand text-xs font-medium text-content-primary inline-flex items-center gap-1.5 cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5 text-positive" />
            <span>{isZh ? '同步持仓到台账' : 'Sync Holdings'}</span>
          </button>
          <button
            type="button"
            onClick={() => setShowCsvImport((p) => !p)}
            className="px-3 py-1.5 rounded-[4px] bg-surface-subtle border border-border-subtle hover:border-brand text-xs font-medium text-content-primary inline-flex items-center gap-1.5 cursor-pointer"
          >
            <Upload className="w-3.5 h-3.5 text-brand" />
            <span>{isZh ? 'CSV 批量导入券商账单' : 'Import Broker CSV'}</span>
          </button>
        </div>
      </div>

      {/* CRA Trade Counter + Behavioral Attribution + Unified Family Risk Budget */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* 1. CRA Annual TFSA Trade Counter */}
        <div className="p-4 rounded-[4px] bg-surface-subtle border border-border-subtle space-y-2">
          <div className="flex items-center justify-between text-xs">
            <span className="font-semibold text-content-primary font-editorial">
              {isZh ? 'CRA TFSA 年度换手计数' : 'CRA YTD TFSA Trade Counter'}
            </span>
            {cra && (
              <span
                className={
                  cra.zone === 'GREEN'
                    ? 'prism-badge-positive font-mono'
                    : cra.zone === 'CAUTION'
                      ? 'prism-badge-warning font-mono'
                      : 'prism-badge-brand font-mono'
                }
              >
                {cra.zone}
              </span>
            )}
          </div>
          <div className="text-2xl font-semibold font-mono text-content-primary tabular-nums">
            {cra?.tfsa_trade_count_ytd ?? 0}{' '}
            <span className="text-xs font-normal text-content-muted">
              / 24 ({isZh ? '绿区上限' : 'safe cap'})
            </span>
          </div>
          <p className="text-xs text-content-secondary font-editorial">
            {cra ? (isZh ? cra.label_zh : cra.label_en) : ''}
          </p>
          {cra && (
            <div className="text-xs font-mono text-content-muted pt-1 border-t border-border-subtle">
              Self: {cra.tfsa_self_ytd} · Spouse: {cra.tfsa_spouse_ytd} · RRSP (Exempt): {cra.rrsp_ytd}
            </div>
          )}
        </div>

        {/* 2. Real-Money Attribution & Behavioral Override Delta */}
        <div className="p-4 rounded-[4px] bg-surface-subtle border border-border-subtle space-y-2">
          <div className="flex items-center justify-between text-xs">
            <span className="font-semibold text-content-primary font-editorial">
              {isZh ? '净值归因与行为覆写损益' : 'CAD Equity & Override Reflection'}
            </span>
            <span className="font-mono text-content-muted">
              NAV ${attribution?.current_cad_nav?.toLocaleString() ?? '25,000'}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs font-mono tabular-nums pt-1">
            <div>
              <span className="text-content-muted block font-sans">
                {isZh ? `严格按模型 (${beh?.followed_trades ?? 0}笔)` : `Followed (${beh?.followed_trades ?? 0})`}
              </span>
              <span className={`text-sm font-semibold ${(beh?.model_followed_pnl_cad ?? 0) >= 0 ? 'text-positive' : 'text-brand'}`}>
                {(beh?.model_followed_pnl_cad ?? 0) >= 0 ? '+' : ''}${beh?.model_followed_pnl_cad ?? 0} CAD
              </span>
            </div>
            <div>
              <span className="text-content-muted block font-sans">
                {isZh ? `人工干预 (${beh?.override_trades ?? 0}笔)` : `Overrode (${beh?.override_trades ?? 0})`}
              </span>
              <span className={`text-sm font-semibold ${(beh?.override_pnl_cad ?? 0) >= 0 ? 'text-positive' : 'text-brand'}`}>
                {(beh?.override_pnl_cad ?? 0) >= 0 ? '+' : ''}${beh?.override_pnl_cad ?? 0} CAD
              </span>
            </div>
          </div>
          <div className="text-xs font-mono text-content-muted pt-1 border-t border-border-subtle">
            {isZh ? '主观覆写净超额:' : 'Override Alpha:'}{' '}
            <strong className={(beh?.override_alpha_cad ?? 0) >= 0 ? 'text-positive' : 'text-brand'}>
              {(beh?.override_alpha_cad ?? 0) >= 0 ? '+' : ''}${beh?.override_alpha_cad ?? 0} CAD
            </strong>
          </div>
        </div>

        {/* 3. Unified Family Barbell & Beta Guardrail */}
        <div
          className={`p-4 rounded-[4px] border space-y-2 ${
            riskBudget && !riskBudget.is_barbell_compliant
              ? 'border-brand bg-brand-bg/35'
              : 'border-border-subtle bg-surface-subtle'
          }`}
        >
          <div className="flex items-center justify-between text-xs">
            <span className="font-semibold text-content-primary font-editorial">
              {isZh ? '家族杠铃与组合 Beta 预算' : 'Unified Family Beta & Barbell Cap'}
            </span>
            {riskBudget?.is_barbell_compliant ? (
              <ShieldCheck className="w-4 h-4 text-positive" />
            ) : (
              <ShieldAlert className="w-4 h-4 text-brand" />
            )}
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs font-mono tabular-nums">
            <div>
              <span className="text-content-muted block font-sans">Eff. ^NDX Beta</span>
              <span className={`text-sm font-semibold ${riskBudget?.beta_cap_breached ? 'text-brand' : 'text-content-primary'}`}>
                {riskBudget?.effective_ndx_beta ?? 0}x / {riskBudget?.beta_cap ?? 2.0}x
              </span>
            </div>
            <div>
              <span className="text-content-muted block font-sans">1.5σ Daily CAD Risk</span>
              <span className="text-sm font-semibold text-content-primary">
                ${riskBudget?.projected_1_5sigma_cad?.toLocaleString() ?? '0'} ({riskBudget?.projected_1_5sigma_pct ?? 0}%)
              </span>
            </div>
          </div>
          <div className="flex items-center justify-between gap-2 pt-1 border-t border-border-subtle text-xs">
            <span className="font-mono text-content-muted">
              Satellites: {riskBudget?.satellite_weight_pct ?? 0}% / 20%
            </span>
            <button
              type="button"
              onClick={handleCheckBarbellRisk}
              disabled={checkingRisk}
              className="px-2.5 py-1 rounded-[4px] bg-surface border border-border-subtle hover:border-brand text-xs font-medium text-brand inline-flex items-center gap-1 cursor-pointer"
            >
              <Bell className={`w-3 h-3 ${checkingRisk ? 'animate-spin' : ''}`} />
              <span>{isZh ? '风控检查与推送' : 'Audit & Alert'}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Collapsible CSV Import Panel */}
      {showCsvImport && (
        <div className="p-4 rounded-[4px] bg-surface-subtle border border-border-subtle space-y-2.5 text-xs">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-content-primary">
              {isZh
                ? '粘贴券商成交 CSV (列头示例: trade_date,account_bucket,symbol,action,shares,fill_price,currency,followed_model)'
                : 'Paste Broker CSV (trade_date,account_bucket,symbol,action,shares,fill_price,currency,followed_model)'}
            </span>
            <button
              type="button"
              onClick={() =>
                setCsvText(
                  'trade_date,account_bucket,symbol,action,shares,fill_price,currency,followed_model,override_reason\n2026-06-15,TFSA_SELF,QQU.TO,BUY,30,31.74,CAD,true,'
                )
              }
              className="text-brand hover:underline font-mono cursor-pointer"
            >
              {isZh ? '填入示例模板' : 'Load Sample'}
            </button>
          </div>
          <textarea
            rows={4}
            value={csvText}
            onChange={(e) => setCsvText(e.target.value)}
            placeholder="trade_date,account_bucket,symbol,action,shares,fill_price,currency,followed_model"
            className="w-full p-2.5 bg-surface border border-border-subtle rounded-[4px] font-mono text-xs text-content-primary focus:border-brand focus:outline-none"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCsvImport(false)}
              className="px-3 py-1.5 rounded-[4px] border border-border-subtle bg-surface text-content-secondary cursor-pointer"
            >
              {isZh ? '取消' : 'Cancel'}
            </button>
            <button
              type="button"
              onClick={handleImportCsv}
              disabled={submitting || !csvText.trim()}
              className="px-4 py-1.5 rounded-[4px] bg-brand text-white font-semibold cursor-pointer disabled:opacity-50"
            >
              {isZh ? '确认导入流水' : 'Import CSV Rows'}
            </button>
          </div>
        </div>
      )}

      {/* Quick Log Execution Form */}
      <form
        onSubmit={handleLogExecution}
        className="p-4 rounded-[4px] bg-surface-subtle border border-border-subtle space-y-3 text-xs"
      >
        <div className="font-semibold text-content-primary font-editorial">
          {isZh ? '快速记一笔真实成交 (同步更新 CRA 年内次数与净值归因)' : 'Log Real-Money Trade Execution'}
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2">
          <input
            type="date"
            value={tradeDate}
            onChange={(e) => setTradeDate(e.target.value)}
            className="bg-surface border border-border-subtle rounded-[4px] px-2.5 py-1.5 font-mono text-content-primary"
          />
          <select
            value={accountBucket}
            onChange={(e) => setAccountBucket(e.target.value as LedgerAccountBucket)}
            className="bg-surface border border-border-subtle rounded-[4px] px-2.5 py-1.5 font-mono text-content-primary"
          >
            <option value="TFSA_SELF">TFSA (Self)</option>
            <option value="TFSA_SPOUSE">TFSA (Spouse)</option>
            <option value="RRSP">RRSP</option>
          </select>
          <input
            type="text"
            value={symbol}
            onChange={(e) => setSymbol(e.target.value.toUpperCase())}
            placeholder="QQU.TO"
            className="bg-surface border border-border-subtle rounded-[4px] px-2.5 py-1.5 font-mono uppercase text-content-primary"
          />
          <select
            value={action}
            onChange={(e) => setAction(e.target.value as 'BUY' | 'SELL')}
            className="bg-surface border border-border-subtle rounded-[4px] px-2.5 py-1.5 font-mono text-content-primary"
          >
            <option value="BUY">BUY</option>
            <option value="SELL">SELL</option>
          </select>
          <input
            type="number"
            step="any"
            min="0.0001"
            value={shares}
            onChange={(e) => setShares(e.target.value)}
            placeholder="Shares"
            className="bg-surface border border-border-subtle rounded-[4px] px-2.5 py-1.5 font-mono text-content-primary"
          />
          <input
            type="number"
            step="any"
            min="0.01"
            value={fillPrice}
            onChange={(e) => setFillPrice(e.target.value)}
            placeholder="Fill Price"
            className="bg-surface border border-border-subtle rounded-[4px] px-2.5 py-1.5 font-mono text-content-primary"
          />
          <select
            value={currency}
            onChange={(e) => setCurrency(e.target.value as 'CAD' | 'USD')}
            className="bg-surface border border-border-subtle rounded-[4px] px-2.5 py-1.5 font-mono text-content-primary"
          >
            <option value="CAD">CAD</option>
            <option value="USD">USD</option>
          </select>
          <button
            type="submit"
            disabled={submitting}
            className="px-3 py-1.5 bg-brand hover:bg-brand-hover text-white rounded-[4px] font-semibold inline-flex items-center justify-center gap-1 cursor-pointer disabled:opacity-50"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>{isZh ? '记账' : 'Log Fill'}</span>
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-3 pt-1">
          <label className="inline-flex items-center gap-1.5 cursor-pointer text-content-secondary">
            <input
              type="checkbox"
              checked={followedModel}
              onChange={(e) => setFollowedModel(e.target.checked)}
              className="rounded border-border-subtle"
            />
            <span>{isZh ? '严格遵循量化模型信号 (未人为偏离)' : 'Followed Model Signal'}</span>
          </label>
          {!followedModel && (
            <input
              type="text"
              value={overrideReason}
              onChange={(e) => setOverrideReason(e.target.value)}
              placeholder={isZh ? '填写人为干预理由以供月末复盘...' : 'Reason for behavioral override...'}
              className="flex-1 min-w-[220px] bg-surface border border-border-subtle rounded-[4px] px-2.5 py-1 text-xs text-content-primary"
            />
          )}
        </div>
      </form>

      {/* Trade Executions Table */}
      <div className="overflow-x-auto rounded-[4px] border border-border-subtle">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-surface-subtle text-content-secondary border-b border-border-subtle font-medium">
            <tr>
              <th className="py-2 px-3 font-mono">{isZh ? '日期' : 'Date'}</th>
              <th className="py-2 px-3 font-mono">{isZh ? '账户' : 'Account'}</th>
              <th className="py-2 px-3 font-mono">{isZh ? '标的' : 'Symbol'}</th>
              <th className="py-2 px-3 font-mono">{isZh ? '方向' : 'Side'}</th>
              <th className="py-2 px-3 font-mono">{isZh ? '股数 @ 成交价' : 'Qty @ Price'}</th>
              <th className="py-2 px-3 font-mono">{isZh ? '加元总额' : 'CAD Notional'}</th>
              <th className="py-2 px-3">{isZh ? '纪律标记' : 'Discipline'}</th>
              <th className="py-2 px-3 text-right">{isZh ? '操作' : 'Del'}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border-subtle bg-surface font-mono tabular-nums">
            {loading && executions.length === 0 ? (
              <tr>
                <td colSpan={8} className="py-6 text-center text-content-muted">
                  <RefreshCw className="w-4 h-4 animate-spin inline mr-2 text-brand" />
                  {isZh ? '加载台账流水中...' : 'Loading execution ledger...'}
                </td>
              </tr>
            ) : executions.length === 0 ? (
              <tr>
                <td colSpan={8} className="py-6 text-center text-content-muted font-sans">
                  {isZh ? '暂无实盘成交记录，请在上方录入或导入 CSV。' : 'No executions logged yet. Record your first fill or import CSV above.'}
                </td>
              </tr>
            ) : (
              executions.map((ex) => (
                <tr key={ex.id} className="hover:bg-surface-subtle/60">
                  <td className="py-2 px-3">{ex.trade_date}</td>
                  <td className="py-2 px-3 text-content-secondary">{ex.account_bucket}</td>
                  <td className="py-2 px-3">
                    <button
                      type="button"
                      onClick={() => onSelectStock(ex.symbol)}
                      className="font-semibold text-brand hover:underline cursor-pointer"
                    >
                      {ex.symbol}
                    </button>
                  </td>
                  <td className={`py-2 px-3 font-semibold ${ex.action === 'BUY' ? 'text-positive' : 'text-brand'}`}>
                    {ex.action}
                  </td>
                  <td className="py-2 px-3">
                    {ex.shares} @ ${ex.fill_price} {ex.currency}
                  </td>
                  <td className="py-2 px-3">${ex.notional_cad.toLocaleString()} CAD</td>
                  <td className="py-2 px-3 font-sans">
                    {ex.followed_model ? (
                      <span className="prism-badge-positive font-mono">MODEL</span>
                    ) : (
                      <span className="prism-badge-warning font-mono" title={ex.override_reason || ''}>
                        OVERRIDE
                      </span>
                    )}
                  </td>
                  <td className="py-2 px-3 text-right">
                    <button
                      type="button"
                      onClick={() => handleDeleteLog(ex.id)}
                      className="p-1 text-content-muted hover:text-brand cursor-pointer"
                      aria-label={`Delete log ${ex.id}`}
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
