import {
  StockBucket,
  StockTrackingItem,
  SetBucketPayload,
  SellHoldingPayload,
  AddWatchlistPayload,
  StockBucketStatusResponse,
  PortfolioNewsAnalysisResponse,
  ApiStatusResponse,
  PushAlertConfigResponse,
  DiscordAlertDispatchResponse,
  ValuationAlertSettings,
  ResetValuationSettingsResponse,
  PriceAlertHistoryItem,
  TradeExecutionLogItem,
  CreateExecutionPayload,
  LedgerAttributionResponse,
  UnifiedRiskBudgetResponse,
  FxRateResponse,
} from '../types';
import { getApiBaseUrl, requestJson, jsonPostInit } from './http';

export async function fetchWatchlistApi(
  bucket?: StockBucket | 'ALL',
  enrichOrSignal?: boolean | AbortSignal,
  signal?: AbortSignal
): Promise<StockTrackingItem[]> {
  const enrich = typeof enrichOrSignal === 'boolean' ? enrichOrSignal : true;
  const effectiveSignal = typeof enrichOrSignal === 'boolean' ? signal : enrichOrSignal;
  const params = new URLSearchParams();
  if (bucket && bucket !== 'ALL') params.set('bucket', bucket);
  if (!enrich) params.set('enrich', 'false');
  const qs = params.toString();
  const url = `${getApiBaseUrl()}/api/watchlist${qs ? `?${qs}` : ''}`;
  return requestJson<StockTrackingItem[]>(url, { signal: effectiveSignal }, 'Watchlist API failed');
}

export async function fetchStockBucketStatusApi(
  symbol: string,
  signal?: AbortSignal
): Promise<StockBucketStatusResponse> {
  const url = `${getApiBaseUrl()}/api/watchlist/status/${encodeURIComponent(symbol.toUpperCase())}`;
  return requestJson<StockBucketStatusResponse>(url, { signal }, 'Stock bucket status API failed');
}

export interface ValidateSymbolResponse {
  valid: boolean;
  symbol: string;
  company_name?: string;
  current_price?: number;
  currency?: string;
  reason?: string;
}

export async function validateWatchlistSymbolApi(
  symbol: string,
  signal?: AbortSignal
): Promise<ValidateSymbolResponse> {
  const url = `${getApiBaseUrl()}/api/watchlist/validate-symbol?symbol=${encodeURIComponent(symbol.trim().toUpperCase())}`;
  return requestJson<ValidateSymbolResponse>(url, { signal }, 'Symbol validation failed');
}

export async function setStockBucketApi(
  payload: SetBucketPayload,
  signal?: AbortSignal
): Promise<StockTrackingItem> {
  const url = `${getApiBaseUrl()}/api/watchlist/set-bucket`;
  return requestJson<StockTrackingItem>(
    url,
    jsonPostInit(payload, signal),
    'Set stock bucket failed'
  );
}

export async function sellHoldingApi(
  payload: SellHoldingPayload,
  signal?: AbortSignal
): Promise<ApiStatusResponse> {
  const url = `${getApiBaseUrl()}/api/watchlist/sell-holding`;
  return requestJson<ApiStatusResponse>(
    url,
    jsonPostInit(payload, signal),
    'Sell holding failed'
  );
}

export async function addWatchlistApi(
  payload: AddWatchlistPayload,
  signal?: AbortSignal
): Promise<StockTrackingItem> {
  const url = `${getApiBaseUrl()}/api/watchlist`;
  return requestJson<StockTrackingItem>(
    url,
    jsonPostInit(payload, signal),
    'Add watchlist failed'
  );
}

export async function deleteWatchlistApi(
  symbol: string,
  signal?: AbortSignal
): Promise<ApiStatusResponse> {
  const url = `${getApiBaseUrl()}/api/watchlist/${encodeURIComponent(symbol.toUpperCase())}`;
  return requestJson<ApiStatusResponse>(url, { method: 'DELETE', signal }, 'Delete watchlist failed');
}

export async function syncWatchlistTargetsApi(
  signal?: AbortSignal
): Promise<StockTrackingItem[]> {
  const url = `${getApiBaseUrl()}/api/watchlist/sync-targets`;
  return requestJson<StockTrackingItem[]>(url, { method: 'POST', signal }, 'Sync watchlist targets failed');
}

