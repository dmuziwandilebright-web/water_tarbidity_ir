from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Thresholds:
    clear_max_hz: float = 5.0
    moderate_max_hz: float = 20.0


DEFAULT_THRESHOLDS = Thresholds()


def classify(rate_hz: float, t: Thresholds = DEFAULT_THRESHOLDS) -> str:
    if rate_hz <= t.clear_max_hz:
        return "clear"
    if rate_hz <= t.moderate_max_hz:
        return "moderate"
    return "dirty"

