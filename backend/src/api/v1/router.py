"""
Root API v1 router.

Aggregates every bounded-context router under the versioned `/api/v1` prefix.
As each bounded context (auth, images, batch, workspaces, billing, developer,
admin) is implemented in later phases, its router is included here. Keeping
this file as the single aggregation point means `main.py` never needs to
change as new feature modules are added.
"""

from fastapi import APIRouter

from src.api.v1.ai.router import router as ai_router
from src.api.v1.auth.router import router as auth_router
from src.api.v1.health import router as health_router
from src.api.v1.images.router import router as images_router

api_router = APIRouter()

api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(ai_router)
api_router.include_router(images_router)

# Reserved for subsequent phases (each module already exists as an empty,
# import-ready package per the System Architecture Blueprint's folder
# structure — see src/api/v1/{batch,workspaces,billing,developer,admin}):
#
# from src.api.v1.batch.router import router as batch_router
# from src.api.v1.workspaces.router import router as workspaces_router
# from src.api.v1.billing.router import router as billing_router
# from src.api.v1.developer.router import router as developer_router
# from src.api.v1.admin.router import router as admin_router
#
# api_router.include_router(batch_router)
# api_router.include_router(workspaces_router)
# api_router.include_router(billing_router)
# api_router.include_router(developer_router)
# api_router.include_router(admin_router)
