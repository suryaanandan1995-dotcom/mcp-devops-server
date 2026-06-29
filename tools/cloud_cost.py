"""Cloud cost summary.

STUB / PLACEHOLDER -- This tool returns clearly-labelled illustrative data.

Real cost data requires wiring up a provider billing API (AWS Cost Explorer,
GCP Cloud Billing, Azure Cost Management) with appropriate read-only
credentials. That integration is intentionally left out of this open-source
server so it ships with no cloud credentials baked in. The function below
returns a deterministic sample payload with ``"stub": True`` so any consuming
agent can tell the numbers are not real.
"""

from __future__ import annotations

from typing import Any


def cloud_cost_summary(provider: str = "aws", period: str = "month-to-date") -> dict[str, Any]:
    """Return a STUBBED cloud cost summary (illustrative, not real data).

    Args:
        provider: Cloud provider label (e.g. "aws", "gcp", "azure").
        period: Reporting period label.

    Note:
        This is a placeholder. To make it real, implement a provider-specific
        billing client behind this interface and remove the ``stub`` flag.
    """
    return {
        "ok": True,
        "stub": True,
        "warning": (
            "STUB DATA -- not connected to a real billing API. "
            "Wire up Cost Explorer / Cloud Billing / Cost Management to enable."
        ),
        "provider": provider,
        "period": period,
        "currency": "USD",
        "total": 1234.56,
        "by_service": [
            {"service": "compute", "cost": 712.40},
            {"service": "storage", "cost": 281.10},
            {"service": "network", "cost": 156.06},
            {"service": "other", "cost": 85.00},
        ],
    }
