"""Coordinate task creation and its activity entry."""

from sqlalchemy.orm import Session

from ..models import Task, TaskPriority, TaskStatus
from ..schemas import TaskCreate
from .activity_logger import ActivityLogger


def create_task_with_activity(db: Session, payload: TaskCreate, owner_id: int) -> Task:
    """Persist the task and activity entry in one transaction."""
    task = Task(
        title=payload.title,
        description=payload.description,
        category=payload.category,
        status=TaskStatus(payload.status) if payload.status else TaskStatus.todo,
        priority=payload.priority or TaskPriority.medium,
        due_date=payload.due_date,
        estimated_minutes=payload.estimated_minutes,
        actual_minutes=payload.actual_minutes,
        owner_id=owner_id,
    )
    try:
        db.add(task)
        db.flush()
        ActivityLogger.log_task_created(
            db=db,
            user_id=owner_id,
            task_id=task.id,
            task_title=task.title,
            commit=False,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(task)
    return task
