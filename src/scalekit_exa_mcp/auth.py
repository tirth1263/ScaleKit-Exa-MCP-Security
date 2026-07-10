"""Pure ASGI OAuth bearer-token middleware for the MCP endpoint."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import Any

from scalekit import ScalekitClient
from scalekit.common.scalekit import TokenValidationOptions
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .config import Settings

logger = logging.getLogger(__name__)


class AuthMiddleware:
    """Protect `/exa` while leaving health, docs, and discovery public."""

    def __init__(
        self,
        app: ASGIApp,
        settings: Settings,
        client_factory: Callable[[str, str, str], Any] = ScalekitClient,
    ) -> None:
        self.app = app
        self.settings = settings
        self.client = (
            client_factory(
                settings.scalekit_environment_url,
                settings.scalekit_client_id,
                settings.scalekit_client_secret,
            )
            if settings.auth_configured
            else None
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self._is_protected(scope.get("path", "")):
            await self.app(scope, receive, send)
            return

        if self.settings.allow_insecure_dev:
            await self.app(scope, receive, send)
            return

        if self.client is None:
            await self._json_response(
                send,
                503,
                {
                    "error": "server_not_configured",
                    "error_description": "OAuth protection is not configured",
                },
            )
            return

        authorization = self._header(scope, b"authorization")
        token = self._bearer_token(authorization)
        if token is None:
            await self._json_response(
                send,
                401,
                {
                    "error": "invalid_request",
                    "error_description": "A Bearer access token is required",
                },
                authenticate=True,
            )
            return

        options = TokenValidationOptions(
            issuer=self.settings.scalekit_environment_url,
            audience=[self.settings.expected_audience],
            required_scopes=[self.settings.required_scope],
        )
        try:
            valid = self.client.validate_access_token(token, options=options)
            if valid is False:
                raise ValueError("Token rejected")
        except Exception:
            logger.info("ScaleKit rejected an MCP access token")
            await self._json_response(
                send,
                401,
                {
                    "error": "invalid_token",
                    "error_description": "The access token is invalid or insufficient",
                },
                authenticate=True,
            )
            return

        await self.app(scope, receive, send)

    @staticmethod
    def _is_protected(path: str) -> bool:
        normalized = path.rstrip("/") or "/"
        return normalized == "/exa" or normalized.startswith("/exa/")

    @staticmethod
    def _header(scope: Scope, name: bytes) -> str | None:
        for key, value in scope.get("headers", []):
            if key.lower() == name:
                return value.decode("latin-1")
        return None

    @staticmethod
    def _bearer_token(value: str | None) -> str | None:
        if not value:
            return None
        parts = value.strip().split()
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
            return None
        return parts[1]

    async def _json_response(
        self,
        send: Send,
        status: int,
        body: dict[str, Any],
        *,
        authenticate: bool = False,
    ) -> None:
        content = json.dumps(body, separators=(",", ":")).encode()
        headers: list[tuple[bytes, bytes]] = [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(content)).encode()),
            (b"cache-control", b"no-store"),
        ]
        if authenticate:
            value = (
                'Bearer realm="ScaleKit Exa MCP", '
                f'resource_metadata="{self.settings.resource_metadata_url}"'
            )
            headers.append((b"www-authenticate", value.encode("latin-1")))
        await send({"type": "http.response.start", "status": status, "headers": headers})
        message: Message = {"type": "http.response.body", "body": content}
        await send(message)
