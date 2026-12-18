import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  const isMobile = mode === 'mobile'
  return {
    base: isMobile ? './' : '/',
    plugins: [react()],
    server: {
      port: 3000,
      host: true
    },
    build: {
      target: isMobile ? 'es2020' : 'esnext',
      minify: 'esbuild',
      cssMinify: true,
      chunkSizeWarningLimit: 600,
      rollupOptions: {
        output: {
          manualChunks(id) {
            if (id.includes('node_modules')) {
              if (
                id.includes('/react/') ||
                id.includes('\\react\\') ||
                id.includes('/react-dom/') ||
                id.includes('\\react-dom\\') ||
                id.includes('/scheduler/') ||
                id.includes('\\scheduler\\')
              ) {
                return 'vendor-react'
              }
              if (id.includes('lucide-react')) {
                return 'vendor-icons'
              }
              if (id.includes('@capacitor')) {
                return 'vendor-capacitor'
              }
            }
          }
        }
      }
    }
  }
})
