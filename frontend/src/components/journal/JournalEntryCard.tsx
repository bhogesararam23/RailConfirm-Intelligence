'use client';

import React, { useState } from 'react';
import { ApiFailure } from '@/lib/api';
import {
  METHOD_LABELS,
  REASON_LABELS,
  TARGET_EVENT,
  addStatusCheck,
  localInput,
  recordOutcome,
} from '@/lib/journal';
import type {
  JournalEntry,
  JournalPassenger,
  NoOutcomeReason,
  OutcomeMethod,
} from '@/lib/journal';
import { formatProbability, formatTimestamp } from '@/lib/statusUtils';
import { toOffsetIso } from '@/lib/validation';
import { SyntheticBadge } from '@/components/ui/SyntheticBadge';

interface JournalEntryCardProps {
  entry: JournalEntry;
  onChanged: (entry: JournalEntry) => void;
  onDelete: (entry: JournalEntry) => Promise<void>;
  onWithdraw: (entry: JournalEntry) => Promise<void>;
}

type Panel = 'none' | 'check' | 'outcome' | 'delete' | 'withdraw';

const STAGES: Record<JournalEntry['stage'], { label: string; className: string }> = {
  waiting: { label: 'Waiting for the chart', className: 'bg-gray-100 text-gray-800' },
  outcome_due: { label: 'Outcome needed', className: 'bg-amber-100 text-amber-900' },
  recorded: { label: 'Outcome recorded', className: 'bg-emerald-100 text-emerald-900' },
};

const INPUT =
  'mt-1 block w-full rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500';
const QUIET_BUTTON =
  'rounded-md border border-gray-300 bg-white px-3 py-1.5 text-xs font-medium text-gray-800 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-blue-500';
const MAIN_BUTTON =
  'rounded-md bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-blue-400';

/** What happened, in words. Never scored: one passenger cannot show an estimate was wrong. */
export function describeOutcome(passenger: JournalPassenger, target: JournalEntry['target']): string {
  if (passenger.no_outcome_reason) {
    return REASON_LABELS[passenger.no_outcome_reason as NoOutcomeReason] ?? 'No outcome';
  }
  if (!passenger.final_status) return 'Not recorded yet';
  return `${passenger.final_status}, so ${TARGET_EVENT[target]} ${
    passenger.target_event_happened ? 'happened' : 'did not happen'
  }`;
}

