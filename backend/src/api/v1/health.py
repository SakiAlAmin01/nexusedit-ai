"""
Health and readiness endpoints.

`/health/live` answers "is the process running" for orchestrator liveness
probes. `/health/ready` additionally verifies downstream dependencies
(database, Redis) so Kubernetes only routes traffic to pods that can actually
serve requests. This is the first complete vertical slice through every
layer of the architecture (api -> infrastructure -> response envelope).
"""

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from src.infrastructure.db.session import check_database_connection
from src.infrastructure.queue.redis_client import check_redis_connection
from src.utilities.response_envelope import success_envelope

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live", summary="Liveness probe")
async def liveness() -> dict:
    """Returns 200 if the process is running and able to handle requests.

    This check performs no downstream I/O by design — it must remain fast
    and dependency-free so a struggling database never causes Kubernetes to
    kill and restart otherwise-healthy pods.

    Returns:
        A success envelope with status "alive".
    """
    return success_envelope({"status": "alive"})


@router.get("/ready", summary="Readiness probe")
async def readiness() -> JSONResponse:
    """Returns 200 only if all critical downstream dependencies are reachable.

    Checks PostgreSQL and Redis connectivity. Used by the orchestrator to
    decide whether to route traffic to this instance.

    Returns:
        A 200 success envelope if all dependencies are healthy, or a 503
        error envelope listing which dependency failed.
    """
    db_ok = await check_database_connection()
    redis_ok = await check_redis_connection()

    checks = {"database": db_ok, "redis": redis_ok}
    all_healthy = all(checks.values())

    if all_healthy:
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=success_envelope({"status": "ready", "checks": checks}),
        )

    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "success": False,
            "error": {
                "code": "DEPENDENCY_UNAVAILABLE",
                "message": "One or more dependencies are not reachable.",
                "details": {"checks": checks},
                "correlation_id": None,
            },
        },
    )
