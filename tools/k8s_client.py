"""Lazy, failure-tolerant Kubernetes client factory.

The Kubernetes Python SDK raises at *configuration* time if no kubeconfig and
no in-cluster service account are available. That would break ``import`` and
offline unit tests, so all client construction is deferred and wrapped in
``try/except``. Tools call :func:`get_core_v1` / :func:`get_apps_v1` and handle
a ``None`` return (or a raised :class:`KubeUnavailableError`) gracefully.
"""

from __future__ import annotations

import logging
from typing import Any

from server.config import settings

logger = logging.getLogger(__name__)


class KubeUnavailableError(RuntimeError):
    """Raised when no usable Kubernetes configuration can be loaded."""


# Cache loaded API clients so we only attempt configuration once per process.
_core_v1: Any | None = None
_apps_v1: Any | None = None
_config_loaded: bool | None = None


def _load_config() -> bool:
    """Attempt to load Kubernetes configuration exactly once.

    Returns True if a configuration was loaded, False otherwise. Never raises.
    """
    global _config_loaded
    if _config_loaded is not None:
        return _config_loaded

    try:
        from kubernetes import config  # imported lazily so tests can run

        try:
            # Preferred when running inside a pod.
            config.load_incluster_config()
            logger.info("Loaded in-cluster Kubernetes configuration.")
            _config_loaded = True
            return True
        except Exception:  # noqa: BLE001 - fall through to kubeconfig
            config.load_kube_config(config_file=settings.kubeconfig)
            logger.info("Loaded kubeconfig from %s", settings.kubeconfig or "default location")
            _config_loaded = True
            return True
    except Exception as exc:  # noqa: BLE001 - any failure means "unavailable"
        logger.warning("Kubernetes configuration unavailable: %s", exc)
        _config_loaded = False
        return False


def get_core_v1() -> Any:
    """Return a cached ``CoreV1Api`` client or raise :class:`KubeUnavailableError`."""
    global _core_v1
    if _core_v1 is not None:
        return _core_v1
    if not _load_config():
        raise KubeUnavailableError(
            "No Kubernetes configuration found. Set KUBECONFIG or run in-cluster."
        )
    from kubernetes import client

    _core_v1 = client.CoreV1Api()
    return _core_v1


def get_apps_v1() -> Any:
    """Return a cached ``AppsV1Api`` client or raise :class:`KubeUnavailableError`."""
    global _apps_v1
    if _apps_v1 is not None:
        return _apps_v1
    if not _load_config():
        raise KubeUnavailableError(
            "No Kubernetes configuration found. Set KUBECONFIG or run in-cluster."
        )
    from kubernetes import client

    _apps_v1 = client.AppsV1Api()
    return _apps_v1


def reset_clients() -> None:
    """Clear cached clients. Primarily a hook for tests."""
    global _core_v1, _apps_v1, _config_loaded
    _core_v1 = None
    _apps_v1 = None
    _config_loaded = None
