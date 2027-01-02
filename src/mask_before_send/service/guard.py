"""Keeps everything out that isn't this tool's own page or a program that was given the token."""

import logging
import secrets

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

log = logging.getLogger("mask_before_send")

HEADERS = {
    b"cache-control": b"no-store",
    b"x-content-type-options": b"nosniff",
    b"referrer-policy": b"no-referrer",
    b"cross-origin-resource-policy": b"same-origin",
    b"x-frame-options": b"DENY",
    # Nothing from elsewhere, and nowhere else to send anything to.
    b"content-security-policy": b"default-src 'none'; script-src 'self'; style-src 'self'; "
    b"img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; "
    b"frame-ancestors 'none'",
}


def refusal(status: int, error: str, message: str) -> JSONResponse:
    return JSONResponse({"error": error, "message": message}, status)


class Guard:
    def __init__(self, app: ASGIApp, token: str, port: int, most_bytes: int):
        self._app = app
        self._token = f"Bearer {token}".encode()
        # A website can point its own name at 127.0.0.1, so the name asked for is checked too.
        self._hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        self._origins = {f"http://{host}" for host in self._hosts}
        self._most_bytes = most_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            return await self._app(scope, receive, send)
        if scope["type"] != "http":
            return  # no websockets here

        started = False

        async def send_guarded(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                message["headers"] = [*message.get("headers", []), *HEADERS.items()]
            await send(message)

        refused = self._refuse(scope)
        if refused:
            return await refused(scope, receive, send_guarded)

        # Read here, because FastAPI would turn a refusal while it reads into its own message.
        body: bytes | None = b""
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body += message.get("body", b"")
            if len(body) > self._most_bytes:
                return await self._too_large()(scope, receive, send_guarded)
            if not message.get("more_body"):
                break

        async def receive_read() -> Message:
            nonlocal body
            if body is None:
                return await receive()
            read, body = body, None
            return {"type": "http.request", "body": read, "more_body": False}

        try:
            await self._app(scope, receive_read, send_guarded)
        except Exception as error:
            # Only the kind of error: the message or the traceback could quote the text.
            log.error("failed with %s", type(error).__name__)
            if not started:
                await refusal(500, "failed", "Something went wrong. Nothing was sent anywhere.")(
                    scope, receive, send_guarded
                )

    def _refuse(self, scope: Scope) -> JSONResponse | None:
        headers = Headers(scope=scope)
        if headers.getlist("host") not in [[host] for host in self._hosts]:
            return refusal(403, "wrong_host", "Open this on the computer it runs on.")
        if any(origin not in self._origins for origin in headers.getlist("origin")):
            return refusal(403, "wrong_origin", "Another website can't use this.")
        # The page has no secrets in it. It gets the token from the part of the address after the #.
        if scope["method"] in ("GET", "HEAD"):
            return None
        given = headers.get("authorization", "").encode("latin-1")
        if not secrets.compare_digest(given, self._token):
            return refusal(401, "wrong_token", "Use the address shown when the service started.")
        length = headers.get("content-length", "0")
        if not length.isdecimal() or int(length[:20]) > self._most_bytes:
            return self._too_large()
        return None

    def _too_large(self) -> JSONResponse:
        return refusal(413, "too_large", "That is too much text for one go.")
