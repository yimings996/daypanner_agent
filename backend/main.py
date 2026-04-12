import json
from contextlib import asynccontextmanager
from typing import Optional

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
from backend.models.schemas import TaskCreate, TaskUpdate, TaskOut, ChatRequest, ChatResponse, PreferenceSet
from backend.agent.orchestrator import run_agent
from backend.agent.tools.calendar import get_calendar_events

#swap for redis in production
sessions: dict[str, dict] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="AI Planner Agent", lifespan=lifespan)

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
        raise HTTPException(400, "Google OAuth not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET.")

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
    auth_url, state = flow.authorization_url(access_type="offline", include_granted_scopes="true")
    sessions["oauth_state"] = state
    return RedirectResponse(auth_url)


@app.get("/auth/callback")
async def auth_callback(code: str, state: str):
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
        state=state,
    )
    flow.redirect_uri = GOOGLE_REDIRECT_URI
    flow.fetch_token(code=code)
    creds = flow.credentials
    sessions["token_data"] = {
        "access_token": creds.token,
        "refresh_token": creds.refresh_token,
        "client_id": GOOGLE_CLIENT_ID,
        "client_secret": GOOGLE_CLIENT_SECRET,
    }
    return RedirectResponse("http://localhost:3000?auth=success")


@app.get("/auth/status")
async def auth_status():
    return {"authenticated": "token_data" in sessions}


@app.get("/calendar/today")
async def calendar_today():
    token_data = sessions.get("token_data")
    from datetime import date, datetime, timezone
    today = date.today()
    start = datetime(today.year, today.month, today.day, 0, 0, 0).isoformat()
    end = datetime(today.year, today.month, today.day, 23, 59, 59).isoformat()
    return await get_calendar_events(start, end, token_data=token_data)


#single conversation store, not multi-user safe
conversation_store: list = []


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, db: Session = Depends(get_db)):
    token_data = sessions.get("token_data")

    result = await run_agent(
        user_message=req.message,
        conversation_history=req.history or conversation_store,
        token_data=token_data,
        db=db,
    )

    conversation_store.clear()
    conversation_store.extend(result["updated_history"])

    return ChatResponse(
        message=result["message"],
        tool_calls_made=result["tool_calls_made"],
    )


@app.delete("/chat/history")
async def clear_history():
    conversation_store.clear()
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
