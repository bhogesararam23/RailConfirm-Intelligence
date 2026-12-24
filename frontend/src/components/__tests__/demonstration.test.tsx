/**
 * Demonstration figures come from generated rows (ADR-0053). These tests hold the one
 * rule that makes showing them acceptable: the label is there, and only when it is true.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { DemonstrationBanner } from '@/components/layout/DemonstrationBanner';
import { PredictionResult } from '@/components/prediction/PredictionResult';
import { DEMONSTRATION_FALLBACK_NOTICE, isDemonstrationVersion } from '@/lib/demonstration';
import { describeBasis } from '@/lib/statusUtils';
import type { PredictionResponse } from '@/lib/types';

const report = (overrides: Partial<PredictionResponse> = {}): PredictionResponse => ({
  prediction_id: 'a1b2c3d4-0000-0000-0000-000000000001',
  target: 'final_chart_cnf',
  target_definition: 'Probability of CNF at final chart.',
  prediction_at: '2026-12-10T08:00:00Z',
  created_at: '2026-12-10T08:00:01Z',
  model_version: 'demo_v1',
  registry_status: 'demonstration',
  is_demonstration: true,
  demonstration_notice: 'SYNTHETIC DEMONSTRATION: generated bookings.',
  feature_schema_version: '3.0.0',
  evidence_coverage: 'sufficient',
  is_supported: true,
  passenger_count: 1,
  passenger_outcomes: [
    {
      passenger_id: 'p1',
      original_status: 'GNWL/12',
      original_status_normalized: 'WL',
      current_status: 'GNWL/4',
      current_status_normalized: 'WL',
      p_cnf: 0.6,
      p_rac: 0.2,
      p_wl: 0.1,
      p_cancelled: 0.05,
      p_other: 0.05,
      p_target_event: 0.6,
      is_supported: true,
      abstention_reason: null,
      basis: 'synthetic=true cohort=SL/GN/WL n=105 exact_status_match=true',
      parse_warnings: [],
    },
  ],
  group_outcome: null,
  limitations: [],
  warnings: [],
  outcome_classes: 'CNF, RAC, WL, CANCELLED, OTHER.',
  stored: false,
  report_url: null,
  retention_expires_at: null,
  ...overrides,
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('PredictionResult in demonstration mode', () => {
  it('shows the notice, a badge beside the figure, and a generated-data basis', () => {
    render(<PredictionResult result={report()} onReset={() => {}} />);
    expect(screen.getByRole('note')).toHaveTextContent('SYNTHETIC DEMONSTRATION');
    expect(screen.getAllByText('Synthetic data')).toHaveLength(2);
    expect(screen.getByText(/105 computer-generated records/)).toBeInTheDocument();
  });

  it('still warns when the server sent the flag without its text', () => {
    render(
      <PredictionResult result={report({ demonstration_notice: null })} onReset={() => {}} />,
    );
    expect(screen.getByRole('note')).toHaveTextContent(DEMONSTRATION_FALLBACK_NOTICE);
  });

  it('puts no synthetic label on an ordinary report, or on one stored before the field', () => {
    render(
      <PredictionResult
        result={report({ is_demonstration: undefined, model_version: 'baseline_v1' })}
        onReset={() => {}}
      />,
    );
    expect(screen.queryByRole('note')).not.toBeInTheDocument();
    expect(screen.queryByText('Synthetic data')).not.toBeInTheDocument();
  });
});

describe('DemonstrationBanner', () => {
  const health = (mode: boolean | undefined) =>
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(JSON.stringify({ status: 'ok', demonstration_mode: mode }))),
    );

  it('appears when the server reports demonstration mode', async () => {
    health(true);
    render(<DemonstrationBanner />);
    expect(await screen.findByRole('complementary')).toHaveTextContent('Synthetic demonstration');
  });

  it.each([false, undefined])('stays hidden when the server reports %s', async (mode) => {
    health(mode);
    render(<DemonstrationBanner />);
    await waitFor(() => expect(fetch).toHaveBeenCalled());
    expect(screen.queryByRole('complementary')).not.toBeInTheDocument();
  });

  it('claims nothing when health cannot be read', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('offline'))));
    render(<DemonstrationBanner />);
    await waitFor(() => expect(fetch).toHaveBeenCalled());
    expect(screen.queryByRole('complementary')).not.toBeInTheDocument();
  });
});

describe('labels derived from text', () => {
  it('recognises a demonstration version and describes a real basis as historical', () => {
    expect(isDemonstrationVersion('demo_v1')).toBe(true);
    expect(isDemonstrationVersion('baseline_v1')).toBe(false);
    expect(describeBasis('cohort=SL/GN/WL n=9 exact_status_match=true')).toContain(
      '9 historical records',
    );
  });
});
