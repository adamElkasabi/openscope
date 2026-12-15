"""Bound supplier multipart transport before Starlette parses or spools its body."""

from collections.abc import Callable

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class EvidenceBodyLimit:
    """Bound multipart bytes BEFORE Starlette parses/spools an untrusted body."""

    def __init__(self, app: ASGIApp, file_limit: Callable[[], int]) -> None:
        """Retain a live limit provider without consuming the request during construction."""
        self.app = app
        self.file_limit = file_limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Keep original path guard, bounded buffering, disconnect and replay behavior."""
        if (
            scope["type"] != "http"
            or scope.get("method") != "POST"
            or scope.get("path") != "/api/supplier-portal/evidence"
        ):
            await self.app(scope, receive, send)
            return
        chunks: list[bytes] = []
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > self.file_limit() + 65536:
                await JSONResponse(
                    {"detail": "Evidence upload exceeds 5 MiB plus multipart overhead"},
                    status_code=413,
                )(scope, receive, send)
                return
            chunks.append(chunk)
            if not message.get("more_body", False):
                break
        replayed = False

        async def replay() -> Message:
            """Replay the buffered request once, then delegate further receives unchanged."""
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": b"".join(chunks), "more_body": False}

        await self.app(scope, replay, send)
