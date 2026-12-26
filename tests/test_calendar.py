import json
import httpx
from openai import AsyncOpenAI
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from backend import main
from backend.agent import orchestrator
from backend.agent.tools import calendar

event = dict(title="Study", start_time="2027-01-01T10:00", end_time="2027-01-01T11:00")
busy = {"start": "2027-01-01T15:30Z", "end": "2027-01-01T16:00Z"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setitem(
        main.sessions, "test", {"token_data": {"access_token": "fake"}, "pending": {}}
    )
    with TestClient(main.app) as api:
        api.cookies.set("planner", "test")
        yield api


@pytest.mark.parametrize(
    "snapshot,status",
    [({"events": []}, 200), ({"events": [busy]}, 409), ({"error": "offline"}, 409)],
)
def test_replan_and_confirm(client, monkeypatch, snapshot, status):
    task = client.post(
        "/tasks", json={"title": "Study", "deadline": event["end_time"]}
    ).json()

    requests = []

    def respond(request):
        assert request.url.path == "/v1/responses"
        body = json.loads(request.content)
        requests.append(body)
        assert body["store"] is False
        assert all(t["type"] == "function" and "parameters" in t for t in body["tools"])
        i = len(requests)
        if i <= 2:
            end = "2027-01-01T12:00" if i == 1 else event["end_time"]
            item = dict(
                type="function_call",
                name="create_calendar_event",
                id=f"fc_{i}",
                call_id=f"call_{i}",
                arguments=json.dumps(dict(event, task_id=task["id"], end_time=end)),
            )
        else:
            item = dict(
                type="message",
                id="msg_1",
                role="assistant",
                status="completed",
                content=[dict(type="output_text", text="Review", annotations=[])],
            )
        return httpx.Response(
            200,
            json=dict(
                id=f"resp_{i}", object="response", status="completed", output=[item]
            ),
        )

    sdk = AsyncOpenAI(
        api_key="test",
        base_url="https://example.test/v1",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)),
    )
    monkeypatch.setattr(orchestrator, "client", sdk)
    monkeypatch.setattr(
        orchestrator, "get_calendar_events", AsyncMock(return_value={"events": []})
    )
    monkeypatch.setattr(main, "get_calendar_events", AsyncMock(return_value=snapshot))
    write = AsyncMock(return_value={"success": True})
    monkeypatch.setattr(main, "create_calendar_event", write)
    result = client.post("/chat", json={"message": "Book study"}).json()
    assert result["message"] == "Review"
    assert requests[1]["tool_choice"] == {
        "type": "function",
        "name": "create_calendar_event",
    }
    assert requests[2]["tool_choice"] == "auto"
    retry = requests[1]["input"][-1]
    assert retry["type"] == "function_call_output"
    assert retry["call_id"] == "call_1"
    assert "missed deadline" in retry["output"]
    assert requests[2]["input"][-1]["call_id"] == "call_2"
    (key,) = result["proposals"]
    write.assert_not_awaited()
    url = "/calendar/confirm/" + key
    client.cookies.clear()
    assert client.post(url).status_code == 409
    client.cookies.set("planner", "test")
    assert client.post(url).status_code == status
    assert client.post(url).status_code == 409
    assert write.await_count == int(status == 200)


def test_paged_calendar(client, monkeypatch):
    service = MagicMock()
    monkeypatch.setattr(calendar, "get_calendar_service", lambda token: service)
    requests = service.events.return_value.list
    execute = requests.return_value.execute
    execute.side_effect = [
        {"items": [], "nextPageToken": "next"},
        {
            "items": [
                {
                    "id": "1",
                    "start": {"date": "2027-01-01"},
                    "end": {"date": "2027-01-02"},
                }
            ]
        },
    ]
    assert client.get("/calendar/today").json()["count"] == 1
    assert requests.call_args.kwargs["pageToken"] == "next"
    execute.assert_called_with(num_retries=2)


def test_invalid_state(client):
    assert client.get("/auth/callback?code=fake&state=bad").status_code == 400
