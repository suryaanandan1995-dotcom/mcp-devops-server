"""Helm release listing by shelling out to the ``helm`` CLI.

The Helm Go SDK is not exposed to Python, so we invoke ``helm list -o json``
via :mod:`subprocess`. The call is read-only, time-boxed, and never uses a
shell, so untrusted input cannot be interpolated into a command string.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

# Conservative timeout so a stuck CLI never hangs the MCP server.
_HELM_TIMEOUT_SECONDS = 30


def list_helm_releases(namespace: str | None = None, all_namespaces: bool = False) -> dict[str, Any]:
    """List Helm releases via ``helm list -o json``.

    Args:
        namespace: Limit to a single namespace.
        all_namespaces: If True, list releases across all namespaces.
    """
    if shutil.which("helm") is None:
        return {"ok": False, "error": "helm CLI not found on PATH."}

    # Build an argument list (never a shell string) to avoid injection.
    cmd: list[str] = ["helm", "list", "-o", "json"]
    if all_namespaces:
        cmd.append("--all-namespaces")
    elif namespace:
        cmd.extend(["--namespace", namespace])

    try:
        proc = subprocess.run(  # noqa: S603 - args list, no shell, fixed binary
            cmd,
            capture_output=True,
            text=True,
            timeout=_HELM_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"helm list timed out after {_HELM_TIMEOUT_SECONDS}s."}
    except Exception as exc:  # noqa: BLE001 - surface execution failures
        return {"ok": False, "error": f"Failed to run helm: {exc}"}

    if proc.returncode != 0:
        return {"ok": False, "error": (proc.stderr or "helm exited non-zero").strip()}

    try:
        releases = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError as exc:
        return {"ok": False, "error": f"Could not parse helm output: {exc}"}

    normalized = [
        {
            "name": r.get("name"),
            "namespace": r.get("namespace"),
            "revision": r.get("revision"),
            "status": r.get("status"),
            "chart": r.get("chart"),
            "app_version": r.get("app_version"),
            "updated": r.get("updated"),
        }
        for r in releases
    ]
    return {"ok": True, "count": len(normalized), "releases": normalized}
