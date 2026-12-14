import {
  StockAnalysisResponse,
  RefreshRecommendationsResponse,
  SecFilingsResponse,
  DebateData,
  KellySizePayload,
  KellyResult,
  StockPickScorecardResponse,
} from '../types';
import { getApiBaseUrl, requestJson, jsonPostInit } from './http';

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

export async function fetchStockBacktestApi<T = unknown>(
  symbol: string,
  benchmark: string = 'SPY',
  lang: string = 'en',
  signal?: AbortSignal
): Promise<T> {
  const clean = encodeURIComponent(symbol.trim().toUpperCase());
  const url = `${getApiBaseUrl()}/api/stock/${clean}/backtest?benchmark=${encodeURIComponent(benchmark)}&lang=${lang}`;
  return requestJson<T>(url, { signal }, 'Fetch stock backtest failed');
}

