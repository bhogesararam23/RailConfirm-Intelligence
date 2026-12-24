// Types mirroring backend/railconfirm/api/v1/schemas.py.
//
// These must stay in step with the server. The backend is the source of truth:
// docs/architecture/API_CONTRACT.md lists every field, and
// backend/tests/api/test_contract.py asserts the OpenAPI surface. If a field is
// absent here, the backend does not send it.

/** Broad normalized status categories produced by the versioned status mapping. */
export type NormalizedStatus =
  | 'CNF'
  | 'RAC'
  | 'WL'
  | 'CANCELLED'
  | 'OTHER'
  | 'UNKNOWN'
  | 'CENSORED';

/** Prediction targets the API accepts. Each names a different outcome moment. */
export type PredictionTarget = 'final_chart_cnf' | 'final_chart_cnf_or_rac';

/** Registry resolution state, mirrored from ArtifactStatus in the backend. */
export type RegistryStatus =
  | 'no_active_version'
  | 'artifact_missing'
  | 'artifact_invalid'
  | 'not_promoted'
  | 'data_not_approved'
  | 'ready'
  /** A synthetic demonstration artifact answered. Never a validated model (ADR-0053). */
  | 'demonstration';

/** Evidence coverage: all passengers supported, some, or none. */
export type EvidenceCoverage = 'sufficient' | 'partial' | 'insufficient';

export interface JourneyInput {
  train_number: string; // 4–6 digits
  journey_date: string; // YYYY-MM-DD
  boarding_station: string; // 2–10 uppercase letters/digits
  destination_station: string;
  class_code: string;
  quota_code: string;
}

export interface PassengerInput {
  original_status: string;
  current_status: string;
  /**
   * ISO-8601 **with a UTC offset**, or omitted when the time is unknown. A naive
   * timestamp is rejected by the backend: without an offset it cannot be compared
   * against the prediction cutoff.
   */
  current_status_observed_at?: string | null;
}

export interface PredictionRequest {
  journey: JourneyInput;
  prediction_at: string; // ISO-8601 with offset, before journey_date
  target?: PredictionTarget;
  passengers: PassengerInput[]; // 1–6 entries
  /**
   * Ask the backend to keep this report. Only honoured when the server has history
   * enabled; `stored` in the response is the answer, not this field.
   */
  persist?: boolean;
}

/**
 * Per-passenger outcome. When `is_supported` is false every probability is null;
 * when true all five are non-null and sum to 1. A client must not turn a null
 * into 0 — "no estimate" and "zero chance" are different claims.
 */
export interface PassengerOutcome {
  passenger_id: string;
  original_status: string;
  original_status_normalized: NormalizedStatus;
  current_status: string;
  current_status_normalized: NormalizedStatus;
  p_cnf: number | null;
  p_rac: number | null;
  p_wl: number | null;
  p_cancelled: number | null;
  p_other: number | null;
  /**
   * Probability that this passenger's outcome is covered by the request's target
   * event: CNF for `final_chart_cnf`, CNF or RAC for `final_chart_cnf_or_rac`. The
   * server sums the classes, so the browser must not re-derive it. Null when
   * abstaining — and absent on a report stored before the field existed, which is why
   * it is optional: an older kept report is shown as it was served, not recomputed.
   */
  p_target_event?: number | null;
  is_supported: boolean;
  abstention_reason: AbstentionReason | null;
  /** Evidence cohort and sample size, e.g. "cohort=SL/GN/WL n=105 exact_status_match=true". */
  basis: string | null;
  parse_warnings: string[];
}

export interface GroupOutcome {
  p_all_cnf: number | null;
  p_all_cnf_or_rac: number | null;
  p_at_least_one_wl: number | null;
  method: 'single_passenger' | 'independence_baseline' | 'queue_dependent_comonotonic' | 'insufficient_data' | string;
  assumptions: string;
  is_supported: boolean;
  abstention_reason: AbstentionReason | null;
  p_at_least_k_cnf?: Record<string | number, number> | null;
  p_exactly_k_cnf?: Record<string | number, number> | null;
}

