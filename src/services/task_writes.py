"""Coordinate task writes and their activity entries."""

from contextlib import contextmanager

from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from ..models import Task, TaskPriority, TaskStatus
from ..schemas import TaskCreate, TaskUpdate
from .activity_logger import ActivityLogger


@contextmanager
def _task_transaction(db: Session):
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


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
    with _task_transaction(db):
        db.add(task)
        db.flush()
        ActivityLogger.log_task_created(
            db=db,
            user_id=owner_id,
            task_id=task.id,
            task_title=task.title,
            commit=False,
        )

    db.refresh(task)
    return task


def update_task_with_activity(db: Session, task: Task, payload: TaskUpdate) -> Task:
    """Persist task edits and their activity entry together."""
    updates = payload.model_dump(exclude_unset=True)
    with _task_transaction(db):
        changes = {}
        for field, value in updates.items():
            old_value = getattr(task, field)
            setattr(task, field, value)
            if old_value != value:
                changes[field] = {"old": old_value, "new": value}

        if changes:
            ActivityLogger.log_task_updated(
                db=db,
                user_id=task.owner_id,
                task_id=task.id,
                task_title=task.title,
                changes=jsonable_encoder(changes),
                commit=False,
            )

    db.refresh(task)
    return task


def unarchive_task_with_activity(db: Session, task: Task) -> Task:
    """Persist unarchiving and its activity entry together."""
    with _task_transaction(db):
        task.is_archived = False
        ActivityLogger.log_task_unarchived(
            db=db,
            user_id=task.owner_id,
            task_id=task.id,
            task_title=task.title,
            commit=False,
        )

    db.refresh(task)
    return task
