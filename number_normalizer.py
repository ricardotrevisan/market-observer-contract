from __future__ import annotations

import math
from typing import Any, Optional

# Strings that represent "no value" in Profit / Excel.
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
    Converts a value coming from Profit (PT-BR format) to float.

    Rules:
    - None or sentinels ('', '-', 'NA', etc.) -> None
    - int/float values -> float (if finite)
    - PT-BR strings:
      * remove 'R$' and extra whitespace
      * remove thousands '.' separators
      * convert ',' to '.'
    - invalid or non-finite strings -> None
    """
    if value is None:
        return None

    if isinstance(value, (int, float)):
        # Ensure a finite number
        if math.isfinite(value):
            return float(value)
        return None

    if not isinstance(value, str):
        return None

    txt = value.strip()
    if not txt or txt in _NULL_SENTINELS:
        return None

    # Remove a possible currency prefix and extra spaces
    if txt.startswith("R$"):
        txt = txt[2:].strip()

    # Strict PT-BR normalization:
    # - '.' is always thousands separator
    # - ',' is always decimal separator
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
    Integer version of the normalizer:
    - Uses normalize_ptbr_number
    - Converts to int if successful
    """
    num = normalize_ptbr_number(value)
    if num is None:
        return None
    try:
        return int(num)
    except (TypeError, ValueError, OverflowError):
        return None
