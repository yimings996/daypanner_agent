from datetime import timedelta
from uuid import uuid4

from backend.agent.scheduling import Candidate, instant, validate
from backend.db.models import Task


async def check(candidate, token, db, read_events, pending=()):
    try:
        start, end = instant(candidate.start_time), instant(candidate.end_time)
        deadline = None
        if candidate.task_id is not None:
            task = db.get(Task, candidate.task_id) if db is not None else None
            if not task or task.completed:
                return "Task unavailable"
            deadline = task.deadline
        error = validate(candidate, [], deadline)
        if error:
            return error
        margin = timedelta(days=1)
        data = await read_events(
            (start - margin).isoformat(), (end + margin).isoformat(), token_data=token
        )
        if "error" in data:
            return data["error"]
        events = list(data["events"])
        for item in pending:
            if "start_time" in item:
                other = Candidate(**item)
                error = validate(
                    other, [{"start": candidate.start_time, "end": candidate.end_time}]
                )
                if error:
                    return error
                events.append({"start": other.start_time, "end": other.end_time})
        return validate(candidate, events)
    except (ValueError, TypeError, OverflowError, KeyError):
        return "Invalid time or deadline. Check ISO dates and UTC offsets."


async def propose(name, args, token, db, read_events, pending):
    if not token:
        return {"error": "Connect Google Calendar first"}
    if name == "create_calendar_event":
        try:
            candidate = Candidate(**args)
        except ValueError:
            return {"error": "Invalid event fields"}
        error = await check(candidate, token, db, read_events, pending.values())
        if error:
            return {"error": error, "action": "Replan before requesting confirmation"}
        item = candidate.model_dump(exclude_none=True)
    else:
        if not isinstance(args.get("event_id"), str) or not args["event_id"]:
            return {"error": "Missing event ID"}
        item = {"event_id": args["event_id"]}
    pending[uuid4().hex] = item
    return {"status": "Awaiting user confirmation in UI", "proposal": item}
