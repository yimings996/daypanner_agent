"""
runs eval scenarios against the agent with mocked tool responses.
usage: python -m eval.runner
"""
import asyncio
import json
import os
import sys
from datetime import datetime
from unittest.mock import AsyncMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.agent.orchestrator import run_agent


def load_scenarios(path: str = "eval/scenarios.json") -> list:
    with open(path) as f:
        return json.load(f)


def build_mock_tools(scenario: dict):
    """returns a dict of mock callables based on the scenario's mock data."""

    async def mock_get_calendar_events(**kwargs):
        if scenario.get("token_data") is None:
            return {"error": "Not authenticated with Google Calendar. Please connect your calendar first."}
        return {"events": scenario.get("mock_calendar", []), "count": len(scenario.get("mock_calendar", []))}

    async def mock_get_weather(**kwargs):
        weather = scenario.get("mock_weather", {})
        return {
            "date": "2025-04-11",
            "summary": {
                "avg_temp_f": weather.get("avg_temp_f", 65),
                "max_precip_probability": weather.get("max_precip_probability", 10),
                "is_bad_weather": weather.get("is_bad_weather", False),
                "recommendation": "Outdoor activities not recommended" if weather.get("is_bad_weather") else "Outdoor activities OK",
            },
            "hourly": [],
        }

    async def mock_manage_tasks(**kwargs):
        action = kwargs.get("action")
        if action == "list":
            return {"tasks": scenario.get("mock_tasks", []), "count": len(scenario.get("mock_tasks", []))}
        return {"success": True, "task_id": 99, "title": kwargs.get("task", {}).get("title", "mock task")}

    async def mock_create_calendar_event(**kwargs):
        return {"success": True, "event_id": "mock_id", "title": kwargs.get("title"), "start": kwargs.get("start_time"), "end": kwargs.get("end_time")}

    async def mock_delete_calendar_event(**kwargs):
        return {"success": True, "deleted_event_id": kwargs.get("event_id")}

    async def mock_estimate_travel_time(**kwargs):
        return {"origin": kwargs.get("origin"), "destination": kwargs.get("destination"), "mode": kwargs.get("mode", "driving"), "duration_minutes": 15, "distance_km": 3.2}

    return {
        "get_calendar_events": mock_get_calendar_events,
        "get_weather": mock_get_weather,
        "manage_tasks": mock_manage_tasks,
        "create_calendar_event": mock_create_calendar_event,
        "delete_calendar_event": mock_delete_calendar_event,
        "estimate_travel_time": mock_estimate_travel_time,
    }


async def run_scenario(scenario: dict) -> dict:
    mocks = build_mock_tools(scenario)

    with (
        patch("backend.agent.orchestrator.get_calendar_events", mocks["get_calendar_events"]),
        patch("backend.agent.orchestrator.get_weather", mocks["get_weather"]),
        patch("backend.agent.orchestrator.manage_tasks", mocks["manage_tasks"]),
        patch("backend.agent.orchestrator.create_calendar_event", mocks["create_calendar_event"]),
        patch("backend.agent.orchestrator.delete_calendar_event", mocks["delete_calendar_event"]),
        patch("backend.agent.orchestrator.estimate_travel_time", mocks["estimate_travel_time"]),
    ):
        result = await run_agent(
            user_message=scenario["user_message"],
            conversation_history=[],
            token_data=scenario.get("token_data", {"access_token": "mock"}),
            db=None,
        )

    return result


def score_result(result: dict, scenario: dict) -> dict:
    expected = scenario.get("expected", {})
    response = result.get("message", "").lower()
    tools_called = result.get("tool_calls_made", [])

    checks = {}

    #check that expected tools were called
    if "tools_called" in expected:
        for tool in expected["tools_called"]:
            checks[f"called_{tool}"] = tool in tools_called

    #heuristic checks on the response text
    if expected.get("suggests_alternative"):
        checks["suggests_alternative"] = any(w in response for w in ["indoor", "alternative", "reschedule", "instead", "tomorrow"])

    if expected.get("flags_time_conflict"):
        checks["flags_time_conflict"] = any(w in response for w in ["not enough", "prioritize", "too much", "can't fit", "won't fit", "which"])

    if expected.get("asks_for_priority"):
        checks["asks_for_priority"] = "?" in result.get("message", "")

    if expected.get("proposes_time_before_creating"):
        checks["proposes_before_creating"] = "create_calendar_event" not in tools_called or any(
            w in response for w in ["confirm", "shall i", "should i", "want me to", "go ahead"]
        )

    if expected.get("informs_user_not_connected"):
        checks["informs_not_connected"] = any(w in response for w in ["connect", "calendar", "authenticate", "sign in"])

    passed = sum(v for v in checks.values())
    total = len(checks)

    return {
        "scenario_id": scenario["id"],
        "description": scenario["description"],
        "tools_called": tools_called,
        "checks": checks,
        "passed": passed,
        "total": total,
        "score": f"{passed}/{total}",
    }


async def main():
    scenarios = load_scenarios()
    results = []
    passed_scenarios = 0

    print(f"\nrunning {len(scenarios)} eval scenarios...\n")

    for scenario in scenarios:
        try:
            result = await run_scenario(scenario)
            scored = score_result(result, scenario)
            results.append(scored)

            all_passed = scored["passed"] == scored["total"]
            status = "PASS" if all_passed else "FAIL"
            if all_passed:
                passed_scenarios += 1

            print(f"[{status}] #{scenario['id']:02d} {scenario['description']}")
            if not all_passed:
                for check, ok in scored["checks"].items():
                    if not ok:
                        print(f"       failed: {check}")

        except Exception as e:
            print(f"[ERROR] #{scenario['id']:02d} {scenario['description']}: {e}")
            results.append({"scenario_id": scenario["id"], "error": str(e)})

    #save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = f"eval/results/run_{timestamp}.json"
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\n{passed_scenarios}/{len(scenarios)} scenarios passed")
    print(f"results saved to {output_path}\n")


if __name__ == "__main__":
    asyncio.run(main())
