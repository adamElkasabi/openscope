"""Serve HEAD requests from the GET handler, which FastAPI routes do not register."""

from __future__ import annotations

from starlette.types import ASGIApp, Message, Receive, Scope, Send


class HeadToGetMiddleware:
    """Answer HEAD with the GET status and headers and no response body.

    The scope method is rewritten before routing, so authentication, readiness
    gates and error mapping behave exactly as they do for GET. Only the body
    messages are dropped; the start message keeps its status, headers and
    content length, which is what RFC 9110 requires of a HEAD response. This
    keeps uptime probes and CDN health checks that use HEAD from seeing 405.
    """

    def __init__(self, app: ASGIApp) -> None:
        """Wrap the downstream application without changing its behavior."""
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Dispatch a HEAD request as GET and replace the body with an empty one."""
        if scope["type"] != "http" or scope["method"] != "HEAD":
            await self.app(scope, receive, send)
            return

        async def send_without_body(message: Message) -> None:
            if message["type"] != "http.response.body":
                await send(message)
                return
            if message.get("more_body", False):
                return
            await send({"type": "http.response.body", "body": b"", "more_body": False})

        await self.app({**scope, "method": "GET"}, receive, send_without_body)
