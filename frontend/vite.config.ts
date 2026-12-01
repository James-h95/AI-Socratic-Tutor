import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In dev, Vite proxies /api to Django so the browser sees one origin
// (same as production, where Django serves the built app — DECISIONS.md D9).
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