export interface PredictionResponse {
  prediction_id: string;
  target: PredictionTarget;
  target_definition: string;
  prediction_at: string;
  created_at: string;
  model_version: string;
  registry_status: RegistryStatus;
  /**
   * True when every number here was computed from generated rows. Optional because a
   * report stored before the field existed does not carry it.
   */
  is_demonstration?: boolean;
  demonstration_notice?: string | null;
  feature_schema_version: string;
  evidence_coverage: EvidenceCoverage;
  /** True when at least one passenger has an estimate. See evidence_coverage for the rest. */
  is_supported: boolean;
  passenger_count: number;
  passenger_outcomes: PassengerOutcome[];
  group_outcome: GroupOutcome | null;
  limitations: string[];
  warnings: string[];
  outcome_classes: string;
  /** True only when the backend actually kept a copy. `persist: true` alone means nothing. */
  stored: boolean;
  /** Path to reopen this report, e.g. `/v1/predictions/<uuid>`. Null when not stored. */
  report_url: string | null;
  /** ISO-8601 with offset. After this the id stops resolving, so a bookmark is not an archive. */
  retention_expires_at: string | null;
}

/** Codes the error envelope uses for history problems. */
export type HistoryErrorCode = 'not_found' | 'history_disabled' | 'storage_unavailable';

/**
 * One kept report, as the history list describes it.
 *
 * Mirrors `api/v1/schemas.py::StoredReportSummary`. The list carries no journey, no
 * probabilities and no statuses on purpose: it exists so a user can find and remove a
 * report, not so a page can display ticket detail without opening it.
 */
export interface StoredReportSummary {
  prediction_id: string;
  target: string;
  model_version: string;
  recorded_at: string;
  retention_expires_at: string;
}

/** What `GET /v1/predictions` returns. `count` equals `reports.length`. */
export interface StoredReportsResponse {
  reports: StoredReportSummary[];
  count: number;
  retention_days: number;
}

export interface HealthResponse {
  status: string;
  model_version: string;
  data_version: string;
  app_version: string;
  model_available: boolean;
  registry_status: RegistryStatus;
  /** True when the server was started in demonstration mode (ADR-0053). */
  demonstration_mode?: boolean;
  limits: Record<string, number | string>;
  /**
   * Empty when this server keeps no history at all — the default. When present it
   * carries `enabled`, `retention_days` and `stored_reports`, because a page that
   * offers to save should say whether saving is possible here.
   */
  prediction_history?: Record<string, boolean | number | string>;
  /** `enabled` and `retention_days` when bookings can be tracked here (ADR-0054). */
  outcome_journal?: Record<string, boolean | number | string>;
}

/** One field-level problem in a failed request. */
export interface ErrorDetail {
  code: string;
  message: string;
  field: string | null;
}

/** The documented error envelope for every handled API error. */
export interface ApiErrorBody {
  error: string;
  details: ErrorDetail[];
  request_id: string | null;
}

export type AbstentionReason =
  | 'unknown_status'
  | 'unsupported_status'
  | 'unsupported_class'
  | 'unsupported_quota'
  | 'no_trained_model'
  | 'no_approved_data'
  | 'model_artifact_invalid'
  | 'insufficient_sample'
  | 'invalid_input';

/**
 * Display text for each abstention reason. Every value the backend can send must
 * appear here: a missing entry silently falls back to text describing a
 * different problem, which tells the user the wrong reason.
 */
export const ABSTENTION_MESSAGES: Record<AbstentionReason, string> = {
  unknown_status:
    'The ticket status you entered has no verified meaning yet, so it cannot be classified. Check the code, or leave it for review.',
  unsupported_status:
    'This status is recognised but sits outside the population this estimate covers — a cancelled or censored booking is no longer competing for a berth.',
  unsupported_class:
    'This travel class is not covered by the available evidence.',
  unsupported_quota:
    'This booking quota is not covered by the available evidence.',
  no_trained_model:
    'No validated model has been promoted for this target, so the system will not invent a percentage.',
  no_approved_data:
    'No historical dataset has been approved for this purpose yet, so there is no evidence base to estimate from.',
  model_artifact_invalid:
    'A model was configured but failed validation, so it is not being used. This is reported rather than falling back silently.',
  insufficient_sample:
    'Too few matching historical records exist for this category to report a probability honestly.',
  invalid_input:
    'The request could not be turned into a valid prediction input. Check the reported fields.',
};

export const CLASS_CODES = {
  '1A': 'First AC (1A)',
  '2A': 'Second AC (2A)',
  '3A': 'Third AC (3A)',
  '3E': 'Third AC Economy (3E)',
  SL: 'Sleeper (SL)',
  CC: 'Chair Car (CC)',
  EC: 'Executive Chair Car (EC)',
  '2S': 'Second Sitting (2S)',
  FC: 'First Class (FC)',
} as const;

export const QUOTA_CODES = {
  GN: 'General (GN)',
  TQ: 'Tatkal (TQ)',
  PT: 'Premium Tatkal (PT)',
  LD: 'Ladies (LD)',
  DF: 'Defence (DF)',
  SS: 'Senior Citizen (SS)',
  HP: 'Handicapped (HP)',
  PH: 'Physically Handicapped (PH)',
  YU: 'Youth (YU)',
  DU: 'Duty (DU)',
} as const;

