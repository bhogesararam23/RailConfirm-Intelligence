import { test, expect } from '@playwright/test';

/**
 * Demonstration mode in a real browser (ADR-0053).
 *
 * The page is served against the ordinary backend, so these tests forward its API calls
 * to the demonstration backend Playwright also starts. Responses are the real ones.
 */
const API = `http://127.0.0.1:${process.env.BACKEND_PORT || '8010'}`;
const DEMO_API = `http://127.0.0.1:${process.env.DEMO_BACKEND_PORT || '8012'}`;

test.describe('Synthetic demonstration', () => {
  test.beforeEach(async ({ page }) => {
    await page.route(`${API}/**`, async (route) => {
      const response = await route.fetch({ url: route.request().url().replace(API, DEMO_API) });
      await route.fulfill({ response });
    });
  });

  test('answers a family booking and labels every figure synthetic', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByRole('complementary', { name: 'Demonstration mode' })).toBeVisible();

    await page.getByRole('button', { name: /Family Mixed WL & RAC/i }).click();
    await page.getByRole('button', { name: /Request estimate/i }).click();
    await expect(page.getByRole('heading', { name: /Prediction report/i })).toBeVisible();

    await expect(page.getByRole('note')).toContainText('SYNTHETIC DEMONSTRATION');
    const figures = page.getByTestId('target-event-probability');
    await expect(figures).toHaveCount(3);
    for (const figure of await figures.allTextContents()) {
      expect(figure).toMatch(/%/);
    }
    // Report heading, three passengers and the group.
    await expect(page.getByText('Synthetic data', { exact: true })).toHaveCount(5);
    await expect(page.getByText(/computer-generated records/).first()).toBeVisible();
    await expect(page.locator('code').filter({ hasText: 'demo_v1' })).toBeVisible();
  });

  test('answers the CNF-or-RAC question from its own artifact', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('button', { name: /Family Mixed WL & RAC/i }).click();
    await page.getByRole('radio', { name: 'CNF or RAC at final chart' }).check();
    await page.getByRole('button', { name: /Request estimate/i }).click();
    await expect(page.locator('code').filter({ hasText: 'demo_v1_cnf_or_rac' })).toBeVisible();
    await expect(page.getByTestId('target-event-probability').first()).toContainText('%');
  });

  test('still abstains on a status code it has no meaning for', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('button', { name: /Unmapped status code/i }).click();
    await page.getByRole('button', { name: /Request estimate/i }).click();
    await expect(page.getByRole('heading', { name: /Prediction report/i })).toBeVisible();
    await expect(page.getByTestId('target-event-probability')).toHaveCount(0);
    await expect(page.getByText(/no verified meaning yet/i).first()).toBeVisible();
  });

  test('keeps the synthetic label on a stored report and in the history list', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('button', { name: /Solo Waitlist/i }).click();
    await page.locator('#keep-report').check();
    await page.getByRole('button', { name: /Request estimate/i }).click();
    await expect(page.getByText(/Kept on this machine/i)).toBeVisible();

    await page.goto('/history');
    await expect(page.getByText('Synthetic data', { exact: true }).first()).toBeVisible();
    await page.getByRole('link', { name: /^Report / }).first().click();
    await expect(page.getByRole('note')).toContainText('SYNTHETIC DEMONSTRATION');
  });
});

test('an ordinary server shows no demonstration label', async ({ page }) => {
  const health = page.waitForResponse(`${API}/v1/health`);
  await page.goto('/');
  await health;
  await expect(page.getByRole('complementary', { name: 'Demonstration mode' })).toHaveCount(0);
});
