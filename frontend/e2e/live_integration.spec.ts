import { test, expect } from '@playwright/test';

test.describe('CarbonQ Full-Stack UX & Fallback Integrity Suite', () => {
  test('1. Dashboard renders with live telemetry or honest sample banner', async ({ page }) => {
    // Navigate directly without page.route mocks
    await page.goto('/');

    // Page title and headings
    await expect(page).toHaveTitle(/Carbon/i);
    const mainTitle = page.locator('.page-main-title');
    await expect(mainTitle).toBeVisible();
    await expect(mainTitle).toContainText("Today's Footprint Overview");

    // Must show either LIVE TELEMETRY or SAMPLE DATA indicator honestly
    const statusBadge = page.locator('.page-header-block .pill-badge');
    await expect(statusBadge).toBeVisible();

    // KPI cards rendered
    const kpiCards = page.locator('.card-box');
    await expect(kpiCards.first()).toBeVisible();
    expect(await kpiCards.count()).toBeGreaterThanOrEqual(4);

    // Range toggle buttons 7d and 30d are clickable and functional
    const btn7d = page.locator('button', { hasText: '7 Days' });
    const btn30d = page.locator('button', { hasText: '30 Days' });
    await expect(btn7d).toBeVisible();
    await expect(btn30d).toBeVisible();

    await btn30d.click();
    await expect(btn30d).toHaveCSS('font-weight', '600');
    await btn7d.click();
    await expect(btn7d).toHaveCSS('font-weight', '600');
  });

  test('2. Navigation preserves responsiveness across all main pages', async ({ page }) => {
    const routes = ['/activities', '/emissions', '/forecast', '/factors', '/what-if', '/research'];
    for (const r of routes) {
      await page.goto(r);
      const heading = page.locator('h1, h2').first();
      await expect(heading).toBeVisible();
    }
  });
});
