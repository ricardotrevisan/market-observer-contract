from __future__ import annotations

import math
from typing import Any, Optional

# Strings que representam "sem valor" no Profit / Excel.
_NULL_SENTINELS = {
    "",
    "-",
    "--",
    "NA",
    "N/A",
    "null",
    "None",
}


def normalize_ptbr_number(value: Any) -> Optional[float]:
    """
    Converte um valor vindo do Profit (padrão PT-BR) em float.

    Regras:
    - None ou sentinelas ('', '-', 'NA', etc.) -> None
    - int/float já numéricos -> float (se finitos)
    - strings PT-BR:
      * remove 'R$' e espaços supérfluos
      * remove '.' de milhar
      * converte ',' para '.'
    - strings inválidas ou não finitas -> None
    """
    if value is None:
        return None

    if isinstance(value, (int, float)):
        # Garante número finito
        if math.isfinite(value):
            return float(value)
        return None

    if not isinstance(value, str):
        return None

    txt = value.strip()
    if not txt or txt in _NULL_SENTINELS:
        return None

    # Remove possível prefixo de moeda e espaços extras
    if txt.startswith("R$"):
        txt = txt[2:].strip()

    # Normalização estrita PT-BR:
    # - ponto é sempre milhar
    # - vírgula é sempre decimal
    txt = txt.replace(".", "").replace(",", ".")

    try:
        num = float(txt)
    except ValueError:
        return None

    if not math.isfinite(num):
        return None

    return num


def normalize_ptbr_int(value: Any) -> Optional[int]:
    """
    Versão inteira do normalizador:
    - Usa normalize_ptbr_number
    - Converte para int em caso de sucesso
    """
    num = normalize_ptbr_number(value)
    if num is None:
        return None
    try:
        return int(num)
    except (TypeError, ValueError, OverflowError):
        return None

