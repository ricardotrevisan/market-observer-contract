from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass
class ExtremeValidatorConfig:
    """
    Shared configuration for extreme validation.

    The goal is to centralize:
    - extreme-zone thresholds (top/bottom)
    - adaptive cooldown logic based on delta/volume
    """

    top_threshold: float = 0.85
    bottom_threshold: float = 0.15
    base_cooldown_sec: float = 60.0
    min_cooldown_sec: float = 20.0
    max_cooldown_sec: float = 180.0


def adaptive_cooldown(
    delta_norm: float,
    vol_norm: float,
    cfg: Optional[ExtremeValidatorConfig] = None,
) -> float:
    """
    Adaptive cooldown in seconds, based on delta/volume intensity.

    delta_norm and vol_norm are already-normalized values (e.g., z-score or relative scale).
    Current implementation: simple heuristic, meant to be calibrated later.
    """
    cfg = cfg or ExtremeValidatorConfig()

    d = abs(delta_norm)
    v = abs(vol_norm)

    # higher score -> more aggressive market -> longer cooldown (more patience at extremes)
    # Slightly higher weight for delta (directional flow) than for volume.
    score = min(d, 5.0) * 1.2 + min(v, 5.0) * 0.8
    factor = 1.0 + 0.3 * score  # e.g., 1.0 up to ~2.5

    cd = cfg.base_cooldown_sec * factor
    cd = max(cfg.min_cooldown_sec, min(cfg.max_cooldown_sec, cd))
    return cd


def extreme_validator(
    side: str,
    day_range_pos: Optional[float],
    now: Optional[float],
    extreme_zone_ts: Optional[float],
    delta_norm: float,
    vol_norm: float,
    flow_curv: Optional[float] = None,
    cfg: Optional[ExtremeValidatorConfig] = None,
) -> Tuple[bool, Optional[float], float, float, float]:
    """
    Extreme validator shared between Top/Bottom.

    Returns:
        - is_valid_extreme: bool -> "mature" extreme for use in allow_long/allow_short.
        - new_extreme_ts: Optional[float] -> timestamp to use/update for the zone.
    """
    cfg = cfg or ExtremeValidatorConfig()

    if day_range_pos is None:
        return False, extreme_zone_ts, 0.0, 0.0, 0.0

    if side == "top":
        is_extreme = day_range_pos >= cfg.top_threshold
    elif side == "bottom":
        is_extreme = day_range_pos <= cfg.bottom_threshold
    else:
        is_extreme = False

    if not is_extreme:
        # Outside the extreme zone -> no cooldown in progress.
        return False, None, 0.0, 0.0, 0.0

    if now is None:
        # Without a current timestamp, we can't measure cooldown.
        return False, extreme_zone_ts, 0.0, 0.0, 0.0

    if extreme_zone_ts is None:
        # First identification of the extreme zone:
        # start cooldown from now, but do not validate yet.
        cd0 = adaptive_cooldown(delta_norm, vol_norm, cfg)
        return False, now, cd0, 0.0, 0.0

    # Base cooldown as a function of delta/volume
    cd = adaptive_cooldown(delta_norm, vol_norm, cfg)

    # Curvature as an accelerator: when flow already turns against (exhaustion),
    # we can slightly shorten the cooldown.
    if flow_curv is not None:
        if side == "top" and flow_curv < 0:
            cd *= 0.85
        elif side == "bottom" and flow_curv > 0:
            cd *= 0.85

    cd = max(cfg.min_cooldown_sec, min(cfg.max_cooldown_sec, cd))

    elapsed = now - extreme_zone_ts
    ratio = (elapsed / cd) if cd > 0 else 0.0
    is_valid = elapsed >= cd

    return bool(is_valid), extreme_zone_ts, cd, elapsed, ratio
