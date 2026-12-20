import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // Plotly's has-hover dependency reads global.matchMedia in the browser.
  optimizeDeps: { esbuildOptions: { define: { global: 'globalThis' } } },
  resolve: { alias: [{ find: /^buffer$/, replacement: 'buffer/' }] },
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
})
