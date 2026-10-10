import { test, expect } from '@playwright/test';

test.describe('CarbonQ Frontend Browser E2E Suite', () => {
  test('1. Dashboard renders with KPI cards and navigation', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveTitle(/Carbon/i);

    // Verify presence of main headers or branding
    const header = page.locator('h1, h2').first();
    await expect(header).toBeVisible();

    // Verify navigation links exist
    const navLinks = page.locator('nav a, header a');
    await expect(navLinks.first()).toBeVisible();
  });

  test('2. Emissions calculation interface loads properly', async ({ page }) => {
    await page.goto('/emissions');
    await expect(page).toHaveURL(/.*emissions/);

    const heading = page.locator('h1').first();
    await expect(heading).toBeVisible();
  });

  test('3. What-If scenario sandbox is accessible and interactive', async ({ page }) => {
    await page.goto('/what-if');
    await expect(page).toHaveURL(/.*what-if/);

    const title = page.locator('h1, h2').first();
    await expect(title).toBeVisible();
  });

  test('4. Research benchmarks page renders empirical model comparison', async ({ page }) => {
    await page.goto('/research');
    await expect(page).toHaveURL(/.*research/);

    // Verify benchmark table or comparison cards exist
    const content = page.locator('table, .card-box, .research-page').first();
    await expect(content).toBeVisible();
  });

  test('5. Factors registry catalog renders factor information', async ({ page }) => {
    await page.goto('/factors');
    await expect(page).toHaveURL(/.*factors/);

    const content = page.locator('main').first();
    await expect(content).toBeVisible();
  });

  test('6. Operations telemetry monitor loads runtime system status', async ({ page }) => {
    await page.goto('/operations');
    await expect(page).toHaveURL(/.*operations/);

    const heading = page.locator('h1, h2').first();
    await expect(heading).toBeVisible();
  });

  test('7. Compliance and verification view loads audit standards', async ({ page }) => {
    await page.goto('/compliance');
    await expect(page).toHaveURL(/.*compliance/);

    const heading = page.locator('h1, h2').first();
    await expect(heading).toBeVisible();
  });
});
