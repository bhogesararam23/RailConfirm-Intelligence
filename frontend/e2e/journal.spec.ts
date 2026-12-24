import { test, expect } from '@playwright/test';
import type { Page } from '@playwright/test';

/** The outcome journal in a real browser (ADR-0054). */
const API = `http://127.0.0.1:${process.env.BACKEND_PORT || '8010'}`;
const DEMO_API = `http://127.0.0.1:${process.env.DEMO_BACKEND_PORT || '8012'}`;
const DAY = 86_400_000;

/** A calendar date in India, which is what a journey date is. */
function indiaDate(daysAhead: number): string {
  return new Date(Date.now() + 5.5 * 3_600_000 + daysAhead * DAY).toISOString().slice(0, 10);
}

async function requestEstimate(page: Page, preset: RegExp, journeyDate: string) {
  await page.goto('/');
  await page.getByRole('button', { name: preset }).click();
  await page.locator('#journey_date').fill(journeyDate);
  // The form defaults to asking as of tomorrow, which is too late for a journey tomorrow.
  await page.locator('#prediction_at').fill(new Date().toISOString().slice(0, 16));
  await page.getByRole('button', { name: /Request estimate/i }).click();
  await expect(page.getByRole('heading', { name: /Prediction report/i })).toBeVisible();
}

test('tracks a booking privately from estimate to outcome, then deletes it', async ({ page }) => {
  const tomorrow = indiaDate(1);
  await requestEstimate(page, /Solo Waitlist/i, tomorrow);
  await page.getByRole('button', { name: 'Start tracking' }).click();
  await expect(page.getByText('It stays on this machine and is not offered to research.')).toBeVisible();
  await page.getByRole('link', { name: 'Go to tracked bookings' }).click();

  const booking = page.getByRole('article', { name: `Train 12301 on ${tomorrow}` });
  await expect(booking.getByText('Outcome needed')).toBeVisible();
  await expect(booking.getByText('No estimate was given')).toBeVisible();

  await booking.getByRole('button', { name: 'Record outcome' }).click();
  await booking.getByLabel('Passenger 1 final status').fill('my name');
  await booking.getByLabel('How do you know?').selectOption('chart_snapshot');
  await booking.getByRole('button', { name: 'Save outcome' }).click();
  await expect(booking.getByRole('alert')).toContainText('not a CNF, RAC or waitlist status');

  await booking.getByLabel('Passenger 1 final status').fill('RAC 4');
  await booking.getByRole('button', { name: 'Save outcome' }).click();
  await expect(booking.getByText('Outcome recorded')).toBeVisible();
  await expect(booking.getByText('RAC 4, so CNF at final chart did not happen')).toBeVisible();

  await page.reload();
  await expect(booking.getByText('Outcome recorded')).toBeVisible();
  await booking.getByRole('button', { name: 'Delete' }).click();
  await booking.getByRole('button', { name: 'Confirm delete' }).click();
  await expect(page.getByRole('status')).toContainText('Deleted 12301');
  await expect(booking).toHaveCount(0);
});

test('shows the whole notice before consent, and lets it be withdrawn', async ({ page }) => {
  const journeyDate = indiaDate(9);
  await requestEstimate(page, /Tatkal Quota WL/i, journeyDate);
  await page.getByText(/Read the notice/).click();
  await expect(page.getByText(/VOLUNTARY PARTICIPATION AND WITHDRAWAL RIGHTS/)).toBeVisible();
  await expect(page.locator('#track-contribute')).not.toBeChecked();
  await page.locator('#track-contribute').check();
  await page.getByRole('button', { name: 'Start tracking' }).click();
  await expect(page.getByText(/offered to research after the journey/)).toBeVisible();

  await page.goto('/operator');
  const card = page.getByRole('region', { name: 'Outcome journal' });
  await expect(card).toContainText('0 ready to collect · 1 still waiting');
  await expect(card.getByRole('button', { name: 'Collect all for review' })).toBeDisabled();

  await page.goto('/journal');
  const booking = page.getByRole('article', { name: `Train 12259 on ${journeyDate}` });
  await expect(booking.getByText('Waiting for the chart')).toBeVisible();
  await booking.getByRole('button', { name: 'Withdraw from research' }).click();
  await booking.getByRole('button', { name: 'Confirm withdrawal' }).click();
  await expect(booking.getByText('Withdrawn from research.')).toBeVisible();

  await page.goto('/operator');
  await expect(card).toContainText('0 still waiting · 1 left before collection');
});

test('keeps the synthetic label beside a demonstration estimate', async ({ page }) => {
  await page.route(`${API}/**`, async (route) => {
    const response = await route.fetch({ url: route.request().url().replace(API, DEMO_API) });
    await route.fulfill({ response });
  });
  await requestEstimate(page, /Solo Waitlist/i, indiaDate(6));
  await expect(page.locator('#track-seen-at')).toBeVisible();
  await expect(page.locator('#track-contribute')).toHaveCount(0);
  await page.getByRole('button', { name: 'Start tracking' }).click();
  await page.getByRole('link', { name: 'Go to tracked bookings' }).click();
  const booking = page.getByRole('article').first();
  await expect(booking.getByText('Synthetic data', { exact: true })).toBeVisible();
  await expect(booking.getByRole('cell', { name: /%/ })).toBeVisible();
});
