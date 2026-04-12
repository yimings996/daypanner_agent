import json
from datetime import datetime, timezone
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


async def get_calendar_events(start_date: str, end_date: str, token_data: Optional[dict] = None) -> dict:
    if not token_data:
        return {"error": "Not authenticated with Google Calendar. Please connect your calendar first."}

    try:
        service = get_calendar_service(token_data)
        events_result = service.events().list(
            calendarId="primary",
            timeMin=start_date if start_date.endswith("Z") else start_date + "Z",
            timeMax=end_date if end_date.endswith("Z") else end_date + "Z",
            singleEvents=True,
            orderBy="startTime",
        ).execute()

        #normalize to a consistent shape since the api returns slightly different formats
        #for all-day events vs timed events
        events = []
        for e in events_result.get("items", []):
            start = e["start"].get("dateTime", e["start"].get("date"))
            end = e["end"].get("dateTime", e["end"].get("date"))
            events.append({
                "id": e["id"],
                "title": e.get("summary", "Untitled"),
                "start": start,
                "end": end,
                "location": e.get("location"),
                "description": e.get("description"),
            })

        return {"events": events, "count": len(events)}

    except HttpError as e:
        return {"error": f"Google Calendar API error: {str(e)}"}


async def create_calendar_event(
    title: str,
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
            "summary": title,
            "start": {"dateTime": start_time, "timeZone": "America/New_York"},
            "end": {"dateTime": end_time, "timeZone": "America/New_York"},
        }
        if description:
            event_body["description"] = description
        if location:
            event_body["location"] = location

        created = service.events().insert(calendarId="primary", body=event_body).execute()
        return {
            "success": True,
            "event_id": created["id"],
            "html_link": created.get("htmlLink"),
            "title": title,
            "start": start_time,
            "end": end_time,
        }

    except HttpError as e:
        return {"error": f"Google Calendar API error: {str(e)}"}


async def delete_calendar_event(event_id: str, token_data: Optional[dict] = None) -> dict:
    if not token_data:
        return {"error": "Not authenticated with Google Calendar."}

    try:
        service = get_calendar_service(token_data)
        service.events().delete(calendarId="primary", eventId=event_id).execute()
        return {"success": True, "deleted_event_id": event_id}

    except HttpError as e:
        return {"error": f"Google Calendar API error: {str(e)}"}
