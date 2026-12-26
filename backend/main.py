from backend.demo import router as demo_router
from backend.config import OPENAI_API_KEY
import asyncio
import secrets
from datetime import datetime, timedelta
from backend.agent.scheduling import Candidate, ZONE, instant
from backend.agent.proposals import check
from backend.agent.tools.calendar import create_calendar_event, delete_calendar_event
from backend.config import FRONTEND_URL
from contextlib import asynccontextmanager


from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

import google_auth_oauthlib.flow as google_flow

from backend.config import (
    GOOGLE_CLIENT_ID,
    GOOGLE_CLIENT_SECRET,
    GOOGLE_REDIRECT_URI,
    GOOGLE_SCOPES,
)
from backend.db.database import get_db, init_db
from backend.db.models import Task, UserPreference
from backend.models.schemas import (
    TaskCreate,
    TaskUpdate,
    TaskOut,
    ChatRequest,
    ChatResponse,
    PreferenceSet,
)
from backend.agent.orchestrator import run_agent
from backend.agent.tools.calendar import get_calendar_events

flows = {}
write_lock = asyncio.Lock()
sessions: dict[str, dict] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="AI Planner Agent", lifespan=lifespan)
app.include_router(demo_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/auth/login")
async def auth_login():
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(
            400,
            "Google OAuth not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET.",
        )

    flow = google_flow.Flow.from_client_config(
        {
            "web": {
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "redirect_uris": [GOOGLE_REDIRECT_URI],
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        },
        scopes=GOOGLE_SCOPES,
    )
    flow.redirect_uri = GOOGLE_REDIRECT_URI
    auth_url, state = flow.authorization_url(
        access_type="offline", include_granted_scopes="true"
    )
    flows[state] = flow
    response = RedirectResponse(auth_url)
    response.set_cookie(
        "oauth_state",
        state,
        httponly=True,
        max_age=600,
        secure=FRONTEND_URL.startswith("https"),
    )
    return response


@app.get("/auth/callback")
async def auth_callback(request: Request, code: str, state: str):
    if request.cookies.get("oauth_state") != state or state not in flows:
        raise HTTPException(400, "Invalid OAuth state")
    flow = flows.pop(state)
    flow.fetch_token(code=code)
    creds = flow.credentials
    sid = secrets.token_urlsafe()
    sessions[sid] = {
        "pending": {},
        "token_data": {
            "access_token": creds.token,
            "refresh_token": creds.refresh_token,
            "client_id": GOOGLE_CLIENT_ID,
            "client_secret": GOOGLE_CLIENT_SECRET,
        },
    }
    response = RedirectResponse(FRONTEND_URL + "?auth=success")
    response.delete_cookie("oauth_state")
    response.set_cookie(
        "planner",
        sid,
        httponly=True,
        samesite="lax",
        secure=FRONTEND_URL.startswith("https"),
    )
    return response


def session(request: Request):
    return sessions.get(request.cookies.get("planner"), {})


@app.get("/auth/status")
async def auth_status(request: Request):
    return {"authenticated": bool(session(request)), "demo": not OPENAI_API_KEY}


@app.get("/calendar/today")
async def calendar_today(request: Request):
    start = datetime.now(ZONE).replace(hour=0, minute=0, second=0, microsecond=0)
    return await get_calendar_events(
        start.isoformat(),
        (start + timedelta(days=1)).isoformat(),
        token_data=session(request).get("token_data"),
    )


@app.post("/calendar/confirm/{proposal_id}")
async def confirm(request: Request, proposal_id: str, db: Session = Depends(get_db)):
    current = session(request)
    async with write_lock:
        item = current.get("pending", {}).pop(proposal_id, None)
        if not item:
            raise HTTPException(409, "Expired or already confirmed proposal")
        token = current["token_data"]
        if "event_id" in item:
            result = await delete_calendar_event(item["event_id"], token)
        else:
            candidate = Candidate(**item)
            error = await check(candidate, token, db, get_calendar_events)
            if error:
                raise HTTPException(409, error)
            fields = candidate.model_dump(exclude={"task_id", "travel_minutes"})
            for key in ("start_time", "end_time"):
                fields[key] = instant(fields[key]).astimezone(ZONE).isoformat()
            result = await create_calendar_event(
                **fields, request_id=proposal_id, token_data=token
            )
        if "error" in result:
            raise HTTPException(502, result["error"])
        return result


@app.post("/chat", response_model=ChatResponse)
async def chat(request: Request, req: ChatRequest, db: Session = Depends(get_db)):
    current = session(request)
    result = await run_agent(
        user_message=req.message,
        conversation_history=[msg.model_dump() for msg in req.history],
        token_data=current.get("token_data"),
        db=db,
    )
    current["pending"] = result.get("pending", {})
    return ChatResponse(
        message=result["message"],
        tool_calls_made=result["tool_calls_made"],
        proposals=current["pending"],
    )


@app.delete("/chat/history")
async def clear_history(request: Request):
    session(request).pop("pending", None)
    return {"cleared": True}


@app.get("/tasks", response_model=list[TaskOut])
async def list_tasks(db: Session = Depends(get_db)):
    return db.query(Task).filter(Task.completed == False).all()  # noqa: E712


@app.post("/tasks", response_model=TaskOut, status_code=201)
async def create_task(task: TaskCreate, db: Session = Depends(get_db)):
    new_task = Task(**task.model_dump())
    db.add(new_task)
    db.commit()
    db.refresh(new_task)
    return new_task


@app.patch("/tasks/{task_id}", response_model=TaskOut)
async def update_task(task_id: int, update: TaskUpdate, db: Session = Depends(get_db)):
    t = db.query(Task).filter(Task.id == task_id).first()
    if not t:
        raise HTTPException(404, "Task not found")
    for field, val in update.model_dump(exclude_unset=True).items():
        setattr(t, field, val)
    db.commit()
    db.refresh(t)
    return t


@app.delete("/tasks/{task_id}")
async def delete_task(task_id: int, db: Session = Depends(get_db)):
    t = db.query(Task).filter(Task.id == task_id).first()
    if not t:
        raise HTTPException(404, "Task not found")
    db.delete(t)
    db.commit()
    return {"deleted": task_id}


@app.get("/preferences")
async def get_preferences(db: Session = Depends(get_db)):
    prefs = db.query(UserPreference).all()
    return {p.key: p.value for p in prefs}


@app.post("/preferences")
async def set_preference(pref: PreferenceSet, db: Session = Depends(get_db)):
    existing = db.query(UserPreference).filter(UserPreference.key == pref.key).first()
    if existing:
        existing.value = pref.value
    else:
        db.add(UserPreference(key=pref.key, value=pref.value))
    db.commit()
    return {"key": pref.key, "value": pref.value}
