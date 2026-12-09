import { defineConfig, devices } from '@playwright/test'

// Starts the backend (fresh SQLite DB, mock models) and the Vite dev server, then runs e2e/.
// Override the python executable with PYTHON=... (CI: plain `python`; local: the venv).
const isWin = process.platform === 'win32'
const PYTHON = process.env.PYTHON ?? (isWin ? '.venv\\Scripts\\python.exe' : '.venv/bin/python')
// Dedicated ports so a dev server (or another project's container) on 8000/5173 is never reused by mistake.
const API_PORT = process.env.E2E_API_PORT ?? '8765'
const WEB_PORT = process.env.E2E_WEB_PORT ?? '5174'

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: `http://localhost:${WEB_PORT}`,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: `${PYTHON} -m uvicorn tasteos_api.main:app --port ${API_PORT}`,
      cwd: '../backend',
      url: `http://localhost:${API_PORT}/health`,
      env: { DATABASE_URL: 'sqlite:///./e2e.db', SEED_DEMO: 'true' },
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: `npm run dev -- --strictPort --port ${WEB_PORT}`,
      url: `http://localhost:${WEB_PORT}`,
      env: { API_TARGET: `http://localhost:${API_PORT}` },
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
})