export async function fetchPushAlertConfig(
  signal?: AbortSignal
): Promise<PushAlertConfigResponse> {
  const url = `${getApiBaseUrl()}/api/push-alerts/config`;
  return requestJson<PushAlertConfigResponse>(url, { signal }, 'Fetch push alert config failed');
}

export interface SavePushAlertConfigPayload {
  discord_webhook_url: string;
  is_discord_enabled: boolean;
  enable_buy_alerts?: boolean;
  enable_exit_alerts?: boolean;
  enable_eod_kanban_alerts?: boolean;
  eod_kanban_mode?: string;
  eod_kanban_market?: string;
  enable_premarket_alerts?: boolean;
  premarket_mode?: string;
  premarket_market?: string;
  active_strategy_profile?: string;
}

export async function savePushAlertConfig(
  payloadOrUrl: SavePushAlertConfigPayload | string,
  isDiscordEnabled?: boolean,
  signal?: AbortSignal
): Promise<PushAlertConfigResponse> {
  const url = `${getApiBaseUrl()}/api/push-alerts/config`;
  const body =
    typeof payloadOrUrl === 'string'
      ? { discord_webhook_url: payloadOrUrl, is_discord_enabled: Boolean(isDiscordEnabled) }
      : payloadOrUrl;
  return requestJson<PushAlertConfigResponse>(
    url,
    jsonPostInit(body, signal),
    'Save push alert config failed'
  );
}

export async function testDiscordWebhook(
  discordWebhookUrl: string,
  lang: string = 'en',
  signal?: AbortSignal
): Promise<DiscordAlertDispatchResponse> {
  const url = `${getApiBaseUrl()}/api/push-alerts/test`;
  return requestJson<DiscordAlertDispatchResponse>(
    url,
    jsonPostInit({ discord_webhook_url: discordWebhookUrl, lang }, signal),
    'Discord test failed'
  );
}

export async function testBundledBuyAlert(
  discordWebhookUrl: string,
  lang: string = 'en',
  signal?: AbortSignal
): Promise<DiscordAlertDispatchResponse> {
  const url = `${getApiBaseUrl()}/api/push-alerts/test/bundled-buy`;
  return requestJson<DiscordAlertDispatchResponse>(
    url,
    jsonPostInit({ discord_webhook_url: discordWebhookUrl, lang }, signal),
    'Buy preview dispatch failed'
  );
}

export async function testSellDangerAlert(
  discordWebhookUrl: string,
  lang: string = 'en',
  signal?: AbortSignal
): Promise<DiscordAlertDispatchResponse> {
  const url = `${getApiBaseUrl()}/api/push-alerts/test/sell-danger`;
  return requestJson<DiscordAlertDispatchResponse>(
    url,
    jsonPostInit({ discord_webhook_url: discordWebhookUrl, lang }, signal),
    'Holdings exit preview dispatch failed'
  );
}

export async function testEodKanbanAlert(
  discordWebhookUrl: string,
  market: string = 'US',
  lang: string = 'en',
  signal?: AbortSignal,
  strategyProfile?: string
): Promise<DiscordAlertDispatchResponse> {
  const url = `${getApiBaseUrl()}/api/push-alerts/test/eod-kanban`;
  return requestJson<DiscordAlertDispatchResponse>(
    url,
    jsonPostInit({ discord_webhook_url: discordWebhookUrl, market, lang, strategy_profile: strategyProfile }, signal),
    'EOD Kanban preview dispatch failed'
  );
}

export async function fetchValuationAlertSettings(
  signal?: AbortSignal
): Promise<ValuationAlertSettings> {
  const url = `${getApiBaseUrl()}/api/settings/valuation-alerts`;
  return requestJson<ValuationAlertSettings>(url, { signal }, 'Fetch valuation settings failed');
}

export async function saveValuationAlertSettings(
  payload: ValuationAlertSettings,
  signal?: AbortSignal
): Promise<ValuationAlertSettings> {
  const url = `${getApiBaseUrl()}/api/settings/valuation-alerts`;
  return requestJson<ValuationAlertSettings>(
    url,
    jsonPostInit(payload, signal),
    'Failed to save valuation settings'
  );
}

