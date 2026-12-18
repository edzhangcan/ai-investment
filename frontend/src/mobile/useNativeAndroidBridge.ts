import { useEffect, useState, useCallback } from 'react';
import { Capacitor } from '@capacitor/core';

const LOCAL_ALERTS_STORAGE_KEY = 'prism_mobile_local_alerts_v1';

/** Converts a target America/New_York HH:MM into the device's local wall-clock hour/minute. */
function convertEtToLocalClock(etHour: number, etMinute: number): { hour: number; minute: number } {
  try {
    const now = new Date();
    const etFmt = new Intl.DateTimeFormat('en-US', {
      timeZone: 'America/New_York',
      hour12: false,
      hour: '2-digit',
      minute: '2-digit',
    });
    const parts = etFmt.formatToParts(now);
    const curEtH = Number(parts.find((p) => p.type === 'hour')?.value ?? '0');
    const curEtM = Number(parts.find((p) => p.type === 'minute')?.value ?? '0');
    const curLocalTotal = now.getHours() * 60 + now.getMinutes();
    const curEtTotal = curEtH * 60 + curEtM;
    let offsetMin = curLocalTotal - curEtTotal;
    if (offsetMin > 720) offsetMin -= 1440;
    if (offsetMin < -720) offsetMin += 1440;
    const targetLocal = (etHour * 60 + etMinute + offsetMin + 1440) % 1440;
    return { hour: Math.floor(targetLocal / 60), minute: targetLocal % 60 };
  } catch {
    return { hour: etHour, minute: etMinute };
  }
}

export interface NativeAndroidBridgeOptions {
  isDarkTheme: boolean;
  onHardwareBack: () => boolean;
}

