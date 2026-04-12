from sqlalchemy import Column, Integer, String, Boolean, Text, DateTime
from sqlalchemy.sql import func
from backend.db.database import Base


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String, nullable=False)
    priority = Column(String, default="medium")
    estimated_minutes = Column(Integer)
    category = Column(String)
    deadline = Column(String)
    location = Column(String)
    completed = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())


class UserPreference(Base):
    __tablename__ = "user_preferences"

    key = Column(String, primary_key=True)
    value = Column(String)


class PlanningHistory(Base):
    __tablename__ = "planning_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(String)
    original_plan = Column(Text)
    modifications = Column(Text)
    satisfaction_rating = Column(Integer)
    created_at = Column(DateTime, server_default=func.now())