export function JournalEntryCard({ entry, onChanged, onDelete, onWithdraw }: JournalEntryCardProps) {
  const [panel, setPanel] = useState<Panel>('none');
  const [seenAt, setSeenAt] = useState('');
  const [statuses, setStatuses] = useState<string[]>([]);
  const [reasons, setReasons] = useState<(NoOutcomeReason | '')[]>([]);
  const [method, setMethod] = useState<OutcomeMethod | ''>('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const id = entry.entry_id;
  const latest = entry.observations[entry.observations.length - 1];
  const collected = entry.contribution.submission_id !== null;
  const contributing =
    entry.contribution.state === 'consented' || entry.contribution.state === 'submitted';
  const stage = STAGES[entry.stage];

  const open = (next: Panel) => {
    setPanel(next);
    setError(null);
    // A correction fixes what was read, not when, so it starts from the recorded time.
    setSeenAt(localInput(next === 'outcome' ? entry.outcome?.observed_at : undefined));
    setMethod(entry.outcome?.method ?? '');
    setStatuses(
      entry.passengers.map((p, index) =>
        next === 'check' ? latest.statuses[index] : (p.final_status ?? ''),
      ),
    );
    setReasons(
      entry.passengers.map((p) => (p.no_outcome_reason as NoOutcomeReason | null) ?? ''),
    );
  };

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await action();
      setPanel('none');
    } catch (failure) {
      setError(failure instanceof ApiFailure ? failure.message : 'The backend did not answer.');
    } finally {
      setBusy(false);
    }
  };

  const save = (event: React.FormEvent) => {
    event.preventDefault();
    const observedAt = toOffsetIso(seenAt);
    if (!observedAt) {
      setError('Enter when you saw this.');
      return;
    }
    const missing = statuses.findIndex((status, i) => !status.trim() && !(panel === 'outcome' && reasons[i]));
    if (missing !== -1) {
      setError(`Enter a status for passenger ${missing + 1}.`);
      return;
    }
    if (panel === 'check') {
      void run(async () => onChanged(await addStatusCheck(id, statuses, observedAt)));
      return;
    }
    if (!method) {
      setError('Say how you learned the outcome.');
      return;
    }
    void run(async () =>
      onChanged(
        await recordOutcome(id, {
          observed_at: observedAt,
          method,
          passengers: statuses.map((status, i) => {
            const reason = reasons[i];
            return reason ? { no_outcome_reason: reason } : { final_status: status };
          }),
        }),
      ),
    );
  };

  const setAt = <T,>(values: T[], index: number, value: T) =>
    values.map((current, i) => (i === index ? value : current));

  return (
    <article
      aria-label={`Train ${entry.train_number} on ${entry.journey_date}`}
      className="rounded-lg border border-gray-200 bg-white p-5 text-sm text-gray-700 shadow-sm"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-gray-900">
            {entry.train_number} · {entry.boarding_station} to {entry.destination_station}
          </h2>
          <p className="mt-0.5 text-gray-600">
            {entry.journey_date} · {entry.class_code} / {entry.quota_code}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {entry.is_demonstration && <SyntheticBadge />}
          <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${stage.className}`}>
            {stage.label}
          </span>
        </div>
      </div>

      <div className="mt-4 overflow-x-auto">
        <table className="w-full text-left">
          <thead className="text-xs text-gray-600">
            <tr>
              <th scope="col" className="py-1 pr-4 font-medium">Passenger</th>
              <th scope="col" className="py-1 pr-4 font-medium">Statuses seen</th>
              <th scope="col" className="py-1 pr-4 font-medium">
                Estimate of {TARGET_EVENT[entry.target]}
              </th>
              <th scope="col" className="py-1 font-medium">Outcome</th>
            </tr>
          </thead>
          <tbody>
            {entry.passengers.map((passenger, index) => (
              <tr key={index} className="border-t border-gray-100 align-top">
                <th scope="row" className="py-2 pr-4 font-medium text-gray-900">{index + 1}</th>
                <td className="py-2 pr-4">
                  {[passenger.original_status, ...entry.observations.map((o) => o.statuses[index])].join(' → ')}
                </td>
                <td className="py-2 pr-4">
                  {passenger.p_target_event === null
                    ? 'No estimate was given'
                    : formatProbability(passenger.p_target_event)}
                </td>
                <td className="py-2">{describeOutcome(passenger, entry.target)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="mt-3 text-xs text-gray-600">
        Last checked {formatTimestamp(latest.observed_at)}. Removed on{' '}
        {entry.expires_at.slice(0, 10)}.
        {entry.outcome && ` ${METHOD_LABELS[entry.outcome.method]}.`}
        {entry.outcome && entry.outcome.corrections > 0 && ' The outcome was corrected.'}
      </p>
      {entry.contribution.state !== 'none' && (
        <p className="mt-1 text-xs text-gray-600">
          {entry.contribution.state === 'consented' && 'Will be offered to research after the journey.'}
          {entry.contribution.state === 'submitted' && 'Collected for research review, so it can no longer be changed.'}
          {entry.contribution.state === 'withdrawn' && 'Withdrawn from research.'}
          {entry.contribution.submission_id && (
            <>
              {' '}
              Submission identifier: <code className="break-all">{entry.contribution.submission_id}</code>
            </>
          )}
        </p>
      )}

      {panel === 'none' && (
        <div className="mt-4 flex flex-wrap gap-2">
          {!collected && (
            <button
              type="button"
              onClick={() => open('outcome')}
              className={entry.stage === 'outcome_due' ? MAIN_BUTTON : QUIET_BUTTON}
            >
              {entry.outcome ? 'Correct outcome' : 'Record outcome'}
            </button>
          )}
          {!collected && !entry.outcome && (
            <button type="button" onClick={() => open('check')} className={QUIET_BUTTON}>
              Add status check
            </button>
          )}
          {contributing && (
            <button type="button" onClick={() => open('withdraw')} className={QUIET_BUTTON}>
              Withdraw from research
            </button>
          )}
          <button type="button" onClick={() => open('delete')} className={QUIET_BUTTON}>
            Delete
          </button>
        </div>
      )}

      {(panel === 'check' || panel === 'outcome') && (
        <form onSubmit={save} noValidate className="mt-4 space-y-3 rounded-md border border-gray-200 bg-gray-50 p-4">
          {entry.passengers.map((_, index) => (
            <div key={index} className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor={`${id}-status-${index}`} className="text-xs font-medium">
                  Passenger {index + 1} {panel === 'check' ? 'status' : 'final status'}
                </label>
                <input
                  id={`${id}-status-${index}`}
                  type="text"
                  autoComplete="off"
                  maxLength={120}
                  placeholder="e.g. CNF, RAC 4 or WL 3"
                  value={statuses[index]}
                  disabled={panel === 'outcome' && Boolean(reasons[index])}
                  onChange={(event) => setStatuses((s) => setAt(s, index, event.target.value))}
                  className={`${INPUT} disabled:bg-gray-100 disabled:text-gray-500`}
                />
              </div>
              {panel === 'outcome' && (
                <div>
                  <label htmlFor={`${id}-reason-${index}`} className="text-xs font-medium">
                    Or no final status, because
                  </label>
                  <select
                    id={`${id}-reason-${index}`}
                    value={reasons[index]}
                    onChange={(event) =>
                      setReasons((r) => setAt(r, index, event.target.value as NoOutcomeReason | ''))
                    }
                    className={INPUT}
                  >
                    <option value="">There is a final status</option>
                    {Object.entries(REASON_LABELS).map(([value, label]) => (
                      <option key={value} value={value}>{label}</option>
                    ))}
                  </select>
                </div>
              )}
            </div>
          ))}
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor={`${id}-seen`} className="text-xs font-medium">When did you see this?</label>
              <input
                id={`${id}-seen`}
                type="datetime-local"
                value={seenAt}
                onChange={(event) => setSeenAt(event.target.value)}
                className={INPUT}
              />
            </div>
            {panel === 'outcome' && (
              <div>
                <label htmlFor={`${id}-method`} className="text-xs font-medium">How do you know?</label>
                <select
                  id={`${id}-method`}
                  value={method}
                  onChange={(event) => setMethod(event.target.value as OutcomeMethod | '')}
                  className={INPUT}
                >
                  <option value="">Choose one</option>
                  {Object.entries(METHOD_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </div>
            )}
          </div>
          {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
          <div className="flex gap-2">
            <button type="submit" disabled={busy} className={MAIN_BUTTON}>
              {busy ? 'Saving…' : panel === 'check' ? 'Save status check' : 'Save outcome'}
            </button>
            <button type="button" onClick={() => setPanel('none')} className={QUIET_BUTTON}>Cancel</button>
          </div>
        </form>
      )}

      {(panel === 'delete' || panel === 'withdraw') && (
        <div className="mt-4 rounded-md border border-red-200 bg-red-50 p-4 text-red-900">
          <p>
            {panel === 'delete'
              ? `Delete this booking and everything recorded for it?${contributing ? ' It will be withdrawn from research first.' : ''}`
              : 'Withdraw this booking from research? It stays tracked here. Consent cannot be given again for it.'}
          </p>
          {error && <p role="alert" className="mt-2 font-medium">{error}</p>}
          <div className="mt-3 flex gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => void run(() => (panel === 'delete' ? onDelete(entry) : onWithdraw(entry)))}
              className="rounded-md bg-red-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-600 focus:outline-none focus:ring-2 focus:ring-red-500 disabled:opacity-60"
            >
              {panel === 'delete' ? 'Confirm delete' : 'Confirm withdrawal'}
            </button>
            <button type="button" onClick={() => setPanel('none')} className={QUIET_BUTTON}>Keep it</button>
          </div>
        </div>
      )}
    </article>
  );
}
