"""
app/api/router.py
──────────────────
Central API router — mounts all sub-routers under /api/v1.
"""

from fastapi import APIRouter

from app.api.routes.case_routes import router as case_router
from app.api.routes.review_routes import router as review_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(case_router)
api_router.include_router(review_router)
