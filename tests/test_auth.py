from __future__ import annotations

import httpx
import pytest

from scalekit_exa_mcp.auth import AuthMiddleware
from scalekit_exa_mcp.config import Settings


async def downstream(scope, receive, send) -> None:
    await send(
        {
            "type": "http.response.start",
            "status": 204,
            "headers": [(b"x-downstream", b"reached")],
        }
    )
    await send({"type": "http.response.body", "body": b""})


def configured_settings() -> Settings:
    return Settings(
        scalekit_environment_url="https://example.scalekit.com",
        scalekit_client_id="client-id",
        scalekit_client_secret="client-secret",
        expected_audience="https://mcp.example.com/exa",
        public_base_url="https://mcp.example.com",
        required_scope="exa:read",
    )


class AcceptingScaleKit:
    def validate_access_token(self, token, *, options):
        assert token == "good-token"
        assert options.audience == ["https://mcp.example.com/exa"]
        assert options.required_scopes == ["exa:read"]
        return True


class RejectingScaleKit:
    def validate_access_token(self, token, *, options):
        raise ValueError("invalid")


@pytest.mark.asyncio
async def test_public_endpoint_bypasses_authentication() -> None:
    middleware = AuthMiddleware(
        downstream, configured_settings(), client_factory=lambda *_: AcceptingScaleKit()
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=middleware), base_url="https://mcp.example.com"
    ) as client:
        response = await client.get("/health")
    assert response.status_code == 204


@pytest.mark.asyncio
async def test_mcp_endpoint_requires_bearer_token() -> None:
    middleware = AuthMiddleware(
        downstream, configured_settings(), client_factory=lambda *_: AcceptingScaleKit()
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=middleware), base_url="https://mcp.example.com"
    ) as client:
        response = await client.post("/exa")
    assert response.status_code == 401
    assert response.json()["error"] == "invalid_request"
    assert "resource_metadata=" in response.headers["www-authenticate"]


@pytest.mark.asyncio
async def test_valid_token_reaches_mcp_transport() -> None:
    middleware = AuthMiddleware(
        downstream, configured_settings(), client_factory=lambda *_: AcceptingScaleKit()
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=middleware), base_url="https://mcp.example.com"
    ) as client:
        response = await client.post("/exa/", headers={"Authorization": "Bearer good-token"})
    assert response.status_code == 204
    assert response.headers["x-downstream"] == "reached"


@pytest.mark.asyncio
async def test_rejected_token_returns_structured_error() -> None:
    middleware = AuthMiddleware(
        downstream, configured_settings(), client_factory=lambda *_: RejectingScaleKit()
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=middleware), base_url="https://mcp.example.com"
    ) as client:
        response = await client.post("/exa", headers={"Authorization": "Bearer bad-token"})
    assert response.status_code == 401
    assert response.json()["error"] == "invalid_token"
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.asyncio
async def test_missing_server_configuration_fails_closed() -> None:
    middleware = AuthMiddleware(downstream, Settings())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=middleware), base_url="http://test"
    ) as client:
        response = await client.post("/exa", headers={"Authorization": "Bearer anything"})
    assert response.status_code == 503
    assert response.json()["error"] == "server_not_configured"
