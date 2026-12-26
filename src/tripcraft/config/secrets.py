"""Secure secret management using Google Cloud Secret Manager with local env fallback."""

from __future__ import annotations

import os
from dataclasses import dataclass

try:
    from google.cloud import secretmanager
except ImportError:  # pragma: no cover - optional in offline unit test envs
    secretmanager = None  # type: ignore[assignment]


@dataclass(frozen=True)
class SecretConfig:
    """Resolved runtime configuration loaded from Secret Manager or environment."""

    gcp_project_id: str
    environment: str
    db_path: str


def get_secret(secret_id: str, project_id: str | None = None, version: str = "latest") -> str:
    """Fetch a secret from Google Cloud Secret Manager, falling back to env vars locally.

    Never hardcodes credentials in source control.
    """
    env_value = os.getenv(secret_id)
    if env_value:
        return env_value

    resolved_project = project_id or os.getenv("GCP_PROJECT_ID", "")
    if not resolved_project or secretmanager is None:
        raise RuntimeError(
            f"Secret '{secret_id}' not found in environment and Secret Manager is not configured. "
            "Set the environment variable locally or configure GCP_PROJECT_ID in production."
        )

    client = secretmanager.SecretManagerServiceClient()
    name = f"projects/{resolved_project}/secrets/{secret_id}/versions/{version}"
    response = client.access_secret_version(request={"name": name})
    return response.payload.data.decode("utf-8")


def load_runtime_config() -> SecretConfig:
    """Load non-secret runtime settings from environment variables."""
    return SecretConfig(
        gcp_project_id=os.getenv("GCP_PROJECT_ID", "synthetic-tripcraft-dev"),
        environment=os.getenv("ENVIRONMENT", "local"),
        db_path=os.getenv("TRIPCRAFT_DB_PATH", "tripcraft_memory.db"),
    )
