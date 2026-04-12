import json
import anthropic
from typing import Optional
from sqlalchemy.orm import Session

from backend.config import ANTHROPIC_API_KEY
from backend.agent.prompts import SYSTEM_PROMPT
from backend.agent.tools.calendar import get_calendar_events, create_calendar_event, delete_calendar_event
from backend.agent.tools.weather import get_weather
from backend.agent.tools.tasks import manage_tasks
from backend.agent.tools.travel import estimate_travel_time

client = anthropic.AsyncAnthropic(api_key=ANTHROPIC_API_KEY)

#tool schemas tell claude what functions it can call and what arguments they take
TOOL_DEFINITIONS = [
    {
        "name": "get_calendar_events",
        "description": "Retrieve calendar events for a given date range from Google Calendar.",
        "input_schema": {
            "type": "object",
            "properties": {
                "start_date": {"type": "string", "description": "ISO 8601 datetime (e.g. 2025-04-11T00:00:00)"},
                "end_date": {"type": "string", "description": "ISO 8601 datetime (e.g. 2025-04-11T23:59:59)"},
            },
            "required": ["start_date", "end_date"],
        },
    },
    {
        "name": "create_calendar_event",
        "description": "Create a new event on the user's Google Calendar.",
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "start_time": {"type": "string", "description": "ISO 8601 datetime"},
                "end_time": {"type": "string", "description": "ISO 8601 datetime"},
                "description": {"type": "string"},
                "location": {"type": "string"},
            },
            "required": ["title", "start_time", "end_time"],
        },
    },
    {
        "name": "delete_calendar_event",
        "description": "Delete a calendar event by its ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "event_id": {"type": "string"},
            },
            "required": ["event_id"],
        },
    },
    {
        "name": "get_weather",
        "description": "Get weather forecast for a location and date.",
        "input_schema": {
            "type": "object",
            "properties": {
                "latitude": {"type": "number"},
                "longitude": {"type": "number"},
                "date": {"type": "string", "description": "Date in YYYY-MM-DD format"},
            },
            "required": ["latitude", "longitude"],
        },
    },
    {
        "name": "manage_tasks",
        "description": "Create, list, update, complete, or delete tasks.",
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["list", "create", "complete", "delete", "update"],
                },
                "task_id": {"type": "integer", "description": "Required for complete, delete, update"},
                "task": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "priority": {"type": "string", "enum": ["high", "medium", "low"]},
                        "estimated_minutes": {"type": "integer"},
                        "category": {"type": "string", "enum": ["study", "errand", "exercise", "social", "work"]},
                        "deadline": {"type": "string"},
                        "location": {"type": "string"},
                    },
                },
            },
            "required": ["action"],
        },
    },
    {
        "name": "estimate_travel_time",
        "description": "Estimate travel time between two locations.",
        "input_schema": {
            "type": "object",
            "properties": {
                "origin": {"type": "string"},
                "destination": {"type": "string"},
                "mode": {"type": "string", "enum": ["walking", "driving", "transit"]},
            },
            "required": ["origin", "destination"],
        },
    },
]


async def execute_tool(tool_name: str, tool_input: dict, token_data: Optional[dict], db: Optional[Session]) -> str:
    if tool_name == "get_calendar_events":
        result = await get_calendar_events(**tool_input, token_data=token_data)
    elif tool_name == "create_calendar_event":
        result = await create_calendar_event(**tool_input, token_data=token_data)
    elif tool_name == "delete_calendar_event":
        result = await delete_calendar_event(**tool_input, token_data=token_data)
    elif tool_name == "get_weather":
        result = await get_weather(**tool_input)
    elif tool_name == "manage_tasks":
        result = await manage_tasks(**tool_input, db=db)
    elif tool_name == "estimate_travel_time":
        result = await estimate_travel_time(**tool_input)
    else:
        result = {"error": f"Unknown tool: {tool_name}"}

    return json.dumps(result)


async def run_agent(
    user_message: str,
    conversation_history: list,
    token_data: Optional[dict] = None,
    db: Optional[Session] = None,
) -> dict:
    messages = list(conversation_history) + [{"role": "user", "content": user_message}]
    tool_calls_made = []
    max_iterations = 10

    #keep looping until claude returns a final text response instead of more tool calls
    for _ in range(max_iterations):
        response = await client.messages.create(
            model="claude-sonnet-4-6",
            system=SYSTEM_PROMPT,
            messages=messages,
            tools=TOOL_DEFINITIONS,
            max_tokens=4096,
        )

        if response.stop_reason == "tool_use":
            tool_results = []
            assistant_content = response.content

            for block in response.content:
                if block.type == "tool_use":
                    tool_calls_made.append(block.name)
                    result_str = await execute_tool(block.name, block.input, token_data, db)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result_str,
                    })

            messages.append({"role": "assistant", "content": assistant_content})
            messages.append({"role": "user", "content": tool_results})

        else:
            text = ""
            for block in response.content:
                if hasattr(block, "text"):
                    text += block.text
            return {
                "message": text,
                "tool_calls_made": tool_calls_made,
                "updated_history": messages,
            }

    return {
        "message": "I ran into an issue completing this request. Please try again.",
        "tool_calls_made": tool_calls_made,
        "updated_history": messages,
    }
