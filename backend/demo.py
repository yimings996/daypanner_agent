"""Replay a small, self-contained sample day without accounts or provider calls."""

from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.agent.scheduling import Candidate, validate

router = APIRouter()
DAY = "2027-01-04T"
Slot = Literal["study", "run", "report"]
# Title, requested time, duration, minimum gap, deadline
TASKS = {
    "study": ("Study for systems", "09:00", 60, 15, "12:00"),
    "run": ("Run at the park", "13:15", 45, 30, "17:00"),
    "report": ("Finish lab report", "11:30", 45, 15, "12:00"),
}


class DemoRequest(BaseModel):
    confirmed: list[Slot] = Field(default_factory=list, max_length=len(TASKS))
    preview: Slot | None = None


def find_slot(key, events):
    title, requested, minutes, gap, deadline = TASKS[key]
    first = datetime.fromisoformat(DAY + requested)
    # Prefer the requested time, then later slots, then earlier alternatives.
    slots = [first + timedelta(minutes=15 * i) for i in range(53)]
    slots.extend(first - timedelta(minutes=15 * i) for i in range(1, 25))
    reason = None
    for start in slots:
        end = start + timedelta(minutes=minutes)
        candidate = Candidate(
            title=title,
            start_time=start.isoformat(),
            end_time=end.isoformat(),
            travel_minutes=gap,
        )
        error = validate(candidate, events, DAY + deadline)
        if not error:
            return dict(
                title=title,
                start=start.isoformat(),
                end=end.isoformat(),
                reason=reason,
                key=key,
            )
        reason = reason or error
    raise HTTPException(409, "No valid slot left. Reset the sample day to try again.")


@router.post("/demo")
def demo(request: DemoRequest):
    events = [
        dict(title="Team stand-up", start=DAY + "09:00", end=DAY + "09:30"),
        dict(title="Lunch on campus", start=DAY + "12:00", end=DAY + "13:00"),
    ]
    if (
        len(set(request.confirmed)) != len(request.confirmed)
        or request.preview in request.confirmed
    ):
        raise HTTPException(409, "Already scheduled.")
    for key in request.confirmed:
        events.append(find_slot(key, events))
    return {
        "events": sorted(events, key=lambda e: e["start"]),
        "proposal": find_slot(request.preview, events) if request.preview else None,
        "tasks": [
            dict(key=k, title=t, requested=r, minutes=m, gap=g, deadline=d)
            for k, (t, r, m, g, d) in TASKS.items()
        ],
    }
