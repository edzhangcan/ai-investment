import {
  StockAnalysisResponse,
  MacroData,
  MacroDashboardResponse,
  MacroQuantRegimeResponse,
  TradeExecutionLogItem,
  CreateExecutionPayload,
  LedgerAttributionResponse,
  UnifiedRiskBudgetResponse,
  StockPickScorecardResponse,
  RefreshRecommendationsResponse,
  SecFilingsResponse,
  DebateData,
  PortfolioCalculatePayload,
  PortfolioCalculateResponse,
  KellySizePayload,
  KellyResult,
  CentralBankSpeechMetadata,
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
  TooBusyRegimeResponse,
  TooBusyCrossBorderDuet,
  TooBusyRebalancePayload,
  TooBusyRebalanceResponse,
  TooBusyDailyAdviceResponse,
  TooBusyBacktestResponse,
  TooBusyStrategyMode,
  TooBusyVolThrottleMode,
  TooBusyProfitLockMode,
  PreMarketBriefingResponse,
  PreMarketScorecardResponse,
} from '../types';

export const getApiBaseUrl = () => {
  if (typeof window !== 'undefined' && window.location && window.location.hostname) {
    const host = window.location.hostname || '127.0.0.1';
    return `http://${host}:8000`;
  }
  return 'http://127.0.0.1:8000';
};

export async function requestJson<T>(
  url: string,
  init?: RequestInit,
  fallbackErrorMsg: string = 'API request failed'
): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    let detail = res.statusText || fallbackErrorMsg;
    try {
      const errBody = await res.json();
      if (errBody && typeof errBody.detail === 'string') {
        detail = errBody.detail;
      }
    } catch {
      // Ignore non-JSON error body
    }
    throw new Error(`${fallbackErrorMsg}: ${detail}`);
  }
  return res.json() as Promise<T>;
}

function jsonPostInit(body: unknown, signal?: AbortSignal): RequestInit {
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  };
}

export async function fetchMacroAnalysis(
  lang: string = 'en',
  country: string = 'US',
  signal?: AbortSignal
): Promise<MacroData> {
  const url = `${getApiBaseUrl()}/api/macro?lang=${lang}&country=${country.toUpperCase()}`;
  return requestJson<MacroData>(url, { signal }, 'Macro API failed');
}

export async function fetchMacroQuantRegimeApi(
  useLive: boolean = true,
  forceRefresh: boolean = false,
  lang: string = 'en',
  signal?: AbortSignal
): Promise<MacroQuantRegimeResponse> {
  const url = `${getApiBaseUrl()}/api/macro/quant-regime?use_live=${useLive}&force_refresh=${forceRefresh}&lang=${lang}`;
  return requestJson<MacroQuantRegimeResponse>(url, { signal, cache: 'no-store' }, 'Quant Macro Regime API failed');
}

export async function fetchMacroDashboard(
  lang: string = 'en',
  forceRefresh: boolean = false,
  country: string = 'US',
  signal?: AbortSignal
): Promise<MacroDashboardResponse> {
  const url = `${getApiBaseUrl()}/api/macro/dashboard?lang=${lang}&force_refresh=${forceRefresh}&country=${country.toUpperCase()}`;
  return requestJson<MacroDashboardResponse>(url, { signal }, 'Macro Dashboard API failed');
}

export async function refreshRecommendationsApi(
  category?: string,
  offset: number = 0,
  lang: string = 'en',
  country: string = 'US',
  signal?: AbortSignal
): Promise<RefreshRecommendationsResponse> {
  const url = `${getApiBaseUrl()}/api/macro/recommendations/refresh`;
  return requestJson<RefreshRecommendationsResponse>(
    url,
    jsonPostInit({ category, offset, lang, country: country.toUpperCase() }, signal),
    'Refresh recommendations API failed'
  );
}

