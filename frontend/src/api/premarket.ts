import {
  DiscordAlertDispatchResponse,
  PreMarketBriefingResponse,
  PreMarketScorecardResponse,
  QuantStrategyProfile,
} from '../types';
import { getApiBaseUrl, requestJson, jsonPostInit } from './http';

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
  strategyProfile?: QuantStrategyProfile,
  signal?: AbortSignal
): Promise<Record<string, unknown> & { scorecard: PreMarketScorecardResponse }> {
  const qs = new URLSearchParams({ market, use_live: 'true' });
  if (strategyProfile) qs.set('strategy_profile', strategyProfile);
  const url = `${getApiBaseUrl()}/api/pre-market/scorecard/capture?${qs.toString()}`;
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

