from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class TaskCreate(BaseModel):
    title: str
    priority: str = "medium"
    estimated_minutes: Optional[int] = None
    category: Optional[str] = None
    deadline: Optional[str] = None
    location: Optional[str] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    priority: Optional[str] = None
    estimated_minutes: Optional[int] = None
    category: Optional[str] = None
    deadline: Optional[str] = None
    location: Optional[str] = None
    completed: Optional[bool] = None


class TaskOut(BaseModel):
    id: int
    title: str
    priority: str
    estimated_minutes: Optional[int]
    category: Optional[str]
    deadline: Optional[str]
    location: Optional[str]
    completed: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessage] = []


class ChatResponse(BaseModel):
    proposals: dict[str, dict] = {}
    message: str
    tool_calls_made: List[str] = []


class PreferenceSet(BaseModel):
    key: str
    value: str
