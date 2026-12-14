import { defineConfig } from '@playwright/test'

// E2E-тесты запускаются против уже поднятого стека (docker compose up или dev-серверы).
// Адрес можно переопределить: E2E_BASE_URL=http://localhost:8080 npm run test:e2e
export default defineConfig({
  testDir: './e2e',
  timeout: 60_000,
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:5173',
    trace: 'retain-on-failure',
    // при необходимости можно указать свой Chromium: PW_CHROMIUM_PATH=/path/to/chrome
    launchOptions: process.env.PW_CHROMIUM_PATH ? { executablePath: process.env.PW_CHROMIUM_PATH } : {},
  },
  reporter: 'list',
})
