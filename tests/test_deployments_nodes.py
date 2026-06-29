"""Offline tests for deployment and node-capacity tools."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import tools.deployments as deployments
import tools.nodes as nodes
from tests.conftest import make_list, make_pod


def _fake_deployment(name, desired=3, ready=3):
    container = SimpleNamespace(
        name="app",
        image="nginx:1.25",
        resources=SimpleNamespace(requests={"cpu": "100m"}, limits=None),
    )
    return SimpleNamespace(
        metadata=SimpleNamespace(name=name),
        spec=SimpleNamespace(
            replicas=desired,
            strategy=SimpleNamespace(type="RollingUpdate"),
            template=SimpleNamespace(spec=SimpleNamespace(containers=[container])),
        ),
        status=SimpleNamespace(
            ready_replicas=ready,
            available_replicas=ready,
            updated_replicas=ready,
            conditions=[SimpleNamespace(type="Available", status="True", reason="MinimumReplicasAvailable")],
        ),
    )


def test_list_deployments(monkeypatch):
    fake_apps = MagicMock()
    fake_apps.list_namespaced_deployment.return_value = make_list(
        [_fake_deployment("web", desired=3, ready=2)]
    )
    monkeypatch.setattr(deployments, "get_apps_v1", lambda: fake_apps)

    result = deployments.list_deployments(namespace="prod")

    assert result["ok"] is True
    assert result["count"] == 1
    dep = result["deployments"][0]
    assert dep["name"] == "web"
    assert dep["desired"] == 3
    assert dep["ready"] == 2


def test_describe_deployment_includes_containers(monkeypatch):
    fake_apps = MagicMock()
    fake_apps.read_namespaced_deployment.return_value = _fake_deployment("web")
    monkeypatch.setattr(deployments, "get_apps_v1", lambda: fake_apps)

    result = deployments.describe_deployment(namespace="prod", name="web")

    assert result["ok"] is True
    assert result["strategy"] == "RollingUpdate"
    assert result["containers"][0]["image"] == "nginx:1.25"


def test_node_capacity_computes_utilization(monkeypatch):
    fake_core = MagicMock()
    node = SimpleNamespace(
        metadata=SimpleNamespace(name="node-1"),
        status=SimpleNamespace(allocatable={"cpu": "4", "memory": "8Gi"}),
    )
    fake_core.list_node.return_value = make_list([node])
    fake_core.list_pod_for_all_namespaces.return_value = make_list(
        [
            make_pod("p1", node="node-1", cpu_request="1", mem_request="2Gi"),
            make_pod("p2", node="node-1", cpu_request="500m", mem_request="1Gi"),
        ]
    )
    monkeypatch.setattr(nodes, "get_core_v1", lambda: fake_core)

    result = nodes.node_capacity()

    assert result["ok"] is True
    n = result["nodes"][0]
    assert n["cpu_allocatable_cores"] == 4.0
    assert n["cpu_requested_cores"] == 1.5
    assert n["cpu_utilization_pct"] == 37.5  # 1.5 / 4 * 100
    assert n["mem_requested_bytes"] == 3 * 1024**3
