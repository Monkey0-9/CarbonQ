import { test, expect } from '@playwright/test';

test.describe('CarbonQ Frontend Browser E2E Suite', () => {
  test.beforeEach(async ({ page }) => {
    // Hermetic API route mocking for browser E2E isolation
    await page.route('**/api/v1/factors', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          registry_hash: 'c62b62ae7715462442172fb8eb594f211a62bc4a008e89d0af28edc4800c12be',
          total_factors: 2,
          standards: ['ISO 14064-1', 'GHG Protocol'],
          factors: [
            {
              id: 'trans_car_petrol_compact_arai2024',
              category: 'transport',
              subcategory: 'car_petrol_compact',
              scope: 'Scope 3',
              co2e_factor: 0.142,
              primary_unit: 'km',
              uncertainty_pct: 6.5,
              source_authority: 'ARAI BS-VI Type Approval',
              version: '2024.1',
              description: 'Petrol Car (Compact <1200cc, BS-VI)',
            },
            {
              id: 'elec_grid_in_cea_v22_net',
              category: 'electricity',
              subcategory: 'grid_power_net',
              scope: 'Scope 2',
              co2e_factor: 0.716,
              primary_unit: 'kWh',
              uncertainty_pct: 4.2,
              source_authority: 'Central Electricity Authority (CEA)',
              version: 'v22.0',
              description: 'Baseload Grid Electricity (Net)',
            },
          ],
        }),
      });
    });

    await page.route('**/api/v1/activities/preview', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          category: 'transport',
          activity_type: 'car_petrol_compact',
          raw_quantity: 42.0,
          raw_unit: 'km',
          normalized_quantity: 42.0,
          normalized_unit: 'km',
          factor_id: 'trans_car_petrol_compact_arai2024',
          factor_value: 0.142,
          authority: 'ARAI BS-VI',
          region: 'IN-NAT',
          version: '2024.1',
          uncertainty_pct: 6.5,
          co2e_kg: 5.964,
          uncertainty_kg: 0.3877,
          trace_equation: '42.0 km × 0.14200 kg CO2e/km (ARAI v2024.1) = 5.9640 kg CO2e (±6.5%)',
          calculation_engine_version: '1.3.0',
        }),
      });
    });

    await page.route('**/api/v1/activities*', async (route) => {
      const method = route.request().method();
      if (method === 'POST') {
        await route.fulfill({
          status: 201,
          contentType: 'application/json',
          body: JSON.stringify({
            id: 'act-e2e-001',
            user_id: 'e2e-user',
            activity_date: '2026-10-10',
            category: 'transport',
            activity_type: 'car_petrol_compact',
            raw_quantity: 42.0,
            raw_unit: 'km',
            normalized_quantity: 42.0,
            normalized_unit: 'km',
            factor_id: 'trans_car_petrol_compact_arai2024',
            quality_grade: 'tier3_sensor_telemetry',
            location: 'Bengaluru, IN',
            source: 'Sensor Telemetry (Tier 3)',
            co2e_kg: 5.964,
            uncertainty_kg: 0.3877,
            uncertainty_pct: 6.5,
            factor_version: '2024.1',
            factor_source: 'ARAI BS-VI',
            calculation_engine_version: '1.3.0',
            is_deleted: false,
            created_at: '2026-10-10T09:00:00Z',
            updated_at: '2026-10-10T09:00:00Z',
          }),
        });
      } else {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            items: [
              {
                id: 'act-e2e-001',
                user_id: 'e2e-user',
                activity_date: '2026-10-10',
                category: 'transport',
                activity_type: 'car_petrol_compact',
                raw_quantity: 42.0,
                raw_unit: 'km',
                normalized_quantity: 42.0,
                normalized_unit: 'km',
                factor_id: 'trans_car_petrol_compact_arai2024',
                quality_grade: 'tier3_sensor_telemetry',
                location: 'Bengaluru, IN',
                source: 'Sensor Telemetry (Tier 3)',
                co2e_kg: 5.964,
                uncertainty_kg: 0.3877,
                uncertainty_pct: 6.5,
                factor_version: '2024.1',
                factor_source: 'ARAI BS-VI',
                calculation_engine_version: '1.3.0',
                is_deleted: false,
                created_at: '2026-10-10T09:00:00Z',
                updated_at: '2026-10-10T09:00:00Z',
              },
            ],
            total: 1,
            limit: 50,
            offset: 0,
          }),
        });
      }
    });

    await page.route('**/api/v1/forecast/7-day*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'success',
          user_id: 'e2e-user',
          origin_date: '2026-10-10',
          horizon_days: 7,
          model_version: 'carbonq-forecast-cqr:v1.0.0',
          confidence_level: 0.9,
          nominal_coverage_pct: 90.0,
          data_source: 'user_database',
          cumulative_projected_co2e: 54.44,
          historical: [
            { date: '2026-10-04', observed_co2e: 6.85 },
            { date: '2026-10-05', observed_co2e: 7.12 },
            { date: '2026-10-06', observed_co2e: 6.45 },
            { date: '2026-10-07', observed_co2e: 7.8 },
            { date: '2026-10-08', observed_co2e: 8.1 },
            { date: '2026-10-09', observed_co2e: 5.95 },
            { date: '2026-10-10', observed_co2e: 6.7 },
          ],
          forecast: [
            {
              date: '2026-10-11',
              horizon: 1,
              predicted_co2e: 7.55,
              lower_bound: 3.16,
              upper_bound: 11.94,
              interval_width: 8.78,
            },
            {
              date: '2026-10-12',
              horizon: 2,
              predicted_co2e: 7.62,
              lower_bound: 3.2,
              upper_bound: 12.04,
              interval_width: 8.84,
            },
            {
              date: '2026-10-13',
              horizon: 3,
              predicted_co2e: 7.7,
              lower_bound: 3.29,
              upper_bound: 12.11,
              interval_width: 8.82,
            },
            {
              date: '2026-10-14',
              horizon: 4,
              predicted_co2e: 7.82,
              lower_bound: 3.44,
              upper_bound: 12.2,
              interval_width: 8.76,
            },
            {
              date: '2026-10-15',
              horizon: 5,
              predicted_co2e: 7.95,
              lower_bound: 3.58,
              upper_bound: 12.32,
              interval_width: 8.74,
            },
            {
              date: '2026-10-16',
              horizon: 6,
              predicted_co2e: 7.85,
              lower_bound: 3.11,
              upper_bound: 12.59,
              interval_width: 9.48,
            },
            {
              date: '2026-10-17',
              horizon: 7,
              predicted_co2e: 7.95,
              lower_bound: 3.2,
              upper_bound: 12.7,
              interval_width: 9.5,
            },
          ],
          freshness_timestamp: '2026-10-10T09:30:00Z',
        }),
      });
    });

    await page.route('**/api/v1/forecast/evaluation*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          evaluation_timestamp: '2026-10-10T04:16:58Z',
          model_version: 'carbonq-forecast-cqr:v1.0.0',
          dataset_name: 'longitudinal_population.parquet',
          dataset_sha256: '599c0f832f8ed56ba811b30e80705affb4f52efbee1e4ce4e476e956c5813563',
          evaluation_period: 'Days 141 to 180',
          evaluated_sample_count: 5600,
          evaluated_personas_count: 50,
          nominal_coverage_pct: 90.0,
          empirical_coverage_pct: 94.96,
          mean_interval_width_kg: 8.9835,
          validation_status: 'Pass',
          overall_models: {
            carbonq_forecast_cqr: {
              mae_kg: 1.4717,
              rmse_kg: 2.0911,
              wape_pct: 20.69,
              empirical_coverage_pct: 94.96,
              mean_interval_width_kg: 8.9835,
            },
            persistence_naive_baseline: {
              mae_kg: 1.6152,
              rmse_kg: 2.5466,
              wape_pct: 22.71,
            },
            rolling_7d_mean_baseline: {
              mae_kg: 1.3802,
              rmse_kg: 2.0615,
              wape_pct: 19.41,
            },
          },
          relative_advantage: {
            mae_reduction_vs_persistence_pct: 8.88,
            mae_reduction_vs_rolling7_pct: -6.63,
          },
          by_horizon: {
            day_1: {
              forecast_mae: 1.296,
              forecast_rmse: 1.9299,
              persistence_mae: 1.4374,
              rolling7_mae: 1.2292,
              coverage_pct: 95.88,
              interval_width_kg: 8.7787,
              sample_count: 800,
            },
            day_7: {
              forecast_mae: 1.65,
              forecast_rmse: 2.25,
              persistence_mae: 1.85,
              rolling7_mae: 1.55,
              coverage_pct: 94.5,
              interval_width_kg: 9.5,
              sample_count: 800,
            },
          },
          duration_seconds: 14.5,
        }),
      });
    });
  });

  test('1. Dashboard renders with KPI cards and navigation', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveTitle(/Carbon/i);

    const header = page.locator('h1, h2').first();
    await expect(header).toBeVisible();

    const navLinks = page.locator('nav a, header a, aside a');
    await expect(navLinks.first()).toBeVisible();
  });

  test('2. Activity Logging: Schema input, live formula trace, submission, and audit table', async ({ page }) => {
    await page.goto('/activities');
    await expect(page).toHaveURL(/.*activities/);

    const title = page.locator('h1').first();
    await expect(title).toContainText(/Activity Logging/i);

    const quantityInput = page.locator('input[type="number"]').first();
    await expect(quantityInput).toBeVisible();
    await quantityInput.fill('42');

    const traceBox = page.locator('.card-box').filter({ hasText: /LIVE DETERMINISTIC CALCULATION TRACE/i });
    await expect(traceBox).toBeVisible();
    await expect(traceBox).toContainText(/kg CO₂e/i);

    const saveBtn = page.locator('button[type="submit"]').first();
    await expect(saveBtn).toBeVisible();
    await saveBtn.click();

    const ledgerTable = page.locator('table');
    await expect(ledgerTable).toBeVisible();
    await expect(ledgerTable).toContainText(/trans_car_petrol_compact_arai2024/i);
  });

  test('3. 7-Day Forecasting: Numeric axes, today divider, ribbons, and KPI analytics', async ({ page }) => {
    await page.goto('/forecast');
    await expect(page).toHaveURL(/.*forecast/);

    const title = page.locator('h1').first();
    await expect(title).toContainText(/7-Day Forward Carbon Projection/i);

    const svgChart = page.locator('svg').first();
    await expect(svgChart).toBeVisible();
    await expect(page.locator('text=TODAY').first()).toBeVisible();
    await expect(page.locator('text=3D CONFORMAL TRAJECTORY MANIFOLD')).toBeVisible();

    await expect(page.locator('text=CUMULATIVE 7-DAY EMISSIONS')).toBeVisible();
    await expect(page.locator('text=BACKTESTED MODEL ERROR')).toBeVisible();
    await expect(page.locator('text=EMPIRICAL CQR COVERAGE')).toBeVisible();

    const tableBtn = page.locator('button:has-text("Horizon Table")');
    if (await tableBtn.isVisible()) {
      await tableBtn.click();
      await expect(page.locator('text=Day +1')).toBeVisible();
      await expect(page.locator('text=Day +7')).toBeVisible();
    }
  });

  test('4. Emissions calculation interface loads canonical contracts', async ({ page }) => {
    await page.goto('/emissions');
    await expect(page).toHaveURL(/.*emissions/);

    const heading = page.locator('h1').first();
    await expect(heading).toBeVisible();
  });

  test('5. What-If scenario sandbox is accessible and interactive', async ({ page }) => {
    await page.goto('/what-if');
    await expect(page).toHaveURL(/.*what-if/);

    const title = page.locator('h1, h2').first();
    await expect(title).toBeVisible();
  });

  test('6. Research benchmarks page renders empirical model comparison', async ({ page }) => {
    await page.goto('/research');
    await expect(page).toHaveURL(/.*research/);

    const content = page.locator('table, .card-box, .research-page').first();
    await expect(content).toBeVisible();
  });

  test('7. Factors registry catalog renders factor information', async ({ page }) => {
    await page.goto('/factors');
    await expect(page).toHaveURL(/.*factors/);

    const content = page.locator('main, .factors-page, table, .card-box').first();
    await expect(content).toBeVisible();
  });

  test('8. Hybrid hero, theme toggle, Ctrl+K palette, and 3D manifold controls work', async ({ page }) => {
    await page.goto('/');

    // Signature hybrid physics-ML equation hero & TreeSHAP waterfall
    await expect(page.locator('text=PHYSICS-FIRST HYBRID EQUATION')).toBeVisible();
    await expect(page.locator('text=TREESHAP WATERFALL ATTRIBUTION')).toBeVisible();

    // Default White/Blue/Orange light theme + dark mode toggle
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
    const themeBtn = page.getByRole('button', { name: /Switch to dark theme/i });
    await themeBtn.click();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');

    // Global Ctrl+K opens Command Palette
    await page.keyboard.press('Control+k');
    const dialog = page.getByRole('dialog', { name: /Command palette/i });
    await expect(dialog).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(dialog).not.toBeVisible();

    // Emission manifold 2D/3D toggle
    await expect(page.locator('text=SPATIAL EMISSION & CONFORMAL MANIFOLD')).toBeVisible();
    const btn2d = page.getByRole('button', { name: '2D', exact: true });
    await btn2d.click();
    await expect(page.locator('.manifold-2d-list')).toBeVisible();
  });
});
