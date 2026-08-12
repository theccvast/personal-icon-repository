"""同步状态推送 API（PRD 13.4）。

`GET /api/sync/status` 保留：返回当前所有运行/排队/刚终态任务。
`GET /api/sync/stream`：SSE 推送——连接建立/重连时先补发一次当前状态
快照，之后仅在任务阶段或排队状态“变化”时推送一条事件，不周期上报；
无事件时以注释行心跳保活。
"""

import json
import queue

from flask import Response, jsonify, stream_with_context

from . import api_bp, current_manager

HEARTBEAT_SECONDS = 15


def _sse(payload: dict) -> str:
    return "event: phase\ndata: " + json.dumps(payload, ensure_ascii=False) + "\n\n"


@api_bp.get("/sync/status")
def sync_status():
    return jsonify(current_manager().status())


@api_bp.get("/sync/stream")
def sync_stream():
    """SSE：快照 + 阶段变化事件（PRD 13.4）。"""
    manager = current_manager()
    subscriber = manager.subscribe()

    def generate():
        try:
            for item in manager.status():
                yield _sse(item)
            while True:
                try:
                    payload = subscriber.get(timeout=HEARTBEAT_SECONDS)
                except queue.Empty:
                    yield ": ping\n\n"
                    continue
                yield _sse(payload)
        finally:
            manager.unsubscribe(subscriber)

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no",
        },
    )