export type ClassCode = keyof typeof CLASS_CODES;
export type QuotaCode = keyof typeof QUOTA_CODES;

/** Mirrors MAX_PASSENGERS_PER_REQUEST on the server. */
export const MAX_PASSENGERS = 6;

// ── Operator workbench types (ADR-0050) ────────────────────────────────────────

export interface OperatorStatus {
  operator_enabled: boolean;
  workspace_root: string;
  batches_count: number;
  /**
   * Batch files present in the workspace that could not be read or parsed. The
   * backend surfaces these rather than dropping them, so the dashboard must show
   * them instead of quietly reporting a smaller batch count.
   */
  unreadable_batches_count: number;
  total_submissions: number;
  total_pending_review: number;
  total_approved: number;
  total_withdrawn: number;
  latest_rehearsal_passed: boolean | null;
  is_synthetic_environment: boolean;
}

export interface BatchSummary {
  batch_id: string;
  file_path: string;
  schema_version: string;
  created_at: string;
  total_submissions: number;
  approved_count: number;
  rejected_count: number;
  quarantined_count: number;
  pending_count: number;
  withdrawn_count: number;
  canonical_sha256: string;
  /**
   * Set only when the batch file cannot be read or parsed. A corrupt or
   * partially written batch stays visible in the dashboard with this message
   * instead of disappearing; it never echoes the file's contents.
   */
  error: string | null;
}

export interface BatchInspection {
  summary: BatchSummary;
  pii_scan: {
    passed: boolean;
    findings_count: number;
    findings: string[];
  };
  audit_report: {
    batch_id: string;
    total_submissions: number;
    total_passengers: number;
    unique_trains: string[];
    unique_journey_dates: string[];
    class_distribution: Record<string, number>;
    quota_distribution: Record<string, number>;
    quality_warnings: string[];
    structural_errors: string[];
    is_technically_eligible: boolean;
    is_scientifically_adequate: boolean;
    is_model_training_approved: boolean;
  };
  submissions: Array<{
    submission_id: string;
    pseudonym_group_id: string;
    // Absent once a withdrawal has erased the booking (ADR-0055).
    train_number?: string;
    journey_date?: string;
    boarding_station?: string;
    destination_station?: string;
    class_code?: string;
    quota_code?: string;
    scheduled_departure_at?: string | null;
    review_status: string;
    review_notes: string | null;
    reviewed_by: string | null;
    reviewed_at: string | null;
    passengers?: Array<{
      passenger_sequence: number;
      original_status_raw: string;
      original_status_category: string;
      original_status_position: number | null;
      outcome?: {
        outcome_status_raw: string;
        outcome_category: string;
        verification_method: string;
        label_confidence: string;
      } | null;
    }>;
  }>;
  withdrawal_log: Array<{
    submission_id: string;
    pseudonym_group_id: string;
    withdrawn_at: string;
    reason: string;
    operator: string;
    prior_review_status: string;
  }>;
}

export interface LineageInspection {
  batch_id: string;
  export_path: string;
  is_synced: boolean;
  status: string;
  source_sha256_matches: boolean;
  recorded_source_sha256: string;
  current_source_sha256: string;
  withdrawn_groups_present: string[];
  unapproved_groups_present: string[];
  new_approved_groups_missing: string[];
  violations: string[];
}

export interface ExportPreview {
  batch_id: string;
  total_considered: number;
  approved_count: number;
  excluded_count: number;
  booking_groups_count: number;
  passenger_reservations_count: number;
  preview_booking_groups: Array<Record<string, unknown>>;
}

export interface RehearsalGateResult {
  gate_id: string;
  title: string;
  evidence: string[];
  failures: string[];
  warnings: string[];
  human_actions: string[];
}

export interface RehearsalReportData {
  schema_version: string;
  run_id: string;
  run_timestamp: string;
  workspace: string;
  /**
   * The unique storage identity this execution received. It is distinct from the
   * deterministic `run_id`: two runs with identical timestamps and configuration
   * share a `run_id` but never an `execution_id`, so neither can overwrite the
   * other's report or quarantine evidence. Optional because a report stored
   * before this identity existed has none.
   */
  execution_id?: string;
  is_synthetic: boolean;
  overall_status: 'pass' | 'warn' | 'fail';
  software_rehearsal_passed: boolean;
  real_world_pilot_authorized: boolean;
  readiness_statement: string;
  missing_gate_ids: string[];
  gate_count: number;
  failed_gate_count: number;
  gates: RehearsalGateResult[];
}
