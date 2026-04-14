"""
ablation results router.

exposes the cached notebook-produced ablation study so the frontend and the
paper can read the same numbers the backend does. returns 503 when the
required artifacts are missing from disk.
"""
from fastapi import APIRouter, Depends, HTTPException, status

from app.middleware.dependencies import get_current_active_user
from app.models.user import User
from app.schemas.ablation import AblationResultsResponse
from app.services.ablation_service import AblationArtifactsMissing, AblationService


router = APIRouter()


@router.get("/results", response_model=AblationResultsResponse)
def get_ablation_results(
    current_user: User = Depends(get_current_active_user),
):
    """returns per-variant bootstrap stats + pairwise p-values from notebook 05."""
    service = AblationService()
    try:
        return service.results()
    except AblationArtifactsMissing as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "ablation artifacts not found on disk. run notebook 03 + 05 to "
                f"regenerate them. missing: {exc}"
            ),
        ) from exc
