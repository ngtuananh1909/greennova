"""Aggregate router for ported Core Meet v1.0 endpoints."""

from fastapi import APIRouter

from app.routers.v1.core import auth, config, diagnostics, files, recordings, rooms, users

router = APIRouter()
router.include_router(config.router)
router.include_router(auth.router)
router.include_router(users.router)
router.include_router(rooms.router)
router.include_router(recordings.router)
router.include_router(files.router)
router.include_router(diagnostics.router)
