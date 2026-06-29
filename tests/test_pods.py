"""Offline tests for pod tools using a mocked CoreV1Api client."""

from __future__ import annotations

from unittest.mock import MagicMock

import tools.pods as pods
from tests.conftest import make_list, make_pod


def test_list_pods_returns_restart_counts(monkeypatch):
    fake_core = MagicMock()
    fake_core.list_namespaced_pod.return_value = make_list(
        [
            make_pod("web", restarts=2),
            make_pod("api", restarts=0),
        ]
    )
    monkeypatch.setattr(pods, "get_core_v1", lambda: fake_core)

    result = pods.list_pods(namespace="prod")

    assert result["ok"] is True
    assert result["namespace"] == "prod"
    assert result["count"] == 2
    names = {p["name"]: p["restarts"] for p in result["pods"]}
    assert names == {"web": 2, "api": 0}


def test_pod_health_flags_crashloop_and_high_restarts(monkeypatch):
    fake_core = MagicMock()
    fake_core.list_namespaced_pod.return_value = make_list(
        [
            make_pod("healthy", restarts=0),
            make_pod("crashy", waiting_reason="CrashLoopBackOff", ready=False),
            make_pod("flappy", restarts=7),
        ]
    )
    monkeypatch.setattr(pods, "get_core_v1", lambda: fake_core)

    result = pods.pod_health(namespace="prod")

    assert result["ok"] is True
    assert result["healthy"] is False
    unhealthy = {u["name"]: u["reasons"] for u in result["unhealthy"]}
    assert "crashy" in unhealthy
    assert any("CrashLoopBackOff" in r for r in unhealthy["crashy"])
    assert "flappy" in unhealthy
    assert any("HighRestarts" in r for r in unhealthy["flappy"])
    assert "healthy" not in unhealthy


def test_get_pod_logs_caps_tail(monkeypatch):
    fake_core = MagicMock()
    fake_core.read_namespaced_pod_log.return_value = "line1\nline2\n"
    monkeypatch.setattr(pods, "get_core_v1", lambda: fake_core)

    result = pods.get_pod_logs(namespace="prod", pod="web", tail=999999)

    assert result["ok"] is True
    assert result["logs"].startswith("line1")
    # tail must be capped at the configured maximum (2000 by default).
    _, kwargs = fake_core.read_namespaced_pod_log.call_args
    assert kwargs["tail_lines"] <= 2000


def test_list_pods_handles_no_kubeconfig(monkeypatch):
    from tools.k8s_client import KubeUnavailableError

    def _boom():
        raise KubeUnavailableError("no kubeconfig")

    monkeypatch.setattr(pods, "get_core_v1", _boom)

    result = pods.list_pods(namespace="prod")

    assert result["ok"] is False
    assert "no kubeconfig" in result["error"]
