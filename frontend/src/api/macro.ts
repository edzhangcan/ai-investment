import { MacroDashboardResponse, MacroQuantRegimeResponse } from '../types';
import { getApiBaseUrl, requestJson } from './http';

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

