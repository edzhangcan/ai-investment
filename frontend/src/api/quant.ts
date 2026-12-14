import {
  TooBusyRegimeResponse,
  TooBusyRebalancePayload,
  TooBusyRebalanceResponse,
  TooBusyBacktestResponse,
  TooBusyStrategyMode,
  TooBusyVolThrottleMode,
  TooBusyProfitLockMode,
} from '../types';
import { getApiBaseUrl, requestJson, jsonPostInit } from './http';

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

