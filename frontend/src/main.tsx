import React, { Suspense, lazy } from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import { LanguageProvider } from './context/LanguageContext'
import { ThemeProvider } from './context/ThemeContext'
import { ErrorBoundary } from './components/ErrorBoundary'
import { isMobileAppMode } from './api/http'
import './index.css'

const MobileAppShell = lazy(() =>
  import('./mobile/MobileAppShell').then((m) => ({ default: m.MobileAppShell }))
)

const useMobileShell = isMobileAppMode()

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ErrorBoundary>
      <ThemeProvider>
        <LanguageProvider>
          {useMobileShell ? (
            <Suspense
              fallback={
                <div className="min-h-screen bg-canvas text-content-muted flex items-center justify-center text-xs font-mono">
                  Loading Prism Loop Mobile...
                </div>
              }
            >
              <MobileAppShell />
            </Suspense>
          ) : (
            <App />
          )}
        </LanguageProvider>
      </ThemeProvider>
    </ErrorBoundary>
  </React.StrictMode>,
)

if (typeof window !== 'undefined' && 'serviceWorker' in navigator) {
  const cap = (window as unknown as { Capacitor?: { isNativePlatform?: () => boolean } }).Capacitor;
  const isNative = Boolean(cap && typeof cap.isNativePlatform === 'function' && cap.isNativePlatform());
  const isSecure = window.location.protocol === 'https:' || window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
  if (!isNative && isSecure) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('/sw.js').catch(() => {});
    });
  }
}