export async function fetchStockAnalysis(
  symbol: string,
  lang: string = 'en',
  signal?: AbortSignal,
  forceRefresh: boolean = false
): Promise<StockAnalysisResponse> {
  const normalizedSymbol = symbol.trim().toUpperCase();
  const url = `${getApiBaseUrl()}/api/stock/${normalizedSymbol}?lang=${lang}&force_refresh=${forceRefresh}`;
  return requestJson<StockAnalysisResponse>(url, { signal }, 'Stock API failed');
}

export async function fetchSecTextMining(
  symbol: string,
  lang: string = 'en',
  signal?: AbortSignal
): Promise<SecFilingsResponse> {
  const normalizedSymbol = symbol.trim().toUpperCase();
  const url = `${getApiBaseUrl()}/api/stock/${normalizedSymbol}/filings/mining?lang=${lang}`;
  return requestJson<SecFilingsResponse>(url, { signal }, 'SEC Text Mining API failed');
}

export async function runDebateApi(
  symbol: string,
  lang: string = 'en',
  signal?: AbortSignal,
  forceRefresh: boolean = false
): Promise<DebateData> {
  const normalizedSymbol = symbol.trim().toUpperCase();
  const url = `${getApiBaseUrl()}/api/debate/${normalizedSymbol}?lang=${lang}&force_refresh=${forceRefresh}`;
  return requestJson<DebateData>(url, { method: 'POST', signal }, 'Debate API failed');
}

export async function calculatePortfolioAllocation(
  payload: PortfolioCalculatePayload,
  signal?: AbortSignal
): Promise<PortfolioCalculateResponse> {
  const url = `${getApiBaseUrl()}/api/portfolio/calculate`;
  return requestJson<PortfolioCalculateResponse>(
    url,
    jsonPostInit(payload, signal),
    'Portfolio calculate failed'
  );
}

export async function calculateKellySizeApi(
  payload: KellySizePayload,
  signal?: AbortSignal
): Promise<KellyResult> {
  const url = `${getApiBaseUrl()}/api/portfolio/kelly-size`;
  return requestJson<KellyResult>(
    url,
    jsonPostInit(payload, signal),
    'Kelly sizing failed'
  );
}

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

