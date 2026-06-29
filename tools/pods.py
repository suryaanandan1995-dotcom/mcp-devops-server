"""Pod inspection tools: listing, health summaries, and log retrieval.

All functions are read-only and return JSON-serializable dictionaries that an
LLM can reason about directly.
"""

from __future__ import annotations

from typing import Any

from server.config import settings
from tools.k8s_client import KubeUnavailableError, get_core_v1

# Container waiting reasons that almost always indicate a problem.
_BAD_WAITING_REASONS = {
    "CrashLoopBackOff",
    "ImagePullBackOff",
    "ErrImagePull",
    "CreateContainerConfigError",
    "CreateContainerError",
    "RunContainerError",
}


def _container_states(pod: Any) -> tuple[int, list[str]]:
    """Return (total restarts, list of problematic container reasons)."""
    total_restarts = 0
    problems: list[str] = []
    statuses = (pod.status.container_statuses or []) if pod.status else []
    for cs in statuses:
        total_restarts += cs.restart_count or 0
        waiting = getattr(cs.state, "waiting", None) if cs.state else None
        if waiting and waiting.reason in _BAD_WAITING_REASONS:
            problems.append(f"{cs.name}: {waiting.reason}")
    return total_restarts, problems


def list_pods(namespace: str | None = None) -> dict[str, Any]:
    """List pods in a namespace with phase and restart counts.

    Args:
        namespace: Target namespace. Defaults to the configured namespace.
    """
    ns = namespace or settings.default_namespace
    try:
        core = get_core_v1()
        resp = core.list_namespaced_pod(namespace=ns)
    except KubeUnavailableError as exc:
        return {"ok": False, "error": str(exc), "namespace": ns}

    pods = []
    for pod in resp.items:
        restarts, problems = _container_states(pod)
        pods.append(
            {
                "name": pod.metadata.name,
                "phase": pod.status.phase if pod.status else "Unknown",
                "node": pod.spec.node_name if pod.spec else None,
                "restarts": restarts,
                "problems": problems,
            }
        )
    return {"ok": True, "namespace": ns, "count": len(pods), "pods": pods}


def pod_health(namespace: str | None = None) -> dict[str, Any]:
    """Summarize unhealthy pods (CrashLoopBackOff, high restarts, not-ready).

    Args:
        namespace: Target namespace. Defaults to the configured namespace.
    """
    ns = namespace or settings.default_namespace
    try:
        core = get_core_v1()
        resp = core.list_namespaced_pod(namespace=ns)
    except KubeUnavailableError as exc:
        return {"ok": False, "error": str(exc), "namespace": ns}

    unhealthy: list[dict[str, Any]] = []
    for pod in resp.items:
        restarts, problems = _container_states(pod)
        conditions = (pod.status.conditions or []) if pod.status else []
        ready = any(c.type == "Ready" and c.status == "True" for c in conditions)
        phase = pod.status.phase if pod.status else "Unknown"

        reasons: list[str] = list(problems)
        if not ready and phase not in {"Succeeded"}:
            reasons.append("NotReady")
        if restarts >= 5:
            reasons.append(f"HighRestarts({restarts})")
        if phase in {"Failed", "Unknown"}:
            reasons.append(f"Phase={phase}")

        if reasons:
            unhealthy.append(
                {
                    "name": pod.metadata.name,
                    "phase": phase,
                    "ready": ready,
                    "restarts": restarts,
                    "reasons": reasons,
                }
            )

    return {
        "ok": True,
        "namespace": ns,
        "total_pods": len(resp.items),
        "unhealthy_count": len(unhealthy),
        "unhealthy": unhealthy,
        "healthy": len(unhealthy) == 0,
    }


def get_pod_logs(namespace: str, pod: str, tail: int = 100, container: str | None = None) -> dict[str, Any]:
    """Fetch the most recent log lines for a pod.

    Args:
        namespace: Namespace containing the pod.
        pod: Pod name.
        tail: Number of trailing lines to return (capped by ``MCP_MAX_LOG_TAIL``).
        container: Optional specific container name within the pod.
    """
    capped_tail = max(1, min(int(tail), settings.max_log_tail))
    try:
        core = get_core_v1()
        logs = core.read_namespaced_pod_log(
            name=pod,
            namespace=namespace,
            tail_lines=capped_tail,
            container=container,
        )
    except KubeUnavailableError as exc:
        return {"ok": False, "error": str(exc), "namespace": namespace, "pod": pod}
    except Exception as exc:  # noqa: BLE001 - surface API errors to the agent
        return {
            "ok": False,
            "error": f"Failed to read logs: {exc}",
            "namespace": namespace,
            "pod": pod,
        }

    return {
        "ok": True,
        "namespace": namespace,
        "pod": pod,
        "container": container,
        "tail": capped_tail,
        "logs": logs,
    }
