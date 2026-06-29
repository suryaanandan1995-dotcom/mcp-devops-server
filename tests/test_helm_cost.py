"""Offline tests for the Helm tool (subprocess mocked) and the cost stub."""

from __future__ import annotations

import json
import subprocess
from types import SimpleNamespace

import tools.helm as helm
from tools.cloud_cost import cloud_cost_summary


def test_list_helm_releases_parses_json(monkeypatch):
    sample = [
        {
            "name": "ingress",
            "namespace": "kube-system",
            "revision": "3",
            "status": "deployed",
            "chart": "ingress-nginx-4.10.0",
            "app_version": "1.10.0",
            "updated": "2026-06-01T00:00:00Z",
        }
    ]

    monkeypatch.setattr(helm.shutil, "which", lambda _: "/usr/bin/helm")

    def fake_run(cmd, **kwargs):
        assert cmd[:3] == ["helm", "list", "-o"]
        return SimpleNamespace(returncode=0, stdout=json.dumps(sample), stderr="")

    monkeypatch.setattr(helm.subprocess, "run", fake_run)

    result = helm.list_helm_releases(namespace="kube-system")

    assert result["ok"] is True
    assert result["count"] == 1
    assert result["releases"][0]["name"] == "ingress"
    assert result["releases"][0]["status"] == "deployed"


def test_list_helm_releases_missing_binary(monkeypatch):
    monkeypatch.setattr(helm.shutil, "which", lambda _: None)
    result = helm.list_helm_releases()
    assert result["ok"] is False
    assert "not found" in result["error"]


def test_list_helm_releases_timeout(monkeypatch):
    monkeypatch.setattr(helm.shutil, "which", lambda _: "/usr/bin/helm")

    def fake_run(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=30)

    monkeypatch.setattr(helm.subprocess, "run", fake_run)
    result = helm.list_helm_releases()
    assert result["ok"] is False
    assert "timed out" in result["error"]


def test_cloud_cost_summary_is_clearly_stubbed():
    result = cloud_cost_summary(provider="gcp")
    assert result["ok"] is True
    assert result["stub"] is True
    assert "STUB" in result["warning"]
    assert result["provider"] == "gcp"
    assert isinstance(result["by_service"], list)
