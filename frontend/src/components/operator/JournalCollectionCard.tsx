'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { ApiFailure } from '@/lib/api';
import { collectJournal, fetchJournalSummary } from '@/lib/journal';
import type { JournalSummary } from '@/lib/journal';

/** Moves settled, consented bookings from the outcome journal into operator review. */
export function JournalCollectionCard({ onCollected }: { onCollected: () => void }) {
  const [summary, setSummary] = useState<JournalSummary | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setSummary(await fetchJournalSummary());
      setFailure(null);
    } catch (error) {
      setSummary(null);
      // Off is the default and needs no notice. Anything else is a fault to show.
      const off = error instanceof ApiFailure && error.code === 'JOURNAL_DISABLED';
      setFailure(off ? null : error instanceof ApiFailure ? error.message : 'The backend did not answer.');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (failure) {
    return (
      <p role="alert" className="rounded-md border border-red-200 bg-red-50 p-4 text-sm text-red-800">
        The outcome journal could not be read. {failure}
      </p>
    );
  }
  if (!summary) return null;

  const collect = async () => {
    setBusy(true);
    setMessage(null);
    try {
      const result = await collectJournal();
      setMessage(
        `Collected ${result.collected} booking${result.collected === 1 ? '' : 's'} into ` +
          `${result.batch_id}, ${result.without_outcome} without an outcome. Each one now ` +
          'waits for review.',
      );
      await load();
      onCollected();
    } catch (error) {
      setMessage(
        `Nothing was collected. ${error instanceof ApiFailure ? error.message : 'The backend did not answer.'}`,
      );
    } finally {
      setBusy(false);
    }
  };

  const blocked =
    summary.contribution_blocked_by === 'demonstration'
      ? 'This is a demonstration server, so nothing tracked here is ever collected.'
      : summary.contribution_blocked_by === 'notice_not_reviewed'
        ? 'No one has recorded a review of the consent notice, so bookings cannot be contributed. Set RAILCONFIRM_CONSENT_NOTICE_REVIEWED_BY once a person has adopted it.'
        : null;

  return (
    <section
      aria-label="Outcome journal"
      className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="text-sm text-gray-700">
          <h2 className="font-semibold text-gray-900">Outcome journal</h2>
          <p className="mt-1">
            {summary.ready_for_collection} ready to collect · {summary.consented_waiting} still
            waiting · {summary.left_before_collection} left before collection
          </p>
        </div>
        <button
          type="button"
          onClick={() => void collect()}
          disabled={busy || blocked !== null || summary.ready_for_collection === 0}
          className="rounded-md bg-blue-600 px-3 py-1.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:opacity-50"
        >
          {busy ? 'Collecting…' : 'Collect all for review'}
        </button>
      </div>
      {blocked && <p className="mt-2 text-xs text-amber-800">{blocked}</p>}
      {message && (
        <p role="status" className="mt-2 text-sm text-gray-800">
          {message}
        </p>
      )}
    </section>
  );
}