export async function dispatchMultiTypeDiscordAlert(
  discordWebhookUrl: string,
  alertType: string,
  lang: string = 'en',
  market: string = 'US',
  isTest: boolean = false,
  signal?: AbortSignal
): Promise<DiscordAlertDispatchResponse> {
  const url = `${getApiBaseUrl()}/api/push-alerts/dispatch`;
  return requestJson<DiscordAlertDispatchResponse>(
    url,
    jsonPostInit(
      { discord_webhook_url: discordWebhookUrl, alert_type: alertType, lang, market, is_test: isTest },
      signal
    ),
    'Dispatch alert failed'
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

export async function fetchCentralBankSpeeches(
  country?: 'US' | 'CA',
  signal?: AbortSignal
): Promise<CentralBankSpeechMetadata[]> {
  const query = country ? `?country=${country}` : '';
  const url = `${getApiBaseUrl()}/api/macro/speeches${query}`;
  return requestJson<CentralBankSpeechMetadata[]>(url, { signal }, 'Fetch speeches failed');
}

export function getSpeechStreamUrl(speechId: string, speed: number = 1.0, lang: string = 'en'): string {
  return `${getApiBaseUrl()}/api/macro/speech/${speechId}/stream?speed=${speed}&lang=${lang}`;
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

export async function fetchTooBusyRegimeApi(
  strategyMode: TooBusyStrategyMode = 'TOO_BUSY_LONG_ONLY',
  market: 'US' | 'CA' = 'US',
  lang: string = 'en',
  forceRefresh: boolean = false,
  signal?: AbortSignal,
  volThrottleMode: TooBusyVolThrottleMode = 'OFF',
  eventGuardrailEnabled: boolean = true,
  profitLockMode: TooBusyProfitLockMode = 'OFF',
  strategyProfile?: string
): Promise<TooBusyRegimeResponse> {
  const profParam = strategyProfile ? `&strategy_profile=${encodeURIComponent(strategyProfile)}` : '';
  const url = `${getApiBaseUrl()}/api/too-busy/regime?strategy_mode=${strategyMode}&vol_throttle_mode=${volThrottleMode}&profit_lock_mode=${profitLockMode}&event_guardrail_enabled=${eventGuardrailEnabled}&market=${market}&lang=${lang}&force_refresh=${forceRefresh}${profParam}`;
  return requestJson<TooBusyRegimeResponse>(url, { signal, cache: 'no-store' }, 'Fetch Too Busy regime failed');
}

export async function fetchTooBusyCrossBorderDuetApi(
  usdCapital: number = 4000,
  cadCapital: number = 4000,
  lang: string = 'en',
  forceRefresh: boolean = false,
  signal?: AbortSignal
): Promise<TooBusyCrossBorderDuet> {
  const url = `${getApiBaseUrl()}/api/too-busy/cross-border-duet?usd_capital=${usdCapital}&cad_capital=${cadCapital}&lang=${lang}&force_refresh=${forceRefresh}`;
  return requestJson<TooBusyCrossBorderDuet>(url, { signal, cache: 'no-store' }, 'Fetch Cross-Border Duet failed');
}

export async function fetchTooBusyDailyAdviceApi(
  payload: TooBusyRebalancePayload,
  signal?: AbortSignal
): Promise<TooBusyDailyAdviceResponse> {
  const url = `${getApiBaseUrl()}/api/too-busy/daily-advice`;
  return requestJson<TooBusyDailyAdviceResponse>(
    url,
    { ...jsonPostInit(payload, signal), cache: 'no-store' },
    'Fetch Too Busy daily advice failed'
  );
}

export async function calculateTooBusyTicketApi(
  payload: TooBusyRebalancePayload,
  signal?: AbortSignal
): Promise<TooBusyRebalanceResponse> {
  const url = `${getApiBaseUrl()}/api/too-busy/rebalance-ticket`;
  return requestJson<TooBusyRebalanceResponse>(
    url,
    { ...jsonPostInit(payload, signal), cache: 'no-store' },
    'Calculate Too Busy rebalance ticket failed'
  );
}

export async function fetchTooBusyBacktestApi(
  horizon: '16Y_POST_2010' | '40Y_FULL_1986' | '5Y_RECENT' = '16Y_POST_2010',
  strategyMode: TooBusyStrategyMode = 'TOO_BUSY_LONG_ONLY',
  hysteresisPct: number = 10.0,
  lang: string = 'en',
  forceRefresh: boolean = false,
  signal?: AbortSignal,
  volThrottleMode: TooBusyVolThrottleMode = 'OFF',
  profitLockMode: TooBusyProfitLockMode = 'OFF',
  strategyProfile?: string,
  cadUnhedged: boolean = false
): Promise<TooBusyBacktestResponse> {
  const profParam = strategyProfile ? `&strategy_profile=${encodeURIComponent(strategyProfile)}` : '';
  const url = `${getApiBaseUrl()}/api/too-busy/backtest?horizon=${horizon}&strategy_mode=${strategyMode}&vol_throttle_mode=${volThrottleMode}&profit_lock_mode=${profitLockMode}&hysteresis_pct=${hysteresisPct}&cad_unhedged=${cadUnhedged}&lang=${lang}&force_refresh=${forceRefresh}${profParam}`;
  return requestJson<TooBusyBacktestResponse>(url, { signal, cache: 'no-store' }, 'Fetch Too Busy backtest failed');
}

export async function testPreMarketAlert(
  discordWebhookUrl: string,
  market: string = 'US',
  lang: string = 'en',
  signal?: AbortSignal,
  strategyProfile?: string
): Promise<DiscordAlertDispatchResponse> {
  const url = `${getApiBaseUrl()}/api/push-alerts/test/premarket`;
  return requestJson<DiscordAlertDispatchResponse>(
    url,
    jsonPostInit({ discord_webhook_url: discordWebhookUrl, market, lang, strategy_profile: strategyProfile }, signal),
    'Pre-Market Kanban preview dispatch failed'
  );
}

export async function fetchPreMarketBriefing(
  market: 'US' | 'CA' = 'US',
  lang: string = 'en',
  forceRefresh: boolean = false,
  signal?: AbortSignal,
  strategyProfile?: string
): Promise<PreMarketBriefingResponse> {
  const profParam = strategyProfile ? `&strategy_profile=${encodeURIComponent(strategyProfile)}` : '';
  const url = `${getApiBaseUrl()}/api/pre-market/briefing?market=${market}&lang=${lang}&use_live=true&force_refresh=${forceRefresh}${profParam}`;
  return requestJson<PreMarketBriefingResponse>(url, { signal, cache: 'no-store' }, 'Fetch Pre-Market Kanban briefing failed');
}

export async function fetchPreMarketScorecard(
  market: 'US' | 'CA' = 'US',
  days: number = 30,
  symbol: string = '',
  autoScore: boolean = true,
  signal?: AbortSignal
): Promise<PreMarketScorecardResponse> {
  const symParam = symbol ? `&symbol=${encodeURIComponent(symbol)}` : '';
  const url = `${getApiBaseUrl()}/api/pre-market/scorecard?market=${market}&days=${days}${symParam}&auto_score=${autoScore}`;
  return requestJson<PreMarketScorecardResponse>(url, { signal, cache: 'no-store' }, 'Fetch Pre-Market scorecard failed');
}

export async function capturePreMarketSnapshotApi(
  market: 'US' | 'CA' = 'US',
  signal?: AbortSignal
): Promise<Record<string, unknown> & { scorecard: PreMarketScorecardResponse }> {
  const url = `${getApiBaseUrl()}/api/pre-market/scorecard/capture?market=${market}&use_live=true`;
  return requestJson<Record<string, unknown> & { scorecard: PreMarketScorecardResponse }>(
    url,
    { ...jsonPostInit({}, signal), cache: 'no-store' },
    'Capture Pre-Market snapshot failed'
  );
}

export async function scorePreMarketSnapshotsApi(
  market: 'US' | 'CA' = 'US',
  signal?: AbortSignal
): Promise<Record<string, unknown> & { scorecard: PreMarketScorecardResponse }> {
  const url = `${getApiBaseUrl()}/api/pre-market/scorecard/score?market=${market}&use_live=true`;
  return requestJson<Record<string, unknown> & { scorecard: PreMarketScorecardResponse }>(
    url,
    { ...jsonPostInit({}, signal), cache: 'no-store' },
    'Score Pre-Market snapshots failed'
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

export async function fetchStockPickScorecardApi(
  country: string = 'ALL',
  autoScore: boolean = false,
  signal?: AbortSignal
): Promise<StockPickScorecardResponse> {
  const url = `${getApiBaseUrl()}/api/macro/recommendations/scorecard?country=${encodeURIComponent(country)}&auto_score=${autoScore}`;
  return requestJson<StockPickScorecardResponse>(url, { signal, cache: 'no-store' }, 'Fetch stock pick scorecard failed');
}

export async function captureStockPickScorecardApi(
  country: 'US' | 'CA' = 'US',
  signal?: AbortSignal
): Promise<Record<string, unknown> & { scorecard: StockPickScorecardResponse }> {
  const url = `${getApiBaseUrl()}/api/macro/recommendations/scorecard/capture?country=${country}&use_live=true`;
  return requestJson<Record<string, unknown> & { scorecard: StockPickScorecardResponse }>(
    url,
    { ...jsonPostInit({}, signal), cache: 'no-store' },
    'Capture sniper stock picks failed'
  );
}

export async function scoreStockPickScorecardApi(
  country: string = 'ALL',
  signal?: AbortSignal
): Promise<Record<string, unknown> & { scorecard: StockPickScorecardResponse }> {
  const url = `${getApiBaseUrl()}/api/macro/recommendations/scorecard/score?country=${encodeURIComponent(country)}&use_live=true`;
  return requestJson<Record<string, unknown> & { scorecard: StockPickScorecardResponse }>(
    url,
    { ...jsonPostInit({}, signal), cache: 'no-store' },
    'Score forward stock picks failed'
  );
}
