"""Numeric helpers used across analytics services."""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence


def safe_div(a: float, b: float, default: float = 0.0) -> float:
    return a / b if b else default


def pct(a: float, b: float) -> float:
    return round(100.0 * safe_div(a, b), 2)


def mean(xs: Sequence[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def stdev(xs: Sequence[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def percentile(xs: Sequence[float], q: float) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    k = (len(s) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    if lo == hi:
        return s[int(k)]
    return s[lo] * (hi - k) + s[hi] * (k - lo)


def ewma(xs: Iterable[float], alpha: float = 0.3) -> list[float]:
    out: list[float] = []
    prev: float | None = None
    for x in xs:
        prev = x if prev is None else alpha * x + (1 - alpha) * prev
        out.append(prev)
    return out


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def sigma_level(defect_rate: float) -> float:
    """Approximate process sigma from a defect rate (DPMO short-cut)."""
    dpmo = max(defect_rate, 1e-7) * 1_000_000
    return round(0.8406 + math.sqrt(max(29.37 - 2.221 * math.log(dpmo), 0.0)), 2)
