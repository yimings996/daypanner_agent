import json
from openai import AsyncOpenAI, APIError
from typing import Optional
from sqlalchemy.orm import Session

from backend.config import OPENAI_API_KEY, OPENAI_MODEL
from backend.agent.prompts import SYSTEM_PROMPT
from backend.agent.tools.calendar import get_calendar_events
from backend.agent.proposals import propose
from backend.agent.scheduling import ZONE, OPEN, CLOSE
from datetime import datetime
from backend.agent.tools.weather import get_weather
from backend.agent.tools.tasks import manage_tasks
from backend.agent.tools.travel import estimate_travel_time

client = AsyncOpenAI(api_key=OPENAI_API_KEY, timeout=45) if OPENAI_API_KEY else None

TOOL_DEFINITIONS = [
    {
        "name": "get_calendar_events",
        "description": "Retrieve calendar events for a given date range from Google Calendar.",
        "type": "function",
        "strict": False,
        "parameters": {
            "type": "object",
            "properties": {
                "start_date": {
                    "type": "string",
                    "description": "ISO 8601 datetime (e.g. 2025-04-11T00:00:00)",
                },
                "end_date": {
                    "type": "string",
                    "description": "ISO 8601 datetime (e.g. 2025-04-11T23:59:59)",
                },
            },
            "required": ["start_date", "end_date"],
        },
    },
    {
        "name": "create_calendar_event",
        "description": "Validate and propose a calendar event for UI approval.",
        "type": "function",
        "strict": False,
        "parameters": {
            "type": "object",
            "properties": {
                "task_id": {
                    "type": "integer",
                    "description": "Include for existing tasks to enforce their deadline",
                },
                "travel_minutes": {
                    "type": "integer",
                    "description": "Required gap on either side, including travel",
                },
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
        "description": "Propose deleting an event by ID for user confirmation.",
        "type": "function",
        "strict": False,
        "parameters": {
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
        "type": "function",
        "strict": False,
        "parameters": {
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
        "type": "function",
        "strict": False,
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["list", "create", "complete", "delete", "update"],
                },
                "task_id": {
                    "type": "integer",
                    "description": "Required for complete, delete, update",
                },
                "task": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "priority": {
                            "type": "string",
                            "enum": ["high", "medium", "low"],
                        },
                        "estimated_minutes": {"type": "integer"},
                        "category": {
                            "type": "string",
                            "enum": ["study", "errand", "exercise", "social", "work"],
                        },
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
        "type": "function",
        "strict": False,
        "parameters": {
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


async def execute_tool(
    tool_name: str,
    tool_input: dict,
    token_data: Optional[dict],
    db: Optional[Session],
    pending,
) -> str:
    if tool_name == "get_calendar_events":
        result = await get_calendar_events(**tool_input, token_data=token_data)
    elif tool_name in ("create_calendar_event", "delete_calendar_event"):
        result = await propose(
            tool_name, tool_input, token_data, db, get_calendar_events, pending
        )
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
    pending = {}
    messages = list(conversation_history) + [{"role": "user", "content": user_message}]
    tool_calls_made = []
    max_iterations = 10

    def finish(message, proposals=None):
        return {
            "message": message,
            "tool_calls_made": tool_calls_made,
            "updated_history": messages,
            "pending": proposals or {},
        }

    if client is None:
        return finish(
            "Live chat requires an OpenAI API key. Try the mock demo instead."
        )

    instructions = (
        SYSTEM_PROMPT
        + f"\nNow {datetime.now(ZONE).isoformat()}, zone {ZONE}, availability {OPEN}-{CLOSE}."
    )
    # Force one revised proposal per rejected slot. A second rejection can
    # return to the user for clarification if no feasible time remains.
    retry_slot = False
    for _ in range(max_iterations):
        try:
            response = await client.responses.create(
                model=OPENAI_MODEL,
                instructions=instructions,
                input=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice={"type": "function", "name": "create_calendar_event"}
                if retry_slot
                else "auto",
                parallel_tool_calls=False,
                max_output_tokens=4096,
                store=False,
            )
        except APIError:
            return finish(
                "The planning service is unavailable. Check your task list before retrying."
            )
        if response.status != "completed":
            return finish("Planning stopped early. Please try a shorter request.")
        calls = [item for item in response.output if item.type == "function_call"]
        if not calls:
            return finish(
                response.output_text or "Please clarify the request.", pending
            )

        # Replay the full output and pair each result with its original call.
        messages.extend(response.output)
        for call in calls:
            tool_calls_made.append(call.name)
            try:
                args = json.loads(call.arguments)
                if not isinstance(args, dict):
                    raise ValueError("Expected an object")
                result = await execute_tool(call.name, args, token_data, db, pending)
            except (ValueError, TypeError):
                result = json.dumps(
                    {"error": "Invalid tool arguments. Check the tool schema."}
                )
            retry_slot = (
                not retry_slot
                and call.name == "create_calendar_event"
                and json.loads(result).get("error")
                in {
                    "missed deadline",
                    "calendar conflict",
                    "insufficient travel buffer",
                    "outside availability",
                    "invalid duration",
                }
            )
            messages.append(
                {
                    "type": "function_call_output",
                    "call_id": call.call_id,
                    "output": result,
                }
            )

    return finish("Could not complete the plan within the tool limit. Try fewer tasks.")
