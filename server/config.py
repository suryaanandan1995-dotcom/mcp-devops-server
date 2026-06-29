"""Runtime configuration for the MCP DevOps Server.

Configuration is read from environment variables so the server behaves
identically whether launched by Claude Desktop, an IDE, or a custom agent.
Everything is read-only by default; write actions are explicitly opt-in.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _env_bool(name: str, default: bool = False) -> bool:
    """Parse a boolean environment variable in a forgiving way."""
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Immutable view of the server's runtime settings."""

    # When False (the default), any tool that would mutate cluster/cloud
    # state must refuse to run. This is the core safety gate.
    allow_write: bool = False

    # Default namespace used when a tool call omits one.
    default_namespace: str = "default"

    # Maximum number of log lines a single get_pod_logs call may return.
    max_log_tail: int = 2000

    # Path to a kubeconfig file. If empty we fall back to the in-cluster
    # service account first, then the default kubeconfig discovery.
    kubeconfig: str | None = None

    @classmethod
    def from_env(cls) -> "Settings":
        """Build a Settings instance from the current environment."""
        return cls(
            allow_write=_env_bool("MCP_ALLOW_WRITE", default=False),
            default_namespace=os.getenv("MCP_DEFAULT_NAMESPACE", "default"),
            max_log_tail=int(os.getenv("MCP_MAX_LOG_TAIL", "2000")),
            kubeconfig=os.getenv("KUBECONFIG") or None,
        )


# A module-level singleton most code can import directly.
settings = Settings.from_env()
