"""The participant consent notice, in the exact words a contributor is shown.

The text is the draft published in ``docs/data/PROSPECTIVE_COLLECTION_PROTOCOL.md`` and a
test holds the two together, so a consent record naming version 2026.1 always refers to
one known text. Changing the wording means a new version, never an edit in place.
"""

from __future__ import annotations

from railconfirm.data.prospective import DEFAULT_NOTICE_VERSION

CONSENT_NOTICE_VERSION = DEFAULT_NOTICE_VERSION

CONSENT_NOTICE_TEXT = """\
================================================================================
DRAFT RESEARCH PARTICIPANT CONSENT NOTICE (VERSION 2026.1)
RAILCONFIRM INTELLIGENCE — RAILWAY RESERVATION OUTCOME RESEARCH PROJECT
================================================================================

1. STUDY OBJECTIVE
You are invited to contribute railway journey observation data to RailConfirm
Intelligence, an open-source, non-commercial software research initiative
aimed at studying queue dynamics, confirmation probabilities, and cancellation
rates in Indian Railways passenger reservation systems.

2. WHAT DATA IS COLLECTED
If you voluntarily agree to participate, you will provide:
- Train number, journey date, travel class, and quota.
- Your initial booked waitlist/RAC status and position (e.g., GNWL 45).
- Subsequent status updates observed prior to departure.
- The final chart confirmation status for the journey.

3. WHAT IS NEVER COLLECTED OR STORED
- Your passenger name, address, email address, or phone number.
- Your 10-digit Indian Railways PNR number.
- Payment details, transaction IDs, or ticketing receipts.
All journey records are assigned cryptographically salted pseudonymous identifiers
before entering any research files.

4. PERMITTED RESEARCH USES
The contributed data will be used strictly for:
- Academic and empirical analysis of railway waitlist clearance rates.
- Training and evaluating open-source statistical and machine-learning models.
- Publishing aggregate benchmark metrics and error calibration curves.
Your data will NOT be used for commercial advertising, marketing, profiling,
or commercial resale.

5. VOLUNTARY PARTICIPATION AND WITHDRAWAL RIGHTS
Participation is entirely voluntary. You may withdraw your consent and request
the permanent erasure of your un-aggregated contribution at any time by
submitting a withdrawal request with your submission identifier prior to formal
dataset publication.

6. RESEARCH GOVERNANCE ATTESTATION
RailConfirm Intelligence operates under strict local-first data protection
protocols. Contributed data is pseudonymized, audited, and reviewed by human
research operators before any modeling analysis.

================================================================================
"""
