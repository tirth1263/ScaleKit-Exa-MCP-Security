"""FastAPI application that hosts the website and protected MCP transport."""

from __future__ import annotations

import contextlib
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from . import __version__
from .auth import AuthMiddleware
from .config import settings
from .server import mcp

ROOT_DIR = Path(__file__).resolve().parents[2]
WEB_DIR = ROOT_DIR / "web"
if not WEB_DIR.exists():
    WEB_DIR = Path(__file__).resolve().parent / "web"


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.extend(
                    [
                        (b"x-content-type-options", b"nosniff"),
                        (b"x-frame-options", b"DENY"),
                        (b"referrer-policy", b"strict-origin-when-cross-origin"),
                        (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                        (
                            b"content-security-policy",
                            b"default-src 'self'; style-src 'self'; script-src 'self'; "
                            b"img-src 'self' data:; connect-src 'self'",
                        ),
                    ]
                )
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="ScaleKit Exa MCP Security",
    version=__version__,
    description="An OAuth-protected Exa Search MCP server.",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(AuthMiddleware, settings=settings)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.allowed_hosts))
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["authorization", "content-type", "mcp-protocol-version", "mcp-session-id"],
        expose_headers=["mcp-session-id", "www-authenticate"],
    )

app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")


@app.get("/", include_in_schema=False)
async def home() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/service", tags=["Service"])
async def service_info() -> dict:
    return {
        "name": "ScaleKit Exa MCP Security",
        "version": __version__,
        "transport": "streamable-http",
        "mcp_endpoint": "/exa",
        "oauth_metadata": "/.well-known/oauth-protected-resource/exa",
        "tools": ["exa_search", "exa_get_contents", "exa_find_similar"],
    }


@app.get("/health", tags=["Service"])
async def health() -> dict:
    return {
        "status": "ok",
        "version": __version__,
        "oauth_configured": settings.auth_configured,
        "exa_configured": settings.exa_configured,
        "insecure_dev_mode": settings.allow_insecure_dev,
    }


@app.get("/.well-known/oauth-protected-resource", include_in_schema=False)
@app.get("/.well-known/oauth-protected-resource/mcp", include_in_schema=False)
@app.get("/.well-known/oauth-protected-resource/exa", include_in_schema=False)
async def oauth_protected_resource_metadata() -> JSONResponse:
    try:
        metadata = settings.protected_resource_metadata()
    except (ValueError, TypeError):
        return JSONResponse(
            status_code=503,
            content={
                "error": "server_not_configured",
                "error_description": "OAuth protected resource metadata is unavailable",
            },
        )
    return JSONResponse(metadata, headers={"Cache-Control": "public, max-age=300"})


@app.get("/robots.txt", include_in_schema=False)
async def robots() -> PlainTextResponse:
    return PlainTextResponse("User-agent: *\nAllow: /\nDisallow: /exa\n")


app.mount("/exa", mcp.streamable_http_app())


def run() -> None:
    uvicorn.run(
        "scalekit_exa_mcp.main:app",
        host="0.0.0.0",
        port=settings.port,
        proxy_headers=True,
    )


if __name__ == "__main__":
    run()
