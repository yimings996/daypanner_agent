"""Calendar policy. Compare instants in UTC, availability in local wall time."""

import os
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field

ZONE = ZoneInfo(os.getenv("PLANNER_TZ", "America/New_York"))
OPEN = time.fromisoformat(os.getenv("AVAILABLE_FROM", "08:00"))
CLOSE = time.fromisoformat(os.getenv("AVAILABLE_UNTIL", "22:00"))
BUFFER = timedelta(minutes=15)


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1)
    start_time: str
    end_time: str
    location: str | None = None
    description: str | None = None
    task_id: int | None = None
    travel_minutes: int = Field(default=15, ge=0, le=1440)


def instant(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZONE)
        back = dt.astimezone(timezone.utc).astimezone(ZONE)
        if back != dt or dt.utcoffset() != dt.replace(fold=1).utcoffset():
            raise ValueError("Use an explicit UTC offset for DST transitions")
    return dt.astimezone(timezone.utc)


def validate(candidate, events, deadline=None):
    start, end = instant(candidate.start_time), instant(candidate.end_time)
    local, finish = start.astimezone(ZONE), end.astimezone(ZONE)
    if end <= start:
        return "invalid duration"
    if local.date() != finish.date() or local.time() < OPEN or finish.time() > CLOSE:
        return "outside availability"
    if deadline:
        limit = instant(deadline)
        if len(deadline) == 10:
            limit = (limit.astimezone(ZONE) + timedelta(days=1)).astimezone(
                timezone.utc
            )
        if end > limit:
            return "missed deadline"
    gap = max(BUFFER, timedelta(minutes=candidate.travel_minutes))
    for event in events:
        left, right = instant(event["start"]), instant(event["end"])
        if right <= left:
            return "invalid calendar interval"
        if start < right and end > left:
            return "calendar conflict"
        if start < right + gap and end > left - gap:
            return "insufficient travel buffer"
    return None
