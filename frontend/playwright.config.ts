import { defineConfig } from '@playwright/test';
import fs from 'fs';

const defaultBrowserPath = fs.existsSync('/usr/bin/brave-browser')
  ? '/usr/bin/brave-browser'
  : undefined;
const executablePath = process.env.CHROMIUM_PATH || defaultBrowserPath;

export default defineConfig({
  testDir: './e2e',
  timeout: 30000,
  retries: 0,
  workers: 1,
  use: {
    baseURL: 'http://localhost:3000',
    headless: true,
    launchOptions: {
      ...(executablePath ? { executablePath } : {}),
      args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-gpu', '--disable-dev-shm-usage'],
    },
  },
  webServer: {
    command: 'npm start',
    url: 'http://localhost:3000',
    reuseExistingServer: true,
    timeout: 30000,
  },
});