export async function resetValuationAlertSettings(
  signal?: AbortSignal
): Promise<ResetValuationSettingsResponse> {
  const url = `${getApiBaseUrl()}/api/settings/valuation-alerts/reset`;
  return requestJson<ResetValuationSettingsResponse>(
    url,
    { method: 'POST', signal },
    'Failed to reset settings'
  );
}

export async function fetchAlertHistoryApi(
  signal?: AbortSignal
): Promise<PriceAlertHistoryItem[]> {
  const url = `${getApiBaseUrl()}/api/alerts/history`;
  return requestJson<PriceAlertHistoryItem[]>(url, { signal }, 'Fetch alert history failed');
}

export async function deleteAlertHistoryItemApi(
  alertId: number,
  signal?: AbortSignal
): Promise<ApiStatusResponse> {
  const url = `${getApiBaseUrl()}/api/alerts/history/${alertId}`;
  return requestJson<ApiStatusResponse>(url, { method: 'DELETE', signal }, 'Delete alert item failed');
}

export async function clearAllAlertHistoryApi(
  signal?: AbortSignal
): Promise<ApiStatusResponse> {
  const url = `${getApiBaseUrl()}/api/alerts/history`;
  return requestJson<ApiStatusResponse>(url, { method: 'DELETE', signal }, 'Clear all alert history failed');
}

export async function triggerPriceAlertCheckApi(
  signal?: AbortSignal
): Promise<ApiStatusResponse> {
  const url = `${getApiBaseUrl()}/api/alerts/trigger-check`;
  return requestJson<ApiStatusResponse>(url, { method: 'POST', signal }, 'Trigger price alert check failed');
}

export async function fetchPortfolioNewsAnalysis(
  market: 'ALL' | 'US' | 'CA' = 'ALL',
  forceRefresh: boolean = false,
  signal?: AbortSignal
): Promise<PortfolioNewsAnalysisResponse> {
  const url = `${getApiBaseUrl()}/api/news-portfolio/analysis?market=${market}&force_refresh=${forceRefresh}`;
  return requestJson<PortfolioNewsAnalysisResponse>(
    url,
    { signal },
    'Fetch portfolio news analysis failed'
  );
}


export async function fetchLedgerExecutionsApi(
  accountBucket: string = 'ALL',
  signal?: AbortSignal
): Promise<{ count: number; items: TradeExecutionLogItem[] }> {
  const q = accountBucket && accountBucket !== 'ALL' ? `?account_bucket=${encodeURIComponent(accountBucket)}` : '';
  const url = `${getApiBaseUrl()}/api/ledger/executions${q}`;
  return requestJson<{ count: number; items: TradeExecutionLogItem[] }>(
    url,
    { signal, cache: 'no-store' },
    'Fetch execution logs failed'
  );
}

export async function createLedgerExecutionApi(
  payload: CreateExecutionPayload,
  signal?: AbortSignal
): Promise<{ status: string; item: TradeExecutionLogItem }> {
  const url = `${getApiBaseUrl()}/api/ledger/executions`;
  return requestJson<{ status: string; item: TradeExecutionLogItem }>(
    url,
    jsonPostInit(payload, signal),
    'Log trade execution failed'
  );
}

export async function deleteLedgerExecutionApi(
  logId: number,
  signal?: AbortSignal
): Promise<{ status: string; deleted_id: number }> {
  const url = `${getApiBaseUrl()}/api/ledger/executions/${logId}`;
  return requestJson<{ status: string; deleted_id: number }>(
    url,
    { method: 'DELETE', signal },
    'Delete execution log failed'
  );
}

export async function importLedgerCsvApi(
  csvText: string,
  defaultAccountBucket: string = 'TFSA_SELF',
  signal?: AbortSignal
): Promise<{ status: string; inserted_count: number; skipped_count: number; errors: string[] }> {
  const url = `${getApiBaseUrl()}/api/ledger/import-csv`;
  return requestJson<{ status: string; inserted_count: number; skipped_count: number; errors: string[] }>(
    url,
    jsonPostInit({ csv_text: csvText, default_account_bucket: defaultAccountBucket }, signal),
    'Import CSV executions failed'
  );
}

