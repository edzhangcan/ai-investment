export const MOBILE_API_URL_KEY = 'prism_mobile_api_url_v1';
export const MOBILE_API_TOKEN_KEY = 'prism_mobile_api_token_v1';

const normalizeBaseUrl = (raw: string): string => {
  const trimmed = raw.trim().replace(/\/+$/, '');
  if (!trimmed) return '';
  if (/^https?:\/\//i.test(trimmed)) return trimmed;
  return `http://${trimmed}`;
};

export const isMobileAppMode = (): boolean => {
  const env = (import.meta as unknown as { env?: Record<string, string | boolean | undefined> }).env;
  if (env?.VITE_APP_MODE === 'mobile' || env?.MODE === 'mobile') {
    return true;
  }
  if (typeof window !== 'undefined') {
    try {
      const cap = (window as unknown as { Capacitor?: { isNativePlatform?: () => boolean } }).Capacitor;
      if (cap && typeof cap.isNativePlatform === 'function' && cap.isNativePlatform()) {
        return true;
      }
      const params = new URLSearchParams(window.location.search);
      if (params.get('mobile') === '1' || params.get('pwa') === '1') {
        return true;
      }
      if (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) {
        return true;
      }
    } catch {
      // ignore
    }
  }
  return false;
};

export const getSavedApiBaseUrl = (): string => {
  if (typeof window === 'undefined') return '';
  try {
    return normalizeBaseUrl(window.localStorage.getItem(MOBILE_API_URL_KEY) || '');
  } catch {
    return '';
  }
};

export const setSavedApiBaseUrl = (url: string): string => {
  const clean = normalizeBaseUrl(url);
  if (typeof window !== 'undefined') {
    try {
      if (clean) window.localStorage.setItem(MOBILE_API_URL_KEY, clean);
      else window.localStorage.removeItem(MOBILE_API_URL_KEY);
    } catch {
      // ignore
    }
  }
  return clean;
};

export const getSavedApiToken = (): string => {
  if (typeof window === 'undefined') return '';
  try {
    return (window.localStorage.getItem(MOBILE_API_TOKEN_KEY) || '').trim();
  } catch {
    return '';
  }
};

export const setSavedApiToken = (token: string): void => {
  if (typeof window === 'undefined') return;
  try {
    const clean = token.trim();
    if (clean) window.localStorage.setItem(MOBILE_API_TOKEN_KEY, clean);
    else window.localStorage.removeItem(MOBILE_API_TOKEN_KEY);
  } catch {
    // ignore
  }
};

export const getApiBaseUrl = (): string => {
  const saved = getSavedApiBaseUrl();
  if (saved) {
    return saved;
  }
  const env = (import.meta as unknown as { env?: Record<string, string | boolean | undefined> }).env;
  const configured = env?.VITE_API_BASE_URL;
  if (typeof configured === 'string' && configured.trim().length > 0) {
    return normalizeBaseUrl(configured);
  }
  if (typeof window !== 'undefined' && window.location && window.location.hostname) {
    const isDev = Boolean(env?.DEV);
    if (isDev) {
      const host = window.location.hostname || '127.0.0.1';
      return `http://${host}:8000`;
    }
    return '';
  }
  return 'http://127.0.0.1:8000';
};

export interface BackendHealthProbeResult {
  ok: boolean;
  latencyMs: number;
  status?: number;
  service?: string;
  error?: string;
}

export async function probeBackendHealth(
  baseUrl: string,
  token?: string,
  allowSameOrigin: boolean = false
): Promise<BackendHealthProbeResult> {
  const clean = normalizeBaseUrl(baseUrl);
  if (!clean && !allowSameOrigin) {
    return { ok: false, latencyMs: 0, error: 'Server URL is empty' };
  }
  const prefix = clean;
  const t0 = performance.now();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 7000);
  try {
    const headers: Record<string, string> = {};
    if (token && token.trim()) {
      headers['X-Prism-Token'] = token.trim();
    }
    const res = await fetch(`${prefix}/api/health`, {
      method: 'GET',
      headers,
      signal: controller.signal,
    });
    const latencyMs = Math.round(performance.now() - t0);
    if (!res.ok) {
      return { ok: false, latencyMs, status: res.status, error: `HTTP ${res.status}` };
    }
    const body = await res.json();
    // Always verify auth against a token-guarded endpoint so missing/invalid MOBILE_API_TOKEN is detected immediately
    const authRes = await fetch(`${prefix}/api/health/diagnostics`, {
      method: 'GET',
      headers,
      signal: controller.signal,
    });
    if (authRes.status === 401) {
      return { ok: false, latencyMs, status: 401, error: 'API Token required or invalid (401)' };
    }
    return {
      ok: true,
      latencyMs,
      status: res.status,
      service: typeof body?.service === 'string' ? body.service : 'Prism Loop API',
    };
  } catch (err: unknown) {
    const latencyMs = Math.round(performance.now() - t0);
    const msg =
      err instanceof Error && err.name === 'AbortError'
        ? 'Connection timed out (7s)'
        : err instanceof Error
        ? err.message
        : 'Network unreachable';
    return { ok: false, latencyMs, error: msg };
  } finally {
    clearTimeout(timer);
  }
}

export async function requestJson<T>(
  url: string,
  init?: RequestInit,
  fallbackErrorMsg: string = 'API request failed'
): Promise<T> {
  const token = getSavedApiToken();
  const mergedHeaders = new Headers(init?.headers || {});
  if (token && !mergedHeaders.has('X-Prism-Token')) {
    mergedHeaders.set('X-Prism-Token', token);
  }
  const res = await fetch(url, { ...init, headers: mergedHeaders });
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

export function jsonPostInit(body: unknown, signal?: AbortSignal): RequestInit {
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  };
}
