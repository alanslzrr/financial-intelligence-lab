from __future__ import annotations

from datetime import datetime

from app.core.database.session import SessionLocal
from app.models.task_tracking import TaskTracking


def open_tracked_session(task_id: str, task_type: str, input_params: dict):
    db = SessionLocal()
    tracker = db.query(TaskTracking).filter(TaskTracking.celery_task_id == task_id).first()
    if tracker is None:
        tracker = TaskTracking(
            celery_task_id=task_id,
            task_type=task_type,
            status="started",
            input_params=input_params,
            started_at=datetime.utcnow(),
        )
        db.add(tracker)
    else:
        tracker.task_type = task_type
        tracker.status = "started"
        tracker.input_params = input_params
        tracker.started_at = datetime.utcnow()
        tracker.error_message = None
    db.commit()
    db.refresh(tracker)
    return db, tracker


def complete_tracked_session(db, tracker: TaskTracking, result: dict) -> None:
    tracker.status = "completed"
    tracker.result = result
    tracker.completed_at = datetime.utcnow()
    db.commit()
    db.close()


def fail_tracked_session(db, tracker: TaskTracking, error: Exception) -> None:
    tracker.status = "failed"
    tracker.error_message = str(error)
    tracker.completed_at = datetime.utcnow()
    db.commit()
    db.close()
