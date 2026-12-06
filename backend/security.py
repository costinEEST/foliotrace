"""Keep the local server reachable only from Foliotrace's own pages.

Foliotrace listens on loopback and has no accounts, so several browser attacks
remain possible without these checks:

* DNS rebinding: a hostile domain resolves to 127.0.0.1, which makes the
  browser treat this server as part of that domain. The ``Host`` header
  still names the hostile domain, so only loopback host names are accepted.
* Cross-site requests: any website can send a form POST to
  ``http://127.0.0.1:8000``. That request carries a valid ``Host``, so
  state-changing requests must also come from the same origin.
* Clickjacking: any website can load the app in a hidden frame and trick
  a click on Delete. Those clicks are same-origin, so every response also
  forbids framing.
"""

import ipaddress
import json
import os
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any
from urllib.parse import urlsplit

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
MEGABYTE = 1024 * 1024
DEFAULT_MAX_UPLOAD_MB = 512
# JSON requests (questions, saved answers) are small.
MAX_JSON_BYTES = MEGABYTE
# Multipart boundaries and part headers add a little to the PDF itself.
MULTIPART_OVERHEAD = 64 * 1024
# Added to every response. Foliotrace never frames its own pages, and
# uploaded PDFs must never be sniffed as another type.
SECURITY_HEADERS = (
    (b"x-frame-options", b"DENY"),
    (b"content-security-policy", b"frame-ancestors 'none'"),
    (b"x-content-type-options", b"nosniff"),
)


def max_upload_mb() -> int:
    value = os.environ.get("FOLIOTRACE_MAX_UPLOAD_MB", "").strip()
    try:
        megabytes = int(value) if value else DEFAULT_MAX_UPLOAD_MB
    except ValueError as error:
        raise ValueError("FOLIOTRACE_MAX_UPLOAD_MB must be a whole number.") from error
    if megabytes < 1:
        raise ValueError("FOLIOTRACE_MAX_UPLOAD_MB must be at least 1.")
    return megabytes


def extra_hosts() -> frozenset[str]:
    names = os.environ.get("FOLIOTRACE_ALLOWED_HOSTS", "")
    return frozenset(name.strip().lower() for name in names.split(",") if name.strip())


def host_name(authority: str) -> str | None:
    """Return the lowercase host from a ``Host`` value such as ``[::1]:8000``."""
    if any(char in authority for char in "/\\?#@,") or any(
        char.isspace() or not char.isprintable() for char in authority
    ):
        return None
    try:
        parsed = urlsplit(f"//{authority}")
        name = parsed.hostname
        _ = parsed.port  # Rejects malformed ports such as "host:abc".
    except ValueError:
        return None
    return name.lower() if name else None


def is_loopback(name: str) -> bool:
    if name == "localhost" or name.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(name).is_loopback
    except ValueError:
        return False


def same_origin(headers: dict[str, str], host: str, scheme: str) -> bool:
    origin = headers.get("origin")
    if origin is None:
        # Browsers send Origin on every cross-site POST, PUT, PATCH and
        # DELETE. Without it, the request comes from a tool such as curl,
        # unless Fetch Metadata says a browser sent it from another site.
        return headers.get("sec-fetch-site", "same-origin") in {"same-origin", "none"}
    # "null" comes from sandboxed frames and local files.
    return (
        scheme in {"http", "https"} and origin.lower() == f"{scheme}://{host.lower()}"
    )


class LocalOnlyMiddleware:
    def __init__(self, app: ASGIApp, *, allowed_hosts: frozenset[str] = frozenset()):
        self.app = app
        self.allowed_hosts = allowed_hosts

    async def __call__(self, scope: Scope, receive: Receive, reply: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, reply)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                # Preserve existing CSP policies. Browsers enforce each policy.
                headers = [
                    (name, value)
                    for name, value in message.get("headers", [])
                    if name.lower()
                    not in {b"x-frame-options", b"x-content-type-options"}
                ]
                message["headers"] = [*headers, *SECURITY_HEADERS]
            await reply(message)

        send = send_with_headers
        headers = {}
        for key, value in scope["headers"]:
            header = key.decode("latin-1").lower()
            if header in {"host", "origin"} and header in headers:
                status = 400 if header == "host" else 403
                await respond(
                    send, status, f"Multiple {header} headers are not allowed."
                )
                return
            headers[header] = value.decode("latin-1")
        host = headers.get("host", "")
        name = host_name(host)
        if name is None or not (is_loopback(name) or name in self.allowed_hosts):
            await respond(send, 400, "This server only accepts local requests.")
            return
        if scope["method"] not in SAFE_METHODS and not same_origin(
            headers, host, scope.get("scheme", "http")
        ):
            await respond(send, 403, "Requests from other websites are not allowed.")
            return
        await self.app(scope, receive, send)


async def respond(send: Send, status: int, detail: str) -> None:
    body = json.dumps({"detail": detail}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})
