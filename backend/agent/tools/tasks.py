from typing import Optional
from sqlalchemy.orm import Session
from backend.db.models import Task
from backend.models.schemas import TaskCreate, TaskUpdate


async def manage_tasks(
    action: str,
    task: Optional[dict] = None,
    task_id: Optional[int] = None,
    db: Session = None,
) -> dict:
    if db is None:
        return {"error": "Database session not available."}

    if action == "list":
        tasks = db.query(Task).filter(Task.completed == False).all()  # noqa: E712
        return {
            "tasks": [
                {
                    "id": t.id,
                    "title": t.title,
                    "priority": t.priority,
                    "estimated_minutes": t.estimated_minutes,
                    "category": t.category,
                    "deadline": t.deadline,
                    "location": t.location,
                }
                for t in tasks
            ],
            "count": len(tasks),
        }

    elif action == "create":
        if not task or not task.get("title"):
            return {"error": "task.title is required for create."}
        new_task = Task(
            title=task["title"],
            priority=task.get("priority", "medium"),
            estimated_minutes=task.get("estimated_minutes"),
            category=task.get("category"),
            deadline=task.get("deadline"),
            location=task.get("location"),
        )
        db.add(new_task)
        db.commit()
        db.refresh(new_task)
        return {"success": True, "task_id": new_task.id, "title": new_task.title}

    elif action == "complete":
        if not task_id:
            return {"error": "task_id is required for complete."}
        t = db.query(Task).filter(Task.id == task_id).first()
        if not t:
            return {"error": f"Task {task_id} not found."}
        t.completed = True
        db.commit()
        return {"success": True, "completed_task": t.title}

    elif action == "delete":
        if not task_id:
            return {"error": "task_id is required for delete."}
        t = db.query(Task).filter(Task.id == task_id).first()
        if not t:
            return {"error": f"Task {task_id} not found."}
        db.delete(t)
        db.commit()
        return {"success": True, "deleted_task_id": task_id}

    elif action == "update":
        if not task_id:
            return {"error": "task_id is required for update."}
        t = db.query(Task).filter(Task.id == task_id).first()
        if not t:
            return {"error": f"Task {task_id} not found."}
        if task:
            for field in ["title", "priority", "estimated_minutes", "category", "deadline", "location"]:
                if field in task:
                    setattr(t, field, task[field])
        db.commit()
        db.refresh(t)
        return {"success": True, "updated_task_id": t.id, "title": t.title}

    else:
        return {"error": f"Unknown action: {action}. Valid: list, create, complete, delete, update"}
