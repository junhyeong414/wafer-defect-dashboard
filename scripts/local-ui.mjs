// Use the project's Vite configuration, but isolate .env, assets and traffic from deployments.
import { build, preview } from 'vite'

const config = {
  envFile: false,
  mode: 'wafer-local',
  define: { 'import.meta.env.VITE_API_BASE': JSON.stringify('') },
  build: { outDir: process.argv[2], emptyOutDir: false },
  plugins: [{
    name: 'waferiq-local-fonts',
    transformIndexHtml: (html) => html.replace(/<link[^>]+https:\/\/fonts\.(?:googleapis|gstatic)\.com[^>]*>/g, ''),
  }],
  preview: {
    host: '127.0.0.1', port: 5173, strictPort: true, cors: false,
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
}
await build(config)
await preview(config)
