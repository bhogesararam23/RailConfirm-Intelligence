'use client';

import React, { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { ApiFailure } from '@/lib/api';
import { deleteTrackedBooking, fetchJournalEntries, withdrawContribution } from '@/lib/journal';
import type { JournalEntry, JournalWithdrawal } from '@/lib/journal';
import { JournalEntryCard } from '@/components/journal/JournalEntryCard';
import { LoadingSpinner } from '@/components/ui/LoadingSpinner';

type LoadState = 'loading' | 'listed' | 'disabled' | 'error';

const STAGE_ORDER: Record<JournalEntry['stage'], number> = {
  outcome_due: 0,
  waiting: 1,
  recorded: 2,
};

/** Bookings that need something from the person first, then by journey date. */
export function inOrder(entries: JournalEntry[]): JournalEntry[] {
  return [...entries].sort(
    (a, b) =>
      STAGE_ORDER[a.stage] - STAGE_ORDER[b.stage] || a.journey_date.localeCompare(b.journey_date),
  );
}

function describeWithdrawal(result: JournalWithdrawal): string {
  switch (result.cohort_record) {
    case 'withdrawn':
    case 'already_withdrawn':
      return ' It was withdrawn from the research cohort. Its record there is marked withdrawn and left out of every export.';
    case 'not_found':
      return ' The research cohort no longer holds a copy.';
    default:
      return '';
  }
}

export function JournalList() {
  const [state, setState] = useState<LoadState>('loading');
  const [entries, setEntries] = useState<JournalEntry[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setEntries((await fetchJournalEntries()).entries);
      setState('listed');
    } catch (error) {
      setFailure(error instanceof ApiFailure ? error.message : 'The backend did not answer.');
      setState(error instanceof ApiFailure && error.code === 'JOURNAL_DISABLED' ? 'disabled' : 'error');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const replace = (updated: JournalEntry) =>
    setEntries((previous) =>
      previous.map((entry) => (entry.entry_id === updated.entry_id ? updated : entry)),
    );

  const remove = async (entry: JournalEntry) => {
    const result = await deleteTrackedBooking(entry.entry_id);
    setEntries((previous) => previous.filter((other) => other.entry_id !== entry.entry_id));
    setMessage(`Deleted ${entry.train_number} on ${entry.journey_date}.${describeWithdrawal(result)}`);
  };

  const withdraw = async (entry: JournalEntry) => {
    const result = await withdrawContribution(entry.entry_id);
    replace({ ...entry, contribution: { ...entry.contribution, state: 'withdrawn' } });
    setMessage(
      `${entry.train_number} on ${entry.journey_date} is no longer offered to research.${describeWithdrawal(result)}`,
    );
  };

  if (state === 'loading') return <LoadingSpinner label="Looking for tracked bookings…" />;

  if (state === 'disabled') {
    return (
      <div className="rounded-lg border border-gray-200 bg-white p-6 text-sm text-gray-700 shadow-sm">
        <h2 className="text-base font-semibold text-gray-900">Tracking is off on this server</h2>
        <p className="mt-2">
          Start it with <code>python scripts/run_local.py --journal</code>, or set{' '}
          <code>RAILCONFIRM_OUTCOME_JOURNAL=true</code>. Nothing is tracked until you ask for it.
        </p>
      </div>
    );
  }

  if (state === 'error') {
    return (
      <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-6 text-sm text-red-800">
        <h2 className="text-base font-semibold">The tracked bookings could not be read</h2>
        <p className="mt-2">{failure}</p>
        <button
          type="button"
          onClick={() => {
            setState('loading');
            void load();
          }}
          className="mt-4 rounded-md border border-red-300 bg-white px-3 py-1.5 text-xs font-medium hover:bg-red-100"
        >
          Try again
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {message && (
        <p
          role="status"
          className="rounded-md border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-700"
        >
          {message}
        </p>
      )}
      {entries.length === 0 ? (
        <div className="rounded-lg border border-gray-200 bg-white p-6 text-sm text-gray-700 shadow-sm">
          <h2 className="text-base font-semibold text-gray-900">No tracked bookings</h2>
          <p className="mt-2">
            <Link href="/" className="font-medium text-blue-700 underline">
              Request an estimate
            </Link>{' '}
            for a journey that has not started, then choose “Start tracking” below the report.
          </p>
        </div>
      ) : (
        inOrder(entries).map((entry) => (
          <JournalEntryCard
            key={entry.entry_id}
            entry={entry}
            onChanged={replace}
            onDelete={remove}
            onWithdraw={withdraw}
          />
        ))
      )}
      {entries.some((entry) => entry.outcome) && (
        <p className="text-xs text-gray-600">
          No accuracy score is shown. A few bookings chosen by the people who tracked them cannot
          say how good the estimates are: a 70% estimate is meant to miss three times in ten.
        </p>
      )}
    </div>
  );
}
