"""WebSocket router package."""

from fastapi import APIRouter

from app.routers.ws.live_transcript import router as live_transcript_ws_router

router = APIRouter()
router.include_router(live_transcript_ws_router)
