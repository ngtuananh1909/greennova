"""Tests for Ask AI SSE endpoint & mock adapter and Live Transcript WebSocket."""

import asyncio
import json

from fastapi.testclient import TestClient
from starlette.routing import WebSocketRoute

from app.ai.mock_adapters import MockAskAIAdapter
from app.main import create_app
from app.routers.v1.hopro.ask_ai import format_sse_data
from app.routers.ws.live_transcript import WS_CLOSE_UNAUTHORIZED


def test_mock_ask_ai_streams_grounded_citations() -> None:
    adapter = MockAskAIAdapter()

    async def _collect() -> list[tuple[str, list[dict[str, object]]]]:
        chunks = []
        async for chunk in adapter.stream_answer(
            meeting_title="Họp kỹ thuật",
            question="Ngân sách bao nhiêu?",
            segments=[
                {
                    "id": "seg-1",
                    "start_ms": 12500,
                    "speaker_name": "Nguyễn Văn A",
                    "final_text": "Ngân sách quý 3 là 250 triệu đồng.",
                }
            ],
            conclusions=[{"content": "Duyệt ngân sách 250 triệu đồng"}],
        ):
            chunks.append(
                (
                    chunk.delta,
                    [
                        {"timestamp": c.timestamp, "segment_id": c.segment_id}
                        for c in chunk.citations
                    ],
                )
            )
        return chunks

    collected = asyncio.run(_collect())
    assert len(collected) >= 1
    full_text = "".join(delta for delta, _ in collected)
    assert "250 triệu đồng" in full_text
    assert collected[0][1][0]["timestamp"] == "[00:12]"

    sse_line = format_sse_data({"delta": "ok", "citations": []})
    assert sse_line.startswith("data: ")
    assert sse_line.endswith("\n\n")
    assert json.loads(sse_line[len("data: ") :].strip()) == {"delta": "ok", "citations": []}


def test_ws_route_registered_and_rejects_unauthenticated(client: TestClient) -> None:
    app = create_app()
    ws_paths = {r.path for r in app.routes if isinstance(r, WebSocketRoute)}
    assert "/ws/hopro/meetings/{meeting_id}/live/" in ws_paths

    # Unauthenticated WS connection must close with 4403
    ws_url = "/ws/hopro/meetings/00000000-0000-0000-0000-000000000001/live/"
    try:
        with client.websocket_connect(ws_url) as ws:
            ws.receive_text()
            raise AssertionError("Expected unauthorized websocket connection to close.")
    except Exception as exc:  # WebSocketDisconnect raised with close code 4403
        code = getattr(exc, "code", None)
        assert code == WS_CLOSE_UNAUTHORIZED
