from fastapi import APIRouter

from lectoria.api.assessments import router as assessments_router
from lectoria.domain.schemas import HealthResponse

router = APIRouter(prefix="/api/v1")
router.include_router(assessments_router)


@router.get("/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    return HealthResponse(status="ok")

