"""Aggregated HopRo v1 API router mounted under `/api/v1.0/hopro`."""

from fastapi import APIRouter

from app.routers.v1.hopro.admin_governance import router as admin_governance_router
from app.routers.v1.hopro.ask_ai import router as ask_ai_router
from app.routers.v1.hopro.auth import router as auth_router
from app.routers.v1.hopro.live_room import router as live_room_router
from app.routers.v1.hopro.meetings import router as meetings_router
from app.routers.v1.hopro.minutes import router as minutes_router
from app.routers.v1.hopro.post_meeting import router as post_meeting_router
from app.routers.v1.hopro.transcript import router as transcript_router
from app.routers.v1.hopro.voice import router as voice_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(voice_router)
router.include_router(meetings_router)
router.include_router(live_room_router)
router.include_router(transcript_router)
router.include_router(post_meeting_router)
router.include_router(minutes_router)
router.include_router(admin_governance_router)
router.include_router(ask_ai_router)
