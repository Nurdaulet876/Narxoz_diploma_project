/// <reference types="vitest" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// В режиме разработки запросы /api проксируются на бэкенд (FastAPI на :8000)
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': process.env.VITE_PROXY_TARGET ?? 'http://localhost:8000' } },
  preview: { port: 4173, proxy: { '/api': process.env.VITE_PROXY_TARGET ?? 'http://localhost:8000' } },
  test: { environment: 'jsdom', globals: true, setupFiles: './src/test/setup.ts', include: ['src/**/*.test.{ts,tsx}'] },
})
