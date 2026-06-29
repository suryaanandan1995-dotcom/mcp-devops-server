"""Node capacity tooling: allocatable resources vs. scheduled pod requests."""

from __future__ import annotations

import re
from typing import Any

from tools.k8s_client import KubeUnavailableError, get_core_v1


def _parse_cpu(value: str | None) -> float:
    """Parse a Kubernetes CPU quantity into a float number of cores."""
    if not value:
        return 0.0
    value = str(value)
    if value.endswith("m"):  # millicores
        return float(value[:-1]) / 1000.0
    if value.endswith("n"):  # nanocores
        return float(value[:-1]) / 1e9
    return float(value)


_MEM_UNITS = {
    "Ki": 1024,
    "Mi": 1024**2,
    "Gi": 1024**3,
    "Ti": 1024**4,
    "K": 1000,
    "M": 1000**2,
    "G": 1000**3,
    "T": 1000**4,
}


def _parse_mem(value: str | None) -> int:
    """Parse a Kubernetes memory quantity into bytes."""
    if not value:
        return 0
    value = str(value)
    match = re.match(r"^(\d+(?:\.\d+)?)([A-Za-z]+)?$", value)
    if not match:
        return 0
    number, unit = match.groups()
    multiplier = _MEM_UNITS.get(unit or "", 1)
    return int(float(number) * multiplier)


def node_capacity() -> dict[str, Any]:
    """Report CPU/memory allocatable vs. summed pod requests per node.

    Read-only. Helps an agent spot over-committed or unschedulable nodes.
    """
    try:
        core = get_core_v1()
        nodes = core.list_node()
        pods = core.list_pod_for_all_namespaces(field_selector="status.phase=Running")
    except KubeUnavailableError as exc:
        return {"ok": False, "error": str(exc)}
    except Exception as exc:  # noqa: BLE001 - surface API errors to the agent
        return {"ok": False, "error": f"Failed to query node capacity: {exc}"}

    # Sum pod requests grouped by node.
    requests: dict[str, dict[str, float]] = {}
    for pod in pods.items:
        node_name = pod.spec.node_name if pod.spec else None
        if not node_name:
            continue
        bucket = requests.setdefault(node_name, {"cpu": 0.0, "mem": 0})
        for c in (pod.spec.containers or []):
            if c.resources and c.resources.requests:
                bucket["cpu"] += _parse_cpu(c.resources.requests.get("cpu"))
                bucket["mem"] += _parse_mem(c.resources.requests.get("memory"))

    report = []
    for node in nodes.items:
        name = node.metadata.name
        alloc = node.status.allocatable if node.status else {}
        alloc_cpu = _parse_cpu(alloc.get("cpu"))
        alloc_mem = _parse_mem(alloc.get("memory"))
        used = requests.get(name, {"cpu": 0.0, "mem": 0})
        report.append(
            {
                "node": name,
                "cpu_allocatable_cores": round(alloc_cpu, 3),
                "cpu_requested_cores": round(used["cpu"], 3),
                "cpu_utilization_pct": (
                    round(used["cpu"] / alloc_cpu * 100, 1) if alloc_cpu else None
                ),
                "mem_allocatable_bytes": alloc_mem,
                "mem_requested_bytes": int(used["mem"]),
                "mem_utilization_pct": (
                    round(used["mem"] / alloc_mem * 100, 1) if alloc_mem else None
                ),
            }
        )

    return {"ok": True, "node_count": len(report), "nodes": report}
