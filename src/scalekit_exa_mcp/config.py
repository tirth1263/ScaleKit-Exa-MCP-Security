"""Environment-backed application settings."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

from dotenv import load_dotenv

load_dotenv()


def _first_env(*names: str, default: str = "") -> str:
    for name in names:
        value = os.getenv(name)
        if value is not None and value.strip():
            return value.strip()
    return default


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_list(name: str) -> tuple[str, ...]:
    raw = os.getenv(name, "")
    return tuple(item.strip() for item in raw.split(",") if item.strip())


@dataclass(frozen=True, slots=True)
class Settings:
    """Runtime configuration with aliases for the tutorial and current SDK docs."""

    exa_api_key: str = _first_env("EXA_API_KEY")
    scalekit_environment_url: str = _first_env("SCALEKIT_ENVIRONMENT_URL", "SK_ENV_URL")
    scalekit_client_id: str = _first_env("SCALEKIT_CLIENT_ID", "SK_CLIENT_ID")
    scalekit_client_secret: str = _first_env("SCALEKIT_CLIENT_SECRET", "SK_CLIENT_SECRET")
    scalekit_resource_id: str = _first_env("SCALEKIT_RESOURCE_ID", "MCP_SERVER_ID")
    expected_audience: str = _first_env("SCALEKIT_AUDIENCE_NAME", "EXPECTED_AUDIENCE")
    metadata_json: str = _first_env("METADATA_JSON_RESPONSE", "PROTECTED_RESOURCE_METADATA")
    explicit_metadata_url: str = _first_env("SCALEKIT_RESOURCE_METADATA_URL")
    public_base_url: str = _first_env("PUBLIC_BASE_URL", default="http://localhost:8000").rstrip(
        "/"
    )
    required_scope: str = _first_env("SCALEKIT_REQUIRED_SCOPE", default="exa:read")
    cors_origins: tuple[str, ...] = _env_list("CORS_ORIGINS")
    allowed_hosts: tuple[str, ...] = _env_list("ALLOWED_HOSTS") or ("*",)
    allow_insecure_dev: bool = _env_bool("ALLOW_INSECURE_DEV", False)
    port: int = int(os.getenv("PORT", "8000"))
    exa_timeout_seconds: float = float(os.getenv("EXA_TIMEOUT_SECONDS", "30"))

    @property
    def auth_configured(self) -> bool:
        return all(
            (
                self.scalekit_environment_url,
                self.scalekit_client_id,
                self.scalekit_client_secret,
                self.expected_audience,
            )
        )

    @property
    def exa_configured(self) -> bool:
        return bool(self.exa_api_key)

    @property
    def resource_metadata_url(self) -> str:
        if self.explicit_metadata_url:
            return self.explicit_metadata_url
        return f"{self.public_base_url}/.well-known/oauth-protected-resource/exa"

    def protected_resource_metadata(self) -> dict[str, Any]:
        """Return RFC 9728 metadata from ScaleKit or construct it from settings."""
        if self.metadata_json:
            value = json.loads(self.metadata_json)
            if not isinstance(value, dict):
                raise ValueError("Protected resource metadata must be a JSON object")
            return value

        if not (
            self.scalekit_environment_url and self.scalekit_resource_id and self.expected_audience
        ):
            raise ValueError("ScaleKit protected resource metadata is not configured")

        authorization_server = (
            f"{self.scalekit_environment_url.rstrip('/')}/resources/{self.scalekit_resource_id}"
        )
        return {
            "resource": self.expected_audience,
            "authorization_servers": [authorization_server],
            "bearer_methods_supported": ["header"],
            "scopes_supported": [self.required_scope],
            "resource_documentation": f"{self.public_base_url}/#api",
        }


settings = Settings()
