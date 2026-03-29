from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.get("/{task_id}")
async def get_task_status(task_id: str):
    """consultar el estado de cualquier tarea asincrona."""
    try:
        from celery.result import AsyncResult
        from app.core.celery_app import celery_app
    except ImportError as e:
        raise HTTPException(
            status_code=503,
            detail="Celery no está instalado en el intérprete que ejecuta la API. "
            "Usa: python -m uvicorn main:app --reload (con el mismo venv que pip).",
        ) from e

    result = AsyncResult(task_id, app=celery_app)
    response = {
        "task_id": task_id,
        "status": result.status,
        "result": None,
    }
    if result.ready():
        response["result"] = result.result
    elif result.failed():
        response["error"] = str(result.result)
    return response
