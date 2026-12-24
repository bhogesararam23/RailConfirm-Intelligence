# ADR-0055: Withdrawal Erases the Booking

- **Status:** Accepted. Supersedes the part of ADR-0045 and ADR-0046 that kept a withdrawn submission's booking in its batch file. Withdrawal stays terminal and audited as in ADR-0052.
- **Date:** 2026-12-24
- **Decision owner:** Project maintainers
- **Related:** ADR-0045, ADR-0046, ADR-0050, ADR-0052, ADR-0054, docs/data/PROSPECTIVE_COLLECTION_PROTOCOL.md

## Context

The draft consent notice offers "the permanent erasure of your un-aggregated contribution". Withdrawal only marked the submission and kept it out of exports. The train, date, stations, statuses and outcomes stayed in the batch file. ADR-0054 recorded the conflict and left it open. No real participant has contributed yet, so this is the cheapest moment to settle it.

## Decision

1. **Withdrawing erases the booking in the same step.** The journey, class, quota, statuses and outcomes are removed from the batch file.
2. **A receipt stays:** the submission identifier, its pseudonym, the consent record with its times and notice version, and who acted, when and why. It proves the request was honoured, prevents the booking from being collected again, and lets an out-of-date export be recognised.
3. **An export in the operator workspace is regenerated before the withdrawal returns.** If that fails, the withdrawal still stands and the error says the export may still contain the booking.
4. **Older batches are erased when read.** A withdrawn submission that still carries its booking loses it on loading, and in the file at the next write.
5. An erased booking counts as one withdrawal and nothing else. It previously still counted towards the passenger and date thresholds.

## Alternatives considered

- **Change the notice to say the record is kept.** Simpler, and a weaker promise for no benefit: nothing needs the booking after withdrawal.
- **Remove the submission completely.** It would leave no evidence that the request was honoured, and an interrupted collection could add the booking again.
- **Erase in a later clean-up.** A promise that depends on someone remembering a second command is easy to break.

## Consequences

- Withdrawal cannot be undone, and a mistaken one loses the data.
- A batch containing a withdrawal cannot be read by code older than this change. `schema_version` stays 1.0.0, because such batches exist only as local synthetic data.
- **What erasure does not reach:** snapshots, manifests and models already made from an export, copies made outside the workspace, backups, and bytes left on disk after a file is replaced. The protocol lists the steps for the first group. `prospective withdraw` on the command line changes only the batch it is given and says so.
- The pseudonym in the receipt is still linkable by someone who holds both the salt and the journal entry. Whether that satisfies the notice is a question for its reviewer.

## Validation

Tests check the stored file, not only the object: after a withdrawal neither the batch nor the export contains the booking. The rehearsal's withdrawal gate checks it too.
