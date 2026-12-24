# ADR-0054: Outcome Journal with Advance Enrolment and Gated Contribution

- **Status:** Accepted
- **Date:** 2026-12-24
- **Decision owner:** Project maintainers
- **Related:** ADR-0005, ADR-0007, ADR-0011, ADR-0012, ADR-0015, ADR-0043, ADR-0044, ADR-0046, ADR-0050, ADR-0051, ADR-0052, ADR-0053, docs/data/PROSPECTIVE_COLLECTION_PROTOCOL.md

## Context

Every scientific phase waits for real reservation outcomes. The dataset search found no legitimate public source, and the decision brief ranks consented prospective collection first. The review, withdrawal and export half of that path exists. The other half did not: the only way to put a booking into it was to write batch JSON by hand.

ADR-0012 named "what did the chart actually say?" as the natural next question once a report can be kept, and required the consent, retention, sampling and verification design to come before the route. This record is that design.

## Decision

A person can track a booking on their own machine from before its chart is prepared until the outcome is known. Contributing it to research is a separate choice.

### Sampling

1. **Enrolment closes before the day of travel**, on the Indian calendar. If bookings could be added afterwards, people would add the memorable ones.
2. **The estimate is computed and frozen by the server at enrolment.** A number sent by the client is ignored.
3. **Consent to contribute can be given only at enrolment, and no later than two days before the journey.** Charts for early trains are prepared the evening before travel, so from that day the outcome could influence the choice. Private tracking stays open until the day of travel.
4. **Silence is counted.** Seven days after the journey, a consented booking with no outcome is collected as censored, with reason `outcome_missing`.
5. **Collection takes every settled, consented booking or none.** The operator cannot pick. Judgement happens in review, where it leaves a record.
6. **Attrition is counted.** Consented bookings that are withdrawn, deleted or expire before collection increase one number. Nothing about them is kept.

These rules remove selection on the outcome. They do not make volunteers representative of travellers, and no result from this cohort may be described as if they did.

### Consent

- Contribution is refused until `RAILCONFIRM_CONSENT_NOTICE_REVIEWED_BY` names who adopted the notice. The notice is a draft and the software cannot review it. Private tracking needs no such setting.
- The exact notice text is served by the API and shown beside an unticked box. A test holds it equal to the text in the protocol. Consent records the version.
- Consent can be withdrawn at any time before the entry's retention date from the journal, and afterwards by giving an operator the submission identifier. Withdrawal after collection uses the existing audited route (ADR-0052) and regenerates an existing export without the booking. If the cohort file cannot be read, the entry is kept so the withdrawal can be retried.

### What is stored

- Train, date, stations, class, quota, statuses with times, the frozen estimate, the outcome and the consent record. There is no free-text field. A status is accepted only if the verified mapping reads it as CNF, RAC or WL with a position up to 9,999, so a name or a PNR is refused and is not repeated in the error.
- It lives in its own file, `journal.sqlite3`. ADR-0012 promises that a kept report is exactly what was shown, and a journal entry exists to be changed.
- Retention runs from the journey date: 60 days by default, between 14 and 365. The lower bound leaves room for the outcome and for collection.
- The journal is off by default (`RAILCONFIRM_OUTCOME_JOURNAL`) and answers over loopback only. Unlike the history list, its list shows ticket details, because a person has to recognise their booking. Loopback is not authentication: anyone using the machine can read it.

### Verification

- An outcome cannot be dated before the day before the journey, when the first charts are prepared. Cancellation can be recorded at any time.
- The person says how they know. A chart, a message or a status enquiry gives a `provisional` label; memory gives `unverified`. **The journal never produces a `verified` label**, because nobody else has checked.
- Outcomes can be corrected until collection, and the number of corrections is shown.

### Joining the research path

Collected bookings go into one growing batch, `JOURNAL_COHORT`, as `pending_review`. The intake thresholds describe a cohort, so a batch per collection would never reach them. Identifiers are salted pseudonyms of the entry's random id. The submission id comes from the same value, and is saved in the journal before the batch file is written. Repeating an interrupted collection adds nothing twice, and a withdrawal after one still finds the record. Review, export, snapshot, manifest and human approval are unchanged.

A demonstration server never accepts contributions and never collects, and its entries carry the synthetic label. The operator workbench stops describing itself as synthetic when `JOURNAL_COHORT` exists.

### No accuracy figure

The page sets each estimate beside what happened and shows no score. A handful of self-selected bookings cannot measure accuracy, and one miss says nothing about a 70% estimate.

## Alternatives considered

- **Attach outcomes to kept reports.** It would tie outcome tracking to the history switch, give one row two retention clocks and break the promise that a kept report does not change.
- **Let people add past bookings.** It would grow faster, and be biased in a direction nobody could measure.
- **Let the operator choose what to collect.** It returns the same bias one step later.
- **Treat a chart reading as `verified`.** The protocol reserves that word for an independent check.
- **Fetch the final status automatically.** That is a live source, which ADR-0007 and ADR-0008 place in Phases 8–10.

## Consequences

- Real data can now accumulate without hand-written files. None has: this change adds no dataset, no approval and no accuracy evidence, and the Phase 2 exit gate is still open.
- `PUT` joins the methods the API allows from the configured browser origins.
- **Known gap, to settle before the notice is adopted (settled by ADR-0055).** The notice offers "permanent erasure". Withdrawal marks the submission and keeps it out of every export, but its record, including the journey, stays in the batch file as the audit design intends (ADR-0046, ADR-0052). Either the notice or the retention of withdrawn records has to change. This record does not choose, because it is a legal question as well as a technical one.
- Snapshots or models made from an export before a withdrawal are outside the workspace and are not touched.

## Validation

`backend/tests/journal/` covers the rules above and follows one invented booking from enrolment to a row the dataset validator accepts. `frontend/src/components/__tests__/journal.test.tsx` and `frontend/e2e/journal.spec.ts` cover the pages. The full-stack smoke check tracks and deletes a booking over HTTP.
