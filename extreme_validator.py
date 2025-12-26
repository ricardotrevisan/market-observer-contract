from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass
class ExtremeValidatorConfig:
    """
    Configuração compartilhada para validação de extremos.

    A ideia é centralizar:
    - threshold de zona extrema (top/bottom)
    - lógica de cooldown adaptativo por delta/volume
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
    Cooldown adaptativo em segundos, baseado em intensidade de delta/volume.

    delta_norm e vol_norm são valores já normalizados (ex.: z-score ou escala relativa).
    Implementação atual: heurística simples, pensada para ser calibrada depois.
    """
    cfg = cfg or ExtremeValidatorConfig()

    d = abs(delta_norm)
    v = abs(vol_norm)

    # score alto → mercado agressivo → cooldown maior (mais paciência em extremo)
    # Peso levemente maior para delta (fluxo direcional) do que para volume.
    score = min(d, 5.0) * 1.2 + min(v, 5.0) * 0.8
    factor = 1.0 + 0.3 * score  # ex.: 1.0 até ~2.5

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
    Validador de extremos compartilhado entre Top/Bottom.

    Retorna:
        - is_valid_extreme: bool → extremo "maduro" para uso em allow_long/allow_short.
        - new_extreme_ts: Optional[float] → timestamp a ser usado/atualizado para a zona.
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
        # Fora da zona extrema → nenhum cooldown em curso.
        return False, None, 0.0, 0.0, 0.0

    if now is None:
        # Sem timestamp atual, não conseguimos medir cooldown.
        return False, extreme_zone_ts, 0.0, 0.0, 0.0

    if extreme_zone_ts is None:
        # Primeira identificação da zona extrema:
        # iniciamos cooldown a partir de agora, mas ainda não validamos.
        cd0 = adaptive_cooldown(delta_norm, vol_norm, cfg)
        return False, now, cd0, 0.0, 0.0

    # Cooldown base em função de delta/volume
    cd = adaptive_cooldown(delta_norm, vol_norm, cfg)

    # Curvatura como acelerador: quando fluxo já vira contra (exaustão),
    # podemos encurtar levemente o cooldown.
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
