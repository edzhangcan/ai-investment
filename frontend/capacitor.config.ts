import type { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'com.prismloop.kanban',
  appName: 'Prism Loop',
  webDir: 'dist',
  server: {
    // Use http://localhost scheme so Android 10 WebView can connect cleanly to BOTH
    // Cloud HTTPS endpoints AND private Tailscale / LAN HTTP backends without mixed-content blocks.
    androidScheme: 'http',
    cleartext: true,
  },
  android: {
    backgroundColor: '#161514',
    allowMixedContent: true,
  },
  plugins: {
    LocalNotifications: {
      iconColor: '#B84A27',
    },
    StatusBar: {
      overlaysWebView: false,
      style: 'DARK',
      backgroundColor: '#161514',
    },
  },
};

export default config;
