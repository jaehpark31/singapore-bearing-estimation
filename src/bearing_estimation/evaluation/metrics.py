"""Circular horizontal bearing metrics; degrees, not linear distance."""

from __future__ import annotations


def circular_error_deg(estimate: float, truth: float) -> float:
    return float(abs((estimate - truth + 180) % 360 - 180))
