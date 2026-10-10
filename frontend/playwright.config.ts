import { defineConfig } from '@playwright/test';
import fs from 'fs';

let defaultBrowserPath: string | undefined = undefined;
try {
  if (fs.existsSync('/usr/bin/brave-browser')) {
    const real = fs.realpathSync('/usr/bin/brave-browser');
    if (fs.existsSync(real)) {
      defaultBrowserPath = '/usr/bin/brave-browser';
    }
  }
} catch {
  defaultBrowserPath = undefined;
}

const executablePath = process.env.CHROMIUM_PATH || defaultBrowserPath;
const port = process.env.PORT || '3005';

export default defineConfig({
  testDir: './e2e',
  timeout: 45000,
  retries: 0,
  workers: 1,
  use: {
    baseURL: `http://localhost:${port}`,
    headless: true,
    launchOptions: {
      ...(executablePath ? { executablePath } : {}),
      args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-gpu', '--disable-dev-shm-usage'],
    },
  },
  webServer: {
    command: `npx next start -p ${port}`,
    url: `http://localhost:${port}`,
    reuseExistingServer: false,
    timeout: 45000,
  },
});