export function useNativeAndroidBridge({
  isDarkTheme,
  onHardwareBack,
}: NativeAndroidBridgeOptions) {
  const isNative = Capacitor.isNativePlatform();
  const [isOnline, setIsOnline] = useState<boolean>(
    typeof navigator !== 'undefined' ? navigator.onLine : true
  );
  const [resumeTick, setResumeTick] = useState<number>(0);
  const [localAlertsEnabled, setLocalAlertsEnabled] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem(LOCAL_ALERTS_STORAGE_KEY) === 'true';
    } catch {
      return false;
    }
  });

  // 1. Sync Android Status Bar with Paper & Vermilion Light / Obsidian Dark canvas
  useEffect(() => {
    if (!isNative) return;
    let active = true;
    import('@capacitor/status-bar')
      .then(async ({ StatusBar, Style }) => {
        if (!active) return;
        await StatusBar.setOverlaysWebView({ overlay: false }).catch(() => {});
        await StatusBar.setStyle({ style: isDarkTheme ? Style.Dark : Style.Light }).catch(() => {});
        await StatusBar.setBackgroundColor({
          color: isDarkTheme ? '#161514' : '#F4F2EC',
        }).catch(() => {});
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [isNative, isDarkTheme]);

  // 2. Android Hardware Back Button + Foreground Resume Listener
  useEffect(() => {
    if (!isNative) return;
    let removed = false;
    const handles: Array<{ remove: () => Promise<void> }> = [];
    let lastBackgroundAt = 0;

    import('@capacitor/app')
      .then(async ({ App }) => {
        if (removed) return;
        const backHandle = await App.addListener('backButton', () => {
          const handled = onHardwareBack();
          if (!handled) {
            App.exitApp().catch(() => {});
          }
        });
        handles.push(backHandle);

        const stateHandle = await App.addListener('appStateChange', ({ isActive }) => {
          if (!isActive) {
            lastBackgroundAt = Date.now();
          } else if (lastBackgroundAt > 0 && Date.now() - lastBackgroundAt > 30_000) {
            setResumeTick((n) => n + 1);
          }
        });
        handles.push(stateHandle);
      })
      .catch(() => {});

    return () => {
      removed = true;
      handles.forEach((h) => {
        h.remove().catch(() => {});
      });
    };
  }, [isNative, onHardwareBack]);

  // 3. Network Online / Offline Listener
  useEffect(() => {
    const onBrowserOnline = () => setIsOnline(true);
    const onBrowserOffline = () => setIsOnline(false);
    window.addEventListener('online', onBrowserOnline);
    window.addEventListener('offline', onBrowserOffline);

    let netHandle: { remove: () => Promise<void> } | null = null;
    if (isNative) {
      import('@capacitor/network')
        .then(async ({ Network }) => {
          const st = await Network.getStatus();
          setIsOnline(st.connected);
          netHandle = await Network.addListener('networkStatusChange', (s) => {
            setIsOnline(s.connected);
          });
        })
        .catch(() => {});
    }

    return () => {
      window.removeEventListener('online', onBrowserOnline);
      window.removeEventListener('offline', onBrowserOffline);
      if (netHandle) netHandle.remove().catch(() => {});
    };
  }, [isNative]);

  // 4. Haptic Light Tap Helper
  const triggerHaptic = useCallback(() => {
    if (!isNative) return;
    import('@capacitor/haptics')
      .then(({ Haptics, ImpactStyle }) => {
        Haptics.impact({ style: ImpactStyle.Light }).catch(() => {});
      })
      .catch(() => {});
  }, [isNative]);

  // 5. Schedule / Cancel Weekday 09:20 ET & 15:50 ET Local Trading Reminders
  const toggleLocalReminders = useCallback(
    async (enable: boolean, isZh: boolean): Promise<{ ok: boolean; message: string }> => {
      if (!isNative) {
        try {
          window.localStorage.setItem(LOCAL_ALERTS_STORAGE_KEY, String(enable));
        } catch {
          // ignore
        }
        setLocalAlertsEnabled(enable);
        return {
          ok: true,
          message: isZh
            ? enable
              ? '网页预览模式已记录提醒偏好（安装到 Android 手机后将触发系统通知）。'
              : '已关闭本地交易提醒。'
            : enable
            ? 'Preference saved (native Android alerts activate once installed on your Pixel).'
            : 'Local reminders disabled.',
        };
      }

      try {
        const { LocalNotifications } = await import('@capacitor/local-notifications');
        const weekdayIds = [2, 3, 4, 5, 6]; // Sun=1, Mon=2 .. Fri=6 in Capacitor Android
        const allIds = [
          ...weekdayIds.map((w) => ({ id: 9200 + w })),
          ...weekdayIds.map((w) => ({ id: 15500 + w })),
        ];

        await LocalNotifications.cancel({ notifications: allIds }).catch(() => {});

        if (!enable) {
          window.localStorage.setItem(LOCAL_ALERTS_STORAGE_KEY, 'false');
          setLocalAlertsEnabled(false);
          return {
            ok: true,
            message: isZh ? '已取消 09:20 / 15:50 ET 本地提醒。' : 'Cancelled 09:20 & 15:50 ET reminders.',
          };
        }

        const perm = await LocalNotifications.requestPermissions();
        if (perm.display !== 'granted') {
          return {
            ok: false,
            message: isZh
              ? '未授予通知权限，请在 Android 设置中开启 Prism Loop 通知。'
              : 'Notification permission denied — enable notifications in Android Settings.',
          };
        }

        const preClock = convertEtToLocalClock(9, 20);
        const eodClock = convertEtToLocalClock(15, 50);

        const notifications = [
          ...weekdayIds.map((weekday) => ({
            id: 9200 + weekday,
            title: isZh ? 'Prism Loop · 09:20 ET 盘前定调' : 'Prism Loop · 09:20 ET Pre-Market Kanban',
            body: isZh
              ? '盘前温度、隔夜期货与高风险事件日历已就绪，点击查看今日剧本。'
              : 'Overnight temperature, NQ=F sweeps & catalyst gate are ready for review.',
            schedule: { on: { weekday, hour: preClock.hour, minute: preClock.minute }, allowWhileIdle: true },
          })),
          ...weekdayIds.map((weekday) => ({
            id: 15500 + weekday,
            title: isZh ? 'Prism Loop · 15:50 ET 尾盘调仓窗口' : 'Prism Loop · 15:50 ET EoD Execution Window',
            body: isZh
              ? '距离收盘 10 分钟：立即核对目标仓位、高危事件护栏与整股调仓单。'
              : '10 minutes to close: check target allocation, catalyst guardrails & rebalance ticket.',
            schedule: { on: { weekday, hour: eodClock.hour, minute: eodClock.minute }, allowWhileIdle: true },
          })),
        ];

        await LocalNotifications.schedule({ notifications });
        window.localStorage.setItem(LOCAL_ALERTS_STORAGE_KEY, 'true');
        setLocalAlertsEnabled(true);
        return {
          ok: true,
          message: isZh
            ? '已开启工作日 09:20 ET & 15:50 ET Android 本地通知提醒。'
            : 'Scheduled weekday 09:20 ET & 15:50 ET Android local alerts.',
        };
      } catch (err: unknown) {
        return {
          ok: false,
          message: err instanceof Error ? err.message : 'Failed to configure local notifications',
        };
      }
    },
    [isNative]
  );

  return {
    isNative,
    isOnline,
    resumeTick,
    localAlertsEnabled,
    triggerHaptic,
    toggleLocalReminders,
  };
}
