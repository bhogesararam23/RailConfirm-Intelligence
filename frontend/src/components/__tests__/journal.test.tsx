/**
 * The outcome journal pages.
 *
 * What matters here: consent is never pre-ticked, tracking is not offered by a server that
 * cannot do it, a refused save keeps what was typed, and nothing turns a handful of outcomes
 * into an accuracy claim.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { TrackBookingPanel } from '@/components/journal/TrackBookingPanel';
import { JournalList, inOrder } from '@/components/journal/JournalList';
import { describeOutcome } from '@/components/journal/JournalEntryCard';
import { JournalCollectionCard } from '@/components/operator/JournalCollectionCard';
import { OperatorBanner } from '@/components/operator/OperatorBanner';
import type { JournalEntry, JournalSummary } from '@/lib/journal';
import type { PredictionRequest } from '@/lib/types';

const SUMMARY: JournalSummary = {
  retention_days: 60,
  tracked: 1,
  waiting: 1,
  outcome_due: 0,
  recorded: 0,
  contribution_available: true,
  contribution_blocked_by: null,
  ready_for_collection: 0,
  consented_waiting: 0,
  left_before_collection: 0,
  notice: { version: '2026.1', text: 'THE WHOLE NOTICE', reviewed_by: 'maintainer' },
};

const ENTRY: JournalEntry = {
  entry_id: 'trk_1',
  stage: 'outcome_due',
  enrolled_at: '2026-10-21T08:00:00Z',
  expires_at: '2027-01-14T00:00:00+05:30',
  is_demonstration: false,
  train_number: '12301',
  journey_date: '2026-11-15',
  boarding_station: 'NDLS',
  destination_station: 'HWH',
  class_code: 'SL',
  quota_code: 'GN',
  target: 'final_chart_cnf',
  model_version: 'fixture_v1',
  registry_status: 'ready',
  passengers: [
    {
      original_status: 'GNWL/45',
      p_target_event: 0.7,
      abstention_reason: null,
      final_status: null,
      no_outcome_reason: null,
      target_event_happened: null,
    },
  ],
  observations: [{ observed_at: '2026-10-21T08:00:00Z', statuses: ['GNWL/12'] }],
  outcome: null,
  contribution: { state: 'consented', notice_version: '2026.1', submission_id: null },
};

const REQUEST: PredictionRequest = {
  journey: {
    train_number: '12301',
    journey_date: '2026-11-15',
    boarding_station: 'NDLS',
    destination_station: 'HWH',
    class_code: 'SL',
    quota_code: 'GN',
  },
  prediction_at: '2026-10-21T08:00:00Z',
  passengers: [{ original_status: 'GNWL/45', current_status: 'GNWL/12' }],
};

type Route = [method: string, path: string, status: number, body: unknown];

/** Answers by method and path, and fails loudly on a call the test did not expect. */
function serve(...routes: Route[]) {
  vi.mocked(fetch).mockImplementation(async (input, init) => {
    const path = new URL(String(input)).pathname;
    const match = routes.find(([method, p]) => method === (init?.method ?? 'GET') && p === path);
    if (!match) throw new Error(`Unexpected ${init?.method} ${path}`);
    return new Response(JSON.stringify(match[3]), {
      status: match[2],
      headers: { 'Content-Type': 'application/json' },
    });
  });
}

function bodyOf(method: string) {
  const call = vi.mocked(fetch).mock.calls.find((c) => c[1]?.method === method);
  return JSON.parse(String(call?.[1]?.body));
}

const refusal = (code: string, message: string) => ({
  error: message,
  details: [{ code, message, field: null }],
  request_id: 'req-1',
});

const health = (journal: object): Route => ['GET', '/v1/health', 200, { outcome_journal: journal }];

beforeEach(() => vi.stubGlobal('fetch', vi.fn()));
afterEach(() => vi.unstubAllGlobals());

