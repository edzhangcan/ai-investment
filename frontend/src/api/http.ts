export const getApiBaseUrl = (): string => {
  const env = (import.meta as unknown as { env?: Record<string, string | boolean | undefined> }).env;
  const configured = env?.VITE_API_BASE_URL;
  if (typeof configured === 'string' && configured.trim().length > 0) {
    return configured.replace(/\/+$/, '');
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

export function jsonPostInit(body: unknown, signal?: AbortSignal): RequestInit {
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  };
}

