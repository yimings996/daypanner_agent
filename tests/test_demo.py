from itertools import permutations
import pytest
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


@pytest.mark.parametrize("order", list(permutations(["run", "study", "report"])))
def test_demo(order):
    confirmed = []
    for key in order:
        proposal = client.post(
            "/demo", json={"confirmed": confirmed, "preview": key}
        ).json()["proposal"]
        assert (
            proposal["reason"]
            == {
                "run": "insufficient travel buffer",
                "study": "calendar conflict",
                "report": "missed deadline",
            }[key]
        )
        confirmed.append(key)
        assert (
            proposal
            in client.post("/demo", json={"confirmed": confirmed}).json()["events"]
        )
    assert len(client.post("/demo", json={}).json()["events"]) == 2


def test_demo_rejects_duplicates_and_unknown_tasks():
    assert (
        client.post("/demo", json={"confirmed": ["study", "study"]}).status_code == 409
    )
    assert client.post("/demo", json={"preview": "unknown"}).status_code == 422


def test_exported_states_match_all_click_paths():
    from scripts.export_demo import export

    states = export()
    assert len(states) == 31
    for key, state in states.items():
        if state["proposal"]:
            assert state["proposal"] in states[key + ","]["events"]


def test_showcase_excludes_workspace(tmp_path):
    from backend.showcase import create_showcase

    (tmp_path / "index.html").write_text("Sample")
    public = TestClient(create_showcase(tmp_path))
    assert public.get("/").text == "Sample"
    assert public.post("/api/demo", json={"preview": "study"}).status_code == 200
    for path in ("tasks", "preferences", "auth/login", "calendar/today", "chat"):
        assert public.get("/api/" + path).status_code == 404
        assert public.post("/api/" + path, json={}).status_code in (404, 405)
