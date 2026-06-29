"""Shared pytest fixtures and lightweight fakes.

These fakes mimic just enough of the Kubernetes Python SDK object model
(``V1Pod`` etc.) for the tools to run entirely offline with no kubeconfig.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import tools.k8s_client as k8s_client


@pytest.fixture(autouse=True)
def _reset_k8s_cache():
    """Ensure each test starts with a clean client cache."""
    k8s_client.reset_clients()
    yield
    k8s_client.reset_clients()


def make_pod(
    name: str,
    phase: str = "Running",
    ready: bool = True,
    restarts: int = 0,
    waiting_reason: str | None = None,
    node: str = "node-1",
    cpu_request: str | None = None,
    mem_request: str | None = None,
):
    """Construct a fake pod object shaped like ``kubernetes.client.V1Pod``."""
    state = SimpleNamespace(
        waiting=SimpleNamespace(reason=waiting_reason) if waiting_reason else None
    )
    container_status = SimpleNamespace(
        name=f"{name}-c", restart_count=restarts, state=state
    )
    requests = {}
    if cpu_request:
        requests["cpu"] = cpu_request
    if mem_request:
        requests["memory"] = mem_request
    container = SimpleNamespace(
        name=f"{name}-c",
        resources=SimpleNamespace(requests=requests or None, limits=None),
    )
    return SimpleNamespace(
        metadata=SimpleNamespace(name=name),
        spec=SimpleNamespace(node_name=node, containers=[container]),
        status=SimpleNamespace(
            phase=phase,
            container_statuses=[container_status],
            conditions=[
                SimpleNamespace(type="Ready", status="True" if ready else "False")
            ],
        ),
    )


def make_list(items):
    """Wrap items the way the SDK list calls do (``.items``)."""
    return SimpleNamespace(items=items)
