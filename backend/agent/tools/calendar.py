from asyncio import to_thread
from backend.agent.scheduling import instant, ZONE
from google.auth.exceptions import GoogleAuthError

from typing import Optional
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


def get_calendar_service(token_data: dict):
    creds = Credentials(
        token=token_data.get("access_token"),
        refresh_token=token_data.get("refresh_token"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=token_data.get("client_id"),
        client_secret=token_data.get("client_secret"),
    )
    return build("calendar", "v3", credentials=creds)


async def get_calendar_events(
    start_date: str, end_date: str, token_data: Optional[dict] = None
) -> dict:
    if not token_data:
        return {
            "error": "Not authenticated with Google Calendar. Please connect your calendar first."
        }

    try:
        service = get_calendar_service(token_data)
        items = []
        page = None
        while True:
            request = service.events().list(
                calendarId="primary",
                timeMin=instant(start_date).isoformat(),
                timeMax=instant(end_date).isoformat(),
                singleEvents=True,
                orderBy="startTime",
                pageToken=page,
            )
            response = await to_thread(request.execute, num_retries=2)
            items.extend(response["items"])
            page = response.get("nextPageToken")
            if not page:
                break

        events = []
        for e in items:
            if e.get("status") == "cancelled" or e.get("transparency") == "transparent":
                continue
            start = e["start"].get("dateTime", e["start"].get("date"))
            end = e["end"].get("dateTime", e["end"].get("date"))
            events.append(
                {
                    "id": e["id"],
                    "title": e.get("summary", "Untitled"),
                    "start": start,
                    "end": end,
                    "location": e.get("location"),
                    "description": e.get("description"),
                }
            )

        return {"events": events, "count": len(events)}

    except (HttpError, GoogleAuthError, OSError, ValueError, KeyError):
        return {
            "error": "Calendar operation failed. Check Calendar before trying again."
        }


async def create_calendar_event(
    title: str,
    request_id: str,
    start_time: str,
    end_time: str,
    description: Optional[str] = None,
    location: Optional[str] = None,
    token_data: Optional[dict] = None,
) -> dict:
    if not token_data:
        return {"error": "Not authenticated with Google Calendar."}

    try:
        service = get_calendar_service(token_data)
        event_body = {
            "id": request_id,
            "summary": title,
            "start": {"dateTime": start_time, "timeZone": ZONE.key},
            "end": {"dateTime": end_time, "timeZone": ZONE.key},
        }
        if description:
            event_body["description"] = description
        if location:
            event_body["location"] = location

        created = await to_thread(
            service.events().insert(calendarId="primary", body=event_body).execute
        )
        return {
            "success": True,
            "event_id": created["id"],
            "html_link": created.get("htmlLink"),
            "title": title,
            "start": start_time,
            "end": end_time,
        }

    except (HttpError, GoogleAuthError, OSError, ValueError, KeyError):
        return {
            "error": "Calendar operation failed. Check Calendar before trying again."
        }


async def delete_calendar_event(
    event_id: str, token_data: Optional[dict] = None
) -> dict:
    if not token_data:
        return {"error": "Not authenticated with Google Calendar."}

    try:
        service = get_calendar_service(token_data)
        await to_thread(
            service.events().delete(calendarId="primary", eventId=event_id).execute
        )
        return {"success": True, "deleted_event_id": event_id}

    except (HttpError, GoogleAuthError, OSError, ValueError, KeyError):
        return {
            "error": "Calendar operation failed. Check Calendar before trying again."
        }
