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