export async function fetchLedgerAttributionApi(
  accountBucket: string = 'ALL',
  initialCapitalCad: number = 25000,
  signal?: AbortSignal
): Promise<LedgerAttributionResponse> {
  const url = `${getApiBaseUrl()}/api/ledger/attribution?account_bucket=${encodeURIComponent(accountBucket)}&initial_capital_cad=${initialCapitalCad}`;
  return requestJson<LedgerAttributionResponse>(url, { signal, cache: 'no-store' }, 'Fetch ledger attribution failed');
}

export async function fetchUnifiedRiskBudgetApi(
  strategyProfile: string = 'PRISM_SHIELD_2X',
  indexEquityCad: number = 25000,
  signal?: AbortSignal
): Promise<UnifiedRiskBudgetResponse> {
  const url = `${getApiBaseUrl()}/api/ledger/risk-budget?strategy_profile=${encodeURIComponent(strategyProfile)}&index_equity_cad=${indexEquityCad}`;
  return requestJson<UnifiedRiskBudgetResponse>(url, { signal, cache: 'no-store' }, 'Fetch family risk budget failed');
}

export async function checkBarbellRiskAlertApi(
  strategyProfile: string = 'PRISM_SHIELD_2X',
  indexEquityCad: number = 25000,
  lang: string = 'en',
  signal?: AbortSignal
): Promise<{ status: string; dispatched: boolean; budget: UnifiedRiskBudgetResponse }> {
  const url = `${getApiBaseUrl()}/api/ledger/risk-budget/check-alert`;
  return requestJson<{ status: string; dispatched: boolean; budget: UnifiedRiskBudgetResponse }>(
    url,
    jsonPostInit({ strategy_profile: strategyProfile, index_equity_cad: indexEquityCad, lang, use_live: true }, signal),
    'Check barbell risk alert failed'
  );
}


export async function notifyFalsificationApi(
  payload: {
    symbol: string;
    company_name: string;
    current_price: number;
    bottom_threshold: number;
  },
  signal?: AbortSignal
): Promise<{ status?: string }> {
  const url = `${getApiBaseUrl()}/api/alerts/notify-falsification`;
  return requestJson<{ status?: string }>(url, jsonPostInit(payload, signal), 'Notify falsification failed');
}

export async function saveDecisionJournalApi(
  payload: {
    symbol: string;
    q1_urgent_fomo: boolean;
    q2_trend_temperature: string;
    q3_crowd_consensus: string;
    q4_bayesian_prior_pct: number;
    falsification_trigger: string;
    decision_action: string;
  },
  signal?: AbortSignal
): Promise<Record<string, unknown>> {
  const url = `${getApiBaseUrl()}/api/watchlist/decision-journal`;
  return requestJson<Record<string, unknown>>(url, jsonPostInit(payload, signal), 'Save decision journal failed');
}

export async function fetchLiveFxRateApi(
  useLive: boolean = true,
  forceRefresh: boolean = false,
  signal?: AbortSignal
): Promise<FxRateResponse> {
  const url = `${getApiBaseUrl()}/api/macro/fx-rate?use_live=${useLive}&force_refresh=${forceRefresh}`;
  return requestJson<FxRateResponse>(url, { signal, cache: 'no-store' }, 'Fetch live USD/CAD rate failed');
}

export async function reconcileHoldingsToLedgerApi(
  accountBucket: string = 'TFSA_SELF',
  strategyProfile: string = 'PRISM_SHIELD_2X',
  signal?: AbortSignal
): Promise<{ status: string; inserted_count: number; skipped_count: number }> {
  const url = `${getApiBaseUrl()}/api/ledger/reconcile-holdings?account_bucket=${encodeURIComponent(accountBucket)}&strategy_profile=${encodeURIComponent(strategyProfile)}`;
  return requestJson<{ status: string; inserted_count: number; skipped_count: number }>(
    url,
    jsonPostInit({}, signal),
    'Reconcile holdings to ledger failed'
  );
}

export async function updatePushAlertStrategyApi(
  strategyProfile: string,
  signal?: AbortSignal
): Promise<{ success: boolean; active_strategy_profile: string }> {
  const url = `${getApiBaseUrl()}/api/push-alerts/strategy`;
  return requestJson<{ success: boolean; active_strategy_profile: string }>(
    url,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ strategy_profile: strategyProfile }),
      signal,
    },
    'Sync alert strategy failed'
  );
}