describe('TrackBookingPanel', () => {
  it('offers nothing when the server keeps no journal', async () => {
    serve(health({}));
    const { container } = render(<TrackBookingPanel request={REQUEST} />);
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    expect(container).toBeEmptyDOMElement();
  });

  it('starts private: consent is unticked and not sent', async () => {
    serve(
      health({ enabled: true }),
      ['GET', '/v1/journal/summary', 200, SUMMARY],
      ['POST', '/v1/journal/entries', 201, { ...ENTRY, contribution: { ...ENTRY.contribution, state: 'none' } }],
    );
    render(<TrackBookingPanel request={REQUEST} />);
    expect(await screen.findByRole('checkbox')).not.toBeChecked();
    await userEvent.click(screen.getByRole('button', { name: 'Start tracking' }));
    expect(await screen.findByText(/not offered to research/)).toBeInTheDocument();
    expect(bodyOf('POST')).toMatchObject({ contribute: false, notice_version: null });
    expect(bodyOf('POST').observed_at).toMatch(/[+-]\d{2}:\d{2}$/);
  });

  it('names the notice that was on screen when consent is given', async () => {
    serve(
      health({ enabled: true }),
      ['GET', '/v1/journal/summary', 200, SUMMARY],
      ['POST', '/v1/journal/entries', 201, ENTRY],
    );
    render(<TrackBookingPanel request={REQUEST} />);
    expect(await screen.findByText('THE WHOLE NOTICE')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('checkbox'));
    await userEvent.click(screen.getByRole('button', { name: 'Start tracking' }));
    await screen.findByText(/offered to research after the journey/);
    expect(bodyOf('POST')).toMatchObject({ contribute: true, notice_version: '2026.1' });
  });

  it('does not ask for consent the server would refuse, and shows a refusal', async () => {
    serve(
      health({ enabled: true }),
      ['GET', '/v1/journal/summary', 200, { ...SUMMARY, contribution_available: false }],
      ['POST', '/v1/journal/entries', 409, refusal('ALREADY_TRACKED', 'Already tracked.')],
    );
    render(<TrackBookingPanel request={REQUEST} />);
    await userEvent.click(await screen.findByRole('button', { name: 'Start tracking' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Already tracked.');
    expect(screen.queryByRole('checkbox')).toBeNull();
  });
});

describe('JournalList', () => {
  const listed = (...entries: JournalEntry[]): Route => [
    'GET',
    '/v1/journal/entries',
    200,
    { entries, count: entries.length },
  ];

  it('tells "off" apart from "failed" and "empty"', async () => {
    serve(['GET', '/v1/journal/entries', 403, refusal('JOURNAL_DISABLED', 'Off.')]);
    const first = render(<JournalList />);
    expect(await screen.findByText('Tracking is off on this server')).toBeInTheDocument();
    first.unmount();

    serve(['GET', '/v1/journal/entries', 500, refusal('INTERNAL_ERROR', 'Broken.')]);
    const second = render(<JournalList />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Broken.');
    serve(listed());
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByText('No tracked bookings')).toBeInTheDocument();
    second.unmount();
  });

  it('puts bookings that need an outcome first', () => {
    const at = (stage: JournalEntry['stage'], journey_date: string) => ({ ...ENTRY, stage, journey_date });
    const ordered = inOrder([
      at('recorded', '2026-11-01'),
      at('waiting', '2026-12-01'),
      at('outcome_due', '2026-11-20'),
      at('outcome_due', '2026-11-10'),
    ]);
    expect(ordered.map((e) => e.journey_date)).toEqual([
      '2026-11-10', '2026-11-20', '2026-12-01', '2026-11-01',
    ]);
  });

  it('requires a source, keeps the input after a refusal, and shows the result unscored', async () => {
    serve(listed(ENTRY), [
      'PUT', '/v1/journal/entries/trk_1/outcome', 422, refusal('UNREADABLE_STATUS', 'Cannot read that.'),
    ]);
    render(<JournalList />);
    await userEvent.click(await screen.findByRole('button', { name: 'Record outcome' }));
    await userEvent.click(screen.getByRole('button', { name: 'Save outcome' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Enter a status for passenger 1.');
    await userEvent.type(screen.getByLabelText('Passenger 1 final status'), 'RAC 4');
    await userEvent.click(screen.getByRole('button', { name: 'Save outcome' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Say how you learned the outcome.');
    await userEvent.selectOptions(screen.getByLabelText('How do you know?'), 'chart_snapshot');
    await userEvent.click(screen.getByRole('button', { name: 'Save outcome' }));
    expect(await screen.findByText('Cannot read that.')).toBeInTheDocument();
    expect(screen.getByLabelText('Passenger 1 final status')).toHaveValue('RAC 4');

    const done: JournalEntry = {
      ...ENTRY,
      stage: 'recorded',
      passengers: [{ ...ENTRY.passengers[0], final_status: 'RAC 4', target_event_happened: false }],
      outcome: { observed_at: '2026-11-15T08:00:00Z', method: 'chart_snapshot', corrections: 0 },
    };
    serve(['PUT', '/v1/journal/entries/trk_1/outcome', 200, done]);
    await userEvent.click(screen.getByRole('button', { name: 'Save outcome' }));
    expect(await screen.findByText('RAC 4, so CNF at final chart did not happen')).toBeInTheDocument();
    expect(screen.getByText('70.0%')).toBeInTheDocument();
    expect(screen.getByText(/No accuracy score is shown/)).toBeInTheDocument();
  });

  it('sends a reason instead of a status when there is none', async () => {
    serve(listed(ENTRY), ['PUT', '/v1/journal/entries/trk_1/outcome', 200, ENTRY]);
    render(<JournalList />);
    await userEvent.click(await screen.findByRole('button', { name: 'Record outcome' }));
    await userEvent.selectOptions(
      screen.getByLabelText('Or no final status, because'), 'user_cancelled',
    );
    await userEvent.selectOptions(screen.getByLabelText('How do you know?'), 'passenger_submission');
    await userEvent.click(screen.getByRole('button', { name: 'Save outcome' }));
    await vi.waitFor(() =>
      expect(bodyOf('PUT').passengers).toEqual([{ no_outcome_reason: 'user_cancelled' }]),
    );
  });

  it('adds a later check to the row it belongs to', async () => {
    const waiting: JournalEntry = { ...ENTRY, stage: 'waiting' };
    serve(listed(waiting), [
      'POST', '/v1/journal/entries/trk_1/observations', 201,
      { ...waiting, observations: [...waiting.observations, { observed_at: '2026-11-01T08:00:00Z', statuses: ['RAC 2'] }] },
    ]);
    render(<JournalList />);
    await userEvent.click(await screen.findByRole('button', { name: 'Add status check' }));
    const field = screen.getByLabelText('Passenger 1 status');
    expect(field).toHaveValue('GNWL/12');
    await userEvent.clear(field);
    await userEvent.type(field, 'RAC 2');
    await userEvent.click(screen.getByRole('button', { name: 'Save status check' }));
    expect(await screen.findByText('GNWL/45 → GNWL/12 → RAC 2')).toBeInTheDocument();
  });

  it('corrects an outcome without moving the time it was seen', async () => {
    const recorded: JournalEntry = {
      ...ENTRY,
      stage: 'recorded',
      passengers: [{ ...ENTRY.passengers[0], final_status: 'CNF', target_event_happened: true }],
      outcome: { observed_at: '2026-11-15T03:30:00Z', method: 'chart_snapshot', corrections: 0 },
    };
    serve(listed(recorded), ['PUT', '/v1/journal/entries/trk_1/outcome', 200, recorded]);
    render(<JournalList />);
    await userEvent.click(await screen.findByRole('button', { name: 'Correct outcome' }));
    await userEvent.click(screen.getByRole('button', { name: 'Save outcome' }));
    await vi.waitFor(() =>
      expect(Date.parse(bodyOf('PUT').observed_at)).toBe(Date.parse('2026-11-15T03:30:00Z')),
    );
  });

  it('locks a collected booking, and says what a delete did to the research copy', async () => {
    const collected: JournalEntry = {
      ...ENTRY,
      contribution: { state: 'submitted', notice_version: '2026.1', submission_id: 'SUB_anon_1' },
    };
    serve(listed(collected), [
      'DELETE', '/v1/journal/entries/trk_1', 200, { entry_id: 'trk_1', cohort_record: 'withdrawn' },
    ]);
    render(<JournalList />);
    const card = await screen.findByRole('article');
    expect(within(card).getByText('SUB_anon_1')).toBeInTheDocument();
    expect(within(card).queryByRole('button', { name: /outcome|check/i })).toBeNull();
    await userEvent.click(within(card).getByRole('button', { name: 'Delete' }));
    expect(within(card).getByText(/withdrawn from research first/)).toBeInTheDocument();
    await userEvent.click(within(card).getByRole('button', { name: 'Confirm delete' }));
    expect(await screen.findByRole('status')).toHaveTextContent('research copy was erased');
    expect(screen.queryByRole('article')).toBeNull();
  });

  it('keeps the booking when a delete is refused', async () => {
    serve(listed(ENTRY), [
      'DELETE', '/v1/journal/entries/trk_1', 409, refusal('COHORT_UNAVAILABLE', 'Unreadable cohort.'),
    ]);
    render(<JournalList />);
    await userEvent.click(await screen.findByRole('button', { name: 'Delete' }));
    await userEvent.click(screen.getByRole('button', { name: 'Confirm delete' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Unreadable cohort.');
    expect(screen.getByRole('article')).toBeInTheDocument();
  });
});

it('describes a missing outcome without calling it a failure', () => {
  const passenger = { ...ENTRY.passengers[0], no_outcome_reason: 'train_cancelled' as const };
  expect(describeOutcome(passenger, 'final_chart_cnf')).toBe('Train was cancelled');
});

describe('operator side', () => {
  it('collects everything that is ready and reports the ones without an outcome', async () => {
    serve(
      ['GET', '/v1/journal/summary', 200, { ...SUMMARY, ready_for_collection: 3 }],
      ['POST', '/v1/operator/journal/collect', 200, { batch_id: 'JOURNAL_COHORT', collected: 3, without_outcome: 1 }],
    );
    const onCollected = vi.fn();
    render(<JournalCollectionCard onCollected={onCollected} />);
    await userEvent.click(await screen.findByRole('button', { name: 'Collect all for review' }));
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Collected 3 bookings into JOURNAL_COHORT, 1 without an outcome.',
    );
    expect(onCollected).toHaveBeenCalledOnce();
  });

  it('explains why collection is blocked', async () => {
    serve(['GET', '/v1/journal/summary', 200, {
      ...SUMMARY, ready_for_collection: 3, contribution_blocked_by: 'notice_not_reviewed',
    }]);
    render(<JournalCollectionCard onCollected={vi.fn()} />);
    expect(await screen.findByText(/No one has recorded a review/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Collect all for review' })).toBeDisabled();
  });

  it('hides the card when the journal is off, and reports any other failure', async () => {
    serve(['GET', '/v1/journal/summary', 403, refusal('JOURNAL_DISABLED', 'Off.')]);
    const off = render(<JournalCollectionCard onCollected={vi.fn()} />);
    await vi.waitFor(() => expect(fetch).toHaveBeenCalled());
    expect(off.container).toBeEmptyDOMElement();
    off.unmount();

    serve(['GET', '/v1/journal/summary', 500, refusal('storage_unavailable', 'Damaged file.')]);
    render(<JournalCollectionCard onCollected={vi.fn()} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Damaged file.');
  });

  it('stops calling the workspace synthetic once people have contributed', () => {
    render(<OperatorBanner syntheticOnly={false} />);
    expect(screen.getByRole('region')).toHaveTextContent('came from people who consented');
    expect(screen.queryByText(/strictly on local synthetic fixtures/)).toBeNull();
  });
});
