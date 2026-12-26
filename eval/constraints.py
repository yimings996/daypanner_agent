"""Offline regression benchmark. Labels are independent of validator output."""

from collections import Counter
from time import perf_counter_ns
from statistics import median
from backend.agent.scheduling import Candidate, validate

DAY = "2027-01-04"
BUSY = [{"start": DAY + "T12:00", "end": DAY + "T13:00"}]
ALL_DAY = [{"start": DAY, "end": "2027-01-05"}]
CONFLICT = "calendar conflict"
GAP = "insufficient travel buffer"
HOURS = "outside availability"
LATE = "missed deadline"
DURATION = "invalid duration"


def case(start, end, expected=None, travel=15, deadline=None, events=BUSY):
    item = Candidate(
        title="Study",
        start_time=DAY + "T" + start,
        end_time=DAY + "T" + end,
        travel_minutes=travel,
    )
    return item, events, deadline, expected


CASES = [
    case("08:00", "09:00"),
    case("21:00", "22:00"),
    case("07:59", "09:00", HOURS),
    case("21:00", "22:01", HOURS),
    case("10:00", "10:00", DURATION),
    case("11:00", "10:00", DURATION),
    case("11:00", "11:45"),
    case("11:00", "11:46", GAP),
    case("13:14", "14:00", GAP),
    case("13:15", "14:00"),
    case("13:29", "14:00", GAP, 30),
    case("13:30", "14:00", travel=30),
    case("11:00", "12:01", CONFLICT),
    case("12:10", "12:20", CONFLICT),
    case("11:00", "14:00", CONFLICT),
    case("17:00Z", "18:00Z", CONFLICT),
    case("09:00", "10:00", CONFLICT, events=ALL_DAY),
    case("09:00", "10:00", deadline=DAY + "T10:00"),
    case("09:00", "10:01", LATE, deadline=DAY + "T10:00"),
    case("09:00", "10:00", deadline=DAY),
]


def benchmark():
    elapsed = []
    counts = Counter()
    for item, events, deadline, label in CASES:
        start = perf_counter_ns()
        result = validate(item, events, deadline)
        elapsed.append(perf_counter_ns() - start)
        counts["correct"] += result == label
        counts["valid"] += label is None
        counts["accepted"] += result is None
        counts["false_accept"] += result is None and label is not None
        counts["false_reject"] += result is not None and label is None
        counts["accepted_conflicts"] += result is None and label == CONFLICT
    print(dict(counts), "cases", len(CASES), "median_us", median(elapsed) / 1000)
    return counts["correct"] == len(CASES)


if __name__ == "__main__":
    raise SystemExit(0 if benchmark() else 1)
