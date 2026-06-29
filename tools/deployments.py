"""Deployment inspection tools: listing and describing Deployments."""

from __future__ import annotations

from typing import Any

from server.config import settings
from tools.k8s_client import KubeUnavailableError, get_apps_v1


def list_deployments(namespace: str | None = None) -> dict[str, Any]:
    """List Deployments in a namespace with replica readiness.

    Args:
        namespace: Target namespace. Defaults to the configured namespace.
    """
    ns = namespace or settings.default_namespace
    try:
        apps = get_apps_v1()
        resp = apps.list_namespaced_deployment(namespace=ns)
    except KubeUnavailableError as exc:
        return {"ok": False, "error": str(exc), "namespace": ns}

    deployments = []
    for dep in resp.items:
        status = dep.status
        spec = dep.spec
        deployments.append(
            {
                "name": dep.metadata.name,
                "desired": spec.replicas if spec else 0,
                "ready": getattr(status, "ready_replicas", None) or 0,
                "available": getattr(status, "available_replicas", None) or 0,
                "updated": getattr(status, "updated_replicas", None) or 0,
            }
        )
    return {"ok": True, "namespace": ns, "count": len(deployments), "deployments": deployments}


def describe_deployment(namespace: str, name: str) -> dict[str, Any]:
    """Return detailed information about a single Deployment.

    Args:
        namespace: Namespace containing the Deployment.
        name: Deployment name.
    """
    try:
        apps = get_apps_v1()
        dep = apps.read_namespaced_deployment(name=name, namespace=namespace)
    except KubeUnavailableError as exc:
        return {"ok": False, "error": str(exc), "namespace": namespace, "name": name}
    except Exception as exc:  # noqa: BLE001 - surface API errors to the agent
        return {
            "ok": False,
            "error": f"Failed to read deployment: {exc}",
            "namespace": namespace,
            "name": name,
        }

    spec = dep.spec
    status = dep.status
    containers = []
    if spec and spec.template and spec.template.spec:
        for c in spec.template.spec.containers or []:
            containers.append(
                {
                    "name": c.name,
                    "image": c.image,
                    "resources": {
                        "requests": (c.resources.requests if c.resources else None),
                        "limits": (c.resources.limits if c.resources else None),
                    },
                }
            )

    conditions = []
    if status and status.conditions:
        for cond in status.conditions:
            conditions.append(
                {"type": cond.type, "status": cond.status, "reason": cond.reason}
            )

    return {
        "ok": True,
        "namespace": namespace,
        "name": name,
        "strategy": spec.strategy.type if (spec and spec.strategy) else None,
        "replicas": {
            "desired": spec.replicas if spec else 0,
            "ready": getattr(status, "ready_replicas", None) or 0,
            "available": getattr(status, "available_replicas", None) or 0,
        },
        "containers": containers,
        "conditions": conditions,
    }
