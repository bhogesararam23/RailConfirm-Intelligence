'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { ApiFailure, checkHealth } from '@/lib/api';
import { fetchJournalSummary, localInput, trackBooking } from '@/lib/journal';
import type { JournalEntry, JournalSummary } from '@/lib/journal';
import type { PredictionRequest } from '@/lib/types';
import { toOffsetIso } from '@/lib/validation';

/** The time the form already knows, or this minute for the person to correct. */
function initialSeenAt(request: PredictionRequest): string {
  const times = request.passengers.map((p) => p.current_status_observed_at);
  const known = times.every((t) => t && t === times[0]) ? times[0] : null;
  return known ? known.slice(0, 16) : localInput();
}

/**
 * Offers to follow this booking until its chart is prepared.
 *
 * Shown only when the server can do it. Contributing is a second, unticked choice with the
 * full notice beside it, and it is offered here because afterwards the outcome is known.
 */
export function TrackBookingPanel({ request }: { request: PredictionRequest }) {
  const [summary, setSummary] = useState<JournalSummary | null>(null);
  const [seenAt, setSeenAt] = useState(() => initialSeenAt(request));
  const [contribute, setContribute] = useState(false);
  const [tracked, setTracked] = useState<JournalEntry | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let mounted = true;
    checkHealth()
      .then((health) => (health.outcome_journal?.enabled ? fetchJournalSummary() : null))
      .then((loaded) => {
        if (mounted) setSummary(loaded);
      })
      .catch(() => {
        // Tracking is an extra. The report above stands without it.
      });
    return () => {
      mounted = false;
    };
  }, []);

  if (!summary) return null;

  if (tracked) {
    return (
      <section
        aria-label="Track this booking"
        role="status"
        className="mt-6 rounded-lg border border-emerald-300 bg-emerald-50 p-5 text-sm text-emerald-950"
      >
        <p className="font-semibold">
          Tracking {tracked.train_number} on {tracked.journey_date}
        </p>
        <p className="mt-1">
          {tracked.contribution.state === 'consented'
            ? 'It will be offered to research after the journey, unless you withdraw it first.'
            : 'It stays on this machine and is not offered to research.'}
        </p>
        <Link href="/journal" className="mt-2 inline-block font-medium underline">
          Go to tracked bookings
        </Link>
      </section>
    );
  }

  const start = async () => {
    const observedAt = toOffsetIso(seenAt);
    if (!observedAt) {
      setError('Enter when you last saw these statuses.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      setTracked(
        await trackBooking({
          journey: request.journey,
          target: request.target ?? 'final_chart_cnf',
          passengers: request.passengers.map(({ original_status, current_status }) => ({
            original_status,
            current_status,
          })),
          observed_at: observedAt,
          contribute,
          notice_version: contribute ? summary.notice.version : null,
        }),
      );
    } catch (failure) {
      setError(failure instanceof ApiFailure ? failure.message : 'The backend did not answer.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <section
      aria-label="Track this booking"
      className="mt-6 rounded-lg border border-gray-200 bg-white p-5 text-sm text-gray-700 shadow-sm"
    >
      <h2 className="text-base font-semibold text-gray-900">Track this booking</h2>
      <p className="mt-1 max-w-2xl">
        Keep it on this machine, add later status checks, and record what the final chart says.
        It is removed {summary.retention_days} days after the journey, or whenever you delete it.
      </p>

      <label htmlFor="track-seen-at" className="mt-4 block text-xs font-medium text-gray-700">
        When did you last see these statuses?
      </label>
      <input
        id="track-seen-at"
        type="datetime-local"
        value={seenAt}
        onChange={(event) => setSeenAt(event.target.value)}
        className="mt-1 rounded-md border border-gray-300 px-3 py-1.5 text-sm shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
      />

      {summary.contribution_available && (
        <div className="mt-4 rounded-md border border-gray-200 bg-gray-50 p-3">
          <div className="flex items-start gap-2">
            <input
              id="track-contribute"
              type="checkbox"
              checked={contribute}
              onChange={(event) => setContribute(event.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-gray-300 text-blue-600 focus:ring-2 focus:ring-blue-500"
            />
            <label htmlFor="track-contribute">
              I have read the notice, everyone on this ticket agrees, and I contribute this
              booking to research.
              <span className="block text-xs text-gray-600">
                Optional. You can choose this only now, and only until two days before the journey,
                while no chart exists. You can withdraw later.
              </span>
            </label>
          </div>
          <details className="mt-2 text-xs">
            <summary className="cursor-pointer font-medium text-blue-700">
              Read the notice (version {summary.notice.version})
            </summary>
            <pre className="mt-2 max-h-72 overflow-auto whitespace-pre-wrap rounded border border-gray-200 bg-white p-3 font-mono text-[11px] text-gray-800">
              {summary.notice.text}
            </pre>
          </details>
        </div>
      )}

      {error && (
        <p role="alert" className="mt-3 text-sm text-red-700">
          {error}
        </p>
      )}
      <button
        type="button"
        onClick={() => void start()}
        disabled={busy}
        className="mt-4 rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:bg-blue-400"
      >
        {busy ? 'Starting…' : 'Start tracking'}
      </button>
    </section>
  );
}
