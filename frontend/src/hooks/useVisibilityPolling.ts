import { useEffect, useRef } from 'react';

export interface UseVisibilityPollingOptions {
  enabled?: boolean;
  onResumeCooldownMs?: number;
}

/**
 * Visibility-gated polling hook:
 *  - Pauses interval ticks while `document.visibilityState !== 'visible'`
 *  - Deduplicates focus + visibilitychange bursts via `onResumeCooldownMs`
 *  - Supplies an AbortSignal that aborts overlapping runs and cleans up on unmount
 */
export function useVisibilityPolling(
  callback: (signal: AbortSignal) => void | Promise<void>,
  intervalMs: number,
  options: UseVisibilityPollingOptions = {}
): void {
  const { enabled = true, onResumeCooldownMs = 30000 } = options;
  const callbackRef = useRef(callback);
  callbackRef.current = callback;

  const lastRunAtRef = useRef<number>(0);
  const controllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!enabled) return;

    const invoke = () => {
      if (typeof document !== 'undefined' && document.visibilityState !== 'visible') {
        return;
      }
      lastRunAtRef.current = Date.now();
      controllerRef.current?.abort();
      const ctrl = new AbortController();
      controllerRef.current = ctrl;
      try {
        const res = callbackRef.current(ctrl.signal);
        if (res && typeof (res as Promise<void>).catch === 'function') {
          (res as Promise<void>).catch(() => {});
        }
      } catch {
        // Callers handle their own recoverable errors
      }
    };

    const handleResume = () => {
      if (typeof document !== 'undefined' && document.visibilityState !== 'visible') {
        return;
      }
      if (Date.now() - lastRunAtRef.current < onResumeCooldownMs) {
        return;
      }
      invoke();
    };

    const timerId = window.setInterval(invoke, intervalMs);
    window.addEventListener('focus', handleResume);
    document.addEventListener('visibilitychange', handleResume);

    return () => {
      window.clearInterval(timerId);
      window.removeEventListener('focus', handleResume);
      document.removeEventListener('visibilitychange', handleResume);
      controllerRef.current?.abort();
      controllerRef.current = null;
    };
  }, [enabled, intervalMs, onResumeCooldownMs]);
}
