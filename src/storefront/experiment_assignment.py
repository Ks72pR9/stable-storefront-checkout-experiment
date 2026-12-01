"""Stable checkout assignment using an Infrai user and flag configuration."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Assignment:
    user_id: str
    experiment_key: str
    bucket: str


def stable_bucket(user_id: str, experiment_key: str, treatment_percent: int) -> str:
    """Return the same bucket for the same user and experiment key."""
    digest = hashlib.sha256(f"{experiment_key}:{user_id}".encode()).digest()
    slot = int.from_bytes(digest[:8], "big") % 100
    return "treatment" if slot < treatment_percent else "control"


def assign_checkout(
    source: Any,
    user_id: str,
    experiment_key: str = "checkout-layout-v2",
) -> Assignment:
    user = source.get_user(user_id)
    canonical_user_id = str(user.get("user_id") or user_id)
    raw_percent = source.get_flag_value(experiment_key, default_value="50")
    treatment_percent = max(0, min(100, int(raw_percent)))
    return Assignment(
        user_id=canonical_user_id,
        experiment_key=experiment_key,
        bucket=stable_bucket(canonical_user_id, experiment_key, treatment_percent),
    )
