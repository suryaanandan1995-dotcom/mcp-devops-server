"""MCP DevOps Server entrypoint.

Builds a :class:`FastMCP` server, registers every DevOps tool with the
``@mcp.tool()`` decorator, and runs over stdio by default so it can be launched
directly by Claude Desktop, IDEs, or any custom MCP client.

Run it with::

    python -m server.main            # stdio transport (default)

Write actions are gated behind the ``MCP_ALLOW_WRITE`` environment variable;
the tools shipped here are all read-only, and the gate is enforced centrally so
future write tools fail closed.
"""

from __future__ import annotations

import logging
from typing import Any

from mcp.server.fastmcp import FastMCP

from server.config import settings
from tools.cloud_cost import cloud_cost_summary as _cloud_cost_summary
from tools.deployments import describe_deployment as _describe_deployment
from tools.deployments import list_deployments as _list_deployments
from tools.helm import list_helm_releases as _list_helm_releases
from tools.nodes import node_capacity as _node_capacity
from tools.pods import get_pod_logs as _get_pod_logs
from tools.pods import list_pods as _list_pods
from tools.pods import pod_health as _pod_health

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mcp-devops-server")

# The server name is shown to MCP clients in their tool/server listings.
mcp = FastMCP("mcp-devops-server")


class WriteNotAllowedError(RuntimeError):
    """Raised when a write tool is invoked while MCP_ALLOW_WRITE is false."""


def require_write_enabled(action: str) -> None:
    """Fail closed unless writes are explicitly enabled via env flag.

    Reserved for future mutating tools. Centralizing the gate guarantees new
    write actions cannot accidentally ship unguarded.
    """
    if not settings.allow_write:
        raise WriteNotAllowedError(
            f"Refusing '{action}': writes are disabled. Set MCP_ALLOW_WRITE=true to enable."
        )


# --------------------------------------------------------------------------- #
# Read-only tools. Each delegates to a pure function in the ``tools`` package
# so the implementations stay easy to unit test without MCP machinery.
# --------------------------------------------------------------------------- #


@mcp.tool()
def list_pods(namespace: str | None = None) -> dict[str, Any]:
    """List pods in a namespace with phase, node, and restart counts."""
    return _list_pods(namespace)


@mcp.tool()
def pod_health(namespace: str | None = None) -> dict[str, Any]:
    """Summarize unhealthy pods (CrashLoopBackOff, high restarts, not-ready)."""
    return _pod_health(namespace)


@mcp.tool()
def get_pod_logs(
    namespace: str, pod: str, tail: int = 100, container: str | None = None
) -> dict[str, Any]:
    """Fetch the most recent log lines for a pod (read-only)."""
    return _get_pod_logs(namespace=namespace, pod=pod, tail=tail, container=container)


@mcp.tool()
def list_deployments(namespace: str | None = None) -> dict[str, Any]:
    """List Deployments in a namespace with replica readiness."""
    return _list_deployments(namespace)


@mcp.tool()
def describe_deployment(namespace: str, name: str) -> dict[str, Any]:
    """Return detailed information about a single Deployment."""
    return _describe_deployment(namespace=namespace, name=name)


@mcp.tool()
def list_helm_releases(
    namespace: str | None = None, all_namespaces: bool = False
) -> dict[str, Any]:
    """List Helm releases via ``helm list -o json`` (read-only, sandboxed)."""
    return _list_helm_releases(namespace=namespace, all_namespaces=all_namespaces)


@mcp.tool()
def node_capacity() -> dict[str, Any]:
    """Report CPU/memory allocatable vs. summed pod requests per node."""
    return _node_capacity()


@mcp.tool()
def cloud_cost_summary(provider: str = "aws", period: str = "month-to-date") -> dict[str, Any]:
    """Return a STUBBED cloud cost summary (illustrative placeholder data)."""
    return _cloud_cost_summary(provider=provider, period=period)


def main() -> None:
    """Run the MCP server over stdio (the default MCP transport)."""
    logger.info(
        "Starting mcp-devops-server (write_enabled=%s, default_namespace=%s)",
        settings.allow_write,
        settings.default_namespace,
    )
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
