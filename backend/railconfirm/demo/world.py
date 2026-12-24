"""A small invented reservation queue, for demonstrating the software.

The rules below are made up. They were chosen so the pipeline has something with a shape to
learn — a deeper queue position is less likely to clear, tatkal has no RAC, one bad day hits
every booking on that train together — and not measured from any railway. No parameter here
is a claim about Indian Railways, and none may be quoted as one (ADR-0053).

How one booking is generated
----------------------------
1. Berths for a train, class and quota on one date are a single queue. Ranks at or below
   zero hold a berth, the next ``rac_slots`` ranks hold RAC, everyone behind is waitlisted.
2. A group joins at consecutive ranks and is observed some days before the journey.
3. Between booking and observation, and again between observation and charting, a number of
   berths is released. The release is drawn once per booking around a level shared by every
   booking on that train and date, so members of a group move together.
4. The chart outcome is the rank after the second release. A small share of bookings is
   cancelled outright.

The generator uses its own seeded ``random.Random`` and no clock, so one seed always gives
byte-identical rows.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta

DEMO_SEED = 20261224
DEMO_START_DATE = date(2026, 6, 1)
DEMO_JOURNEY_DATES = 100
DEMO_BOOKINGS_PER_DATE = 60

DEMO_COLUMNS: tuple[str, ...] = (
    "train_number",
    "journey_date",
    "class_code",
    "quota_code",
    "initial_status",
    "current_status",
    "final_chart_status",
    "observation_date",
    "booking_group_id",
    "passenger_record_id",
    "is_synthetic",
)

# Not real trains: a 900xx block, so a row cannot be mistaken for an observed service.
DEMO_TRAINS: tuple[str, ...] = ("90001", "90002", "90003", "90004", "90005")

CANCELLED_SHARE = 0.04
"""Invented share of bookings cancelled between observation and charting."""


@dataclass(frozen=True)
class QueueRule:
    """Invented behaviour of one class/quota queue."""

    class_code: str
    quota_code: str
    waitlist_prefix: str
    weight: int
    """Relative share of generated bookings."""
    rac_slots: int
    max_rank: int
    """Deepest rank a booking may join at, RAC ranks included."""
    release_scale: float
    """Berths released before charting on an average date, 30 days out."""


QUEUE_RULES: tuple[QueueRule, ...] = (
    QueueRule("SL", "GN", "GNWL", 34, 24, 170, 62.0),
    QueueRule("3A", "GN", "GNWL", 28, 14, 110, 36.0),
    QueueRule("2A", "GN", "GNWL", 14, 8, 50, 15.0),
    QueueRule("SL", "TQ", "TQWL", 13, 0, 50, 11.0),
    QueueRule("3A", "TQ", "TQWL", 11, 0, 36, 7.0),
)


def _status(rank: int, rule: QueueRule) -> str:
    """Write a queue rank the way a ticket shows it."""
    if rank <= 0:
        return "CNF"
    if rank <= rule.rac_slots:
        return f"RAC/{rank}"
    return f"{rule.waitlist_prefix}/{rank - rule.rac_slots}"


def _released(rng: random.Random, rule: QueueRule, days: int, day_level: float) -> int:
    """Berths released over ``days``: more with time, less than proportionally."""
    mean = rule.release_scale * (max(days, 0) / 30) ** 0.5 * day_level
    if mean <= 0:
        return 0
    shape = 6.0
    return int(rng.gammavariate(shape, mean / shape))


def generate_rows(
    seed: int = DEMO_SEED,
    *,
    journey_dates: int = DEMO_JOURNEY_DATES,
    bookings_per_date: int = DEMO_BOOKINGS_PER_DATE,
) -> list[dict[str, str]]:
    """Generate passenger rows in ``DEMO_COLUMNS`` order, every one marked synthetic."""
    if journey_dates < 1 or bookings_per_date < 1:
        raise ValueError("journey_dates and bookings_per_date must be positive.")

    rng = random.Random(seed)
    weights = [rule.weight for rule in QUEUE_RULES]
    rows: list[dict[str, str]] = []
    booking_number = 0

    for offset in range(journey_dates):
        journey = DEMO_START_DATE + timedelta(days=offset)
        # One level per train and date: what makes bookings on it succeed or fail together.
        levels = {train: rng.uniform(0.55, 1.45) for train in DEMO_TRAINS}
        for _ in range(bookings_per_date):
            booking_number += 1
            rule = rng.choices(QUEUE_RULES, weights=weights)[0]
            train = rng.choice(DEMO_TRAINS)
            group_size = rng.choices((1, 2, 3, 4, 5, 6), weights=(46, 27, 12, 10, 3, 2))[0]
            # Tatkal opens the day before; every other quota is observed over weeks.
            booked_days = 2 if rule.quota_code == "TQ" else rng.randint(8, 60)
            observed_days = 1 if rule.quota_code == "TQ" else rng.randint(1, booked_days)
            # Skewed towards the front of the queue, so the shallow bands hold enough rows.
            first_rank = 1 + int(rule.max_rank * rng.random() ** 1.5)

            before = _released(rng, rule, booked_days - observed_days, levels[train])
            after = _released(rng, rule, observed_days, levels[train])
            if rule.quota_code == "TQ":
                # A day of ordinary drift is far too little; tatkal clears at charting.
                after = _released(rng, rule, 30, levels[train])
            cancelled = rng.random() < CANCELLED_SHARE

            group_id = f"DEMO-B{booking_number:05d}"
            for member in range(group_size):
                booked_rank = first_rank + member
                observed_rank = booked_rank - before
                rows.append(
                    {
                        "train_number": train,
                        "journey_date": journey.isoformat(),
                        "class_code": rule.class_code,
                        "quota_code": rule.quota_code,
                        "initial_status": _status(booked_rank, rule),
                        "current_status": _status(observed_rank, rule),
                        "final_chart_status": (
                            "CAN" if cancelled else _status(observed_rank - after, rule)
                        ),
                        "observation_date": (
                            journey - timedelta(days=observed_days)
                        ).isoformat(),
                        "booking_group_id": group_id,
                        "passenger_record_id": f"{group_id}-P{member + 1}",
                        "is_synthetic": "true",
                    }
                )
    return rows
