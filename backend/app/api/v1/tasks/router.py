from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.middleware.dependencies import get_current_active_user, get_db
from app.models.task_tracking import TaskTracking
from app.models.user import User

router = APIRouter()


@router.get("/{task_id}")
async def get_task_status(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """consultar el estado de una tarea asincrona del usuario autenticado."""
    try:
        from celery.result import AsyncResult
        from app.core.celery_app import celery_app
    except ImportError as e:
        raise HTTPException(
            status_code=503,
            detail="Celery no está instalado en el intérprete que ejecuta la API. "
            "Usa: python -m uvicorn main:app --reload (con el mismo venv que pip).",
        ) from e

    tracker = db.query(TaskTracking).filter(TaskTracking.celery_task_id == task_id).first()
    if tracker is not None and tracker.user_id is not None and tracker.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="task does not belong to the current user")

    result = AsyncResult(task_id, app=celery_app)
    response = {
        "task_id": task_id,
        "status": tracker.status if tracker is not None else result.status,
        "result": None,
    }
    # Only expose payloads when ownership is explicitly recorded. Older or
    # untracked tasks still expose status so polling remains useful.
    can_return_payload = tracker is not None and tracker.user_id == current_user.id
    if can_return_payload and tracker.result is not None:
        response["result"] = tracker.result
    elif can_return_payload and result.ready():
        response["result"] = result.result
    elif can_return_payload and tracker is not None and tracker.error_message:
        response["error"] = tracker.error_message
    elif result.failed() and can_return_payload:
        response["error"] = str(result.result)
    return response
