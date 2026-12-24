import { REQUEST_TIMEOUT_MS, requestJson } from './api';
import type { JourneyInput, PredictionTarget } from './types';

/** Outcome journal contract (ADR-0054), mirroring backend/railconfirm/api/v1/schemas.py. */

export type NoOutcomeReason = 'user_cancelled' | 'train_cancelled' | 'chart_not_recorded';
export type OutcomeMethod =
  | 'chart_snapshot'
  | 'sms_confirmation'
  | 'status_enquiry'
  | 'passenger_submission';

export interface JournalPassenger {
  original_status: string;
  /** The estimate frozen when tracking began. Null when the server abstained. */
  p_target_event: number | null;
  abstention_reason: string | null;
  final_status: string | null;
  no_outcome_reason: NoOutcomeReason | 'outcome_missing' | 'contradictory_source' | null;
  target_event_happened: boolean | null;
}

export interface JournalEntry extends JourneyInput {
  entry_id: string;
  stage: 'waiting' | 'outcome_due' | 'recorded';
  enrolled_at: string;
  expires_at: string;
  is_demonstration: boolean;
  target: PredictionTarget;
  model_version: string;
  registry_status: string;
  passengers: JournalPassenger[];
  observations: { observed_at: string; statuses: string[] }[];
  outcome: { observed_at: string; method: OutcomeMethod; corrections: number } | null;
  contribution: {
    state: 'none' | 'consented' | 'submitted' | 'withdrawn';
    notice_version: string | null;
    submission_id: string | null;
  };
}

export interface JournalSummary {
  retention_days: number;
  tracked: number;
  waiting: number;
  outcome_due: number;
  recorded: number;
  contribution_available: boolean;
  contribution_blocked_by: 'demonstration' | 'notice_not_reviewed' | null;
  ready_for_collection: number;
  consented_waiting: number;
  left_before_collection: number;
  notice: { version: string; text: string; reviewed_by: string | null };
}

export interface EnrolRequest {
  journey: JourneyInput;
  target: PredictionTarget;
  passengers: { original_status: string; current_status: string }[];
  observed_at: string;
  contribute: boolean;
  notice_version: string | null;
}

export interface OutcomeRequest {
  observed_at: string;
  method: OutcomeMethod;
  passengers: { final_status?: string; no_outcome_reason?: NoOutcomeReason }[];
}

export interface JournalWithdrawal {
  entry_id: string;
  cohort_record: 'none' | 'withdrawn' | 'already_withdrawn' | 'not_found';
}

export interface JournalCollection {
  batch_id: string;
  collected: number;
  without_outcome: number;
}

function send<T>(method: string, path: string, body?: unknown): Promise<T> {
  return requestJson<T>(
    path,
    body === undefined
      ? { method }
      : {
          method,
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        },
    REQUEST_TIMEOUT_MS,
  );
}

const entryPath = (id: string) => `/v1/journal/entries/${encodeURIComponent(id)}`;

export const fetchJournalSummary = () => send<JournalSummary>('GET', '/v1/journal/summary');

export const fetchJournalEntries = () =>
  send<{ entries: JournalEntry[]; count: number }>('GET', '/v1/journal/entries');

export const trackBooking = (request: EnrolRequest) =>
  send<JournalEntry>('POST', '/v1/journal/entries', request);

export const addStatusCheck = (id: string, statuses: string[], observedAt: string) =>
  send<JournalEntry>('POST', `${entryPath(id)}/observations`, {
    statuses,
    observed_at: observedAt,
  });

export const recordOutcome = (id: string, request: OutcomeRequest) =>
  send<JournalEntry>('PUT', `${entryPath(id)}/outcome`, request);

export const withdrawContribution = (id: string) =>
  send<JournalWithdrawal>('DELETE', `${entryPath(id)}/contribution`);

export const deleteTrackedBooking = (id: string) =>
  send<JournalWithdrawal>('DELETE', entryPath(id));

export const collectJournal = () =>
  send<JournalCollection>('POST', '/v1/operator/journal/collect');

/** An instant, or this minute, as a datetime-local value in the viewer's zone. */
export function localInput(instant?: string): string {
  const at = instant ? new Date(instant) : new Date();
  return new Date(at.getTime() - at.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

export const TARGET_EVENT: Record<PredictionTarget, string> = {
  final_chart_cnf: 'CNF at final chart',
  final_chart_cnf_or_rac: 'CNF or RAC at final chart',
};

export const METHOD_LABELS: Record<OutcomeMethod, string> = {
  chart_snapshot: 'I looked at the prepared chart',
  sms_confirmation: 'The railway sent me a message',
  status_enquiry: 'I checked the booking status after charting',
  passenger_submission: 'From memory',
};

export const REASON_LABELS: Record<NoOutcomeReason, string> = {
  user_cancelled: 'Ticket was cancelled',
  train_cancelled: 'Train was cancelled',
  chart_not_recorded: 'I never saw the final status',
};
