import json
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import redis


REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))

# Tamanho máximo do histórico por ticker (frames compactos)
HISTORY_MAX_LENGTH = int(os.getenv("HISTORY_MAX_LENGTH", "5000"))

_redis_client = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    db=REDIS_DB,
    decode_responses=True,
)


class MarketRedis:
    """
    Writer oficial do Layout A (docs/redis_refactoring.md).

    Chaves:
    - feed:<ticker>:latest
    - state:<ticker>:latest
    - derived:<ticker>:latest
    - history:<ticker> (append-only, frames compactos)
    """

    def __init__(self, host: str | None = None, port: int | None = None, db: int | None = None):
        if host is None and port is None and db is None:
            # Reusa o client global configurado por env.
            self.r = _redis_client
        else:
            self.r = redis.Redis(
                host=host or REDIS_HOST,
                port=port or REDIS_PORT,
                db=db if db is not None else REDIS_DB,
                decode_responses=True,
            )

    def write_snapshot(
        self,
        ticker: str,
        feed: Dict[str, Any],
        state: Dict[str, Any],
        derived: Dict[str, Any],
        *,
        ts: Optional[float] = None,
    ) -> None:
        """
        Grava o snapshot distribuído no Layout A:
        - feed:<ticker>:latest
        - state:<ticker>:latest
        - derived:<ticker>:latest
        - history:<ticker> (frames compactos, append-only)
        """
        ticker_key = ticker

        # 1) feed espelho
        self.r.set(f"feed:{ticker_key}:latest", json.dumps(feed, ensure_ascii=False))

        # 2) state normalizado
        self.r.set(f"state:{ticker_key}:latest", json.dumps(state, ensure_ascii=False))

        # 3) derived de alto nível
        self.r.set(f"derived:{ticker_key}:latest", json.dumps(derived, ensure_ascii=False))

        # 4) histórico compacto (sem feed)
        ts_value = ts
        if ts_value is None:
            ts_value = state.get("_ts") or feed.get("_ts")

        history_compact = {
            "ts": ts_value,
            "price": state.get("price"),
            "flow": state.get("flow"),
            "trend": state.get("trend"),
            # Inclui estrutura mínima para sinal institucional (open_interest)
            "structure": state.get("structure"),
            "derived": derived,
        }
        history_key = f"history:{ticker_key}"

        pipe = self.r.pipeline()
        pipe.rpush(history_key, json.dumps(history_compact, ensure_ascii=False))
        pipe.ltrim(history_key, -HISTORY_MAX_LENGTH, -1)
        pipe.execute()


def get_history(ticker: str, minutes: int) -> List[Dict[str, Any]]:
    """
    Lê frames compactos de history:<ticker> e os converte
    em snapshots minimais compatíveis com storage.py.
    """
    history_key = f"history:{ticker}"
    raw_items = _redis_client.lrange(history_key, 0, -1)

    if not raw_items:
        return []

    cutoff = datetime.now() - timedelta(minutes=minutes)
    snapshots: List[Dict[str, Any]] = []

    for raw in raw_items:
        try:
            frame = json.loads(raw)
        except json.JSONDecodeError:
            continue

        ts_val = frame.get("ts")
        if not isinstance(ts_val, (int, float)):
            continue

        ts_dt = datetime.fromtimestamp(ts_val)
        if ts_dt < cutoff:
            continue

        # Reconstrói um snapshot mínimo para o SQLite (sem feed).
        snapshots.append(
            {
                "timestamp": ts_dt.isoformat(timespec="seconds"),
                "ticker": ticker,
                "feed": {},
                "state": {
                    "price": frame.get("price") or {},
                    "flow": frame.get("flow") or {},
                    "trend": frame.get("trend") or {},
                    "structure": frame.get("structure") or {},
                },
                "derived": frame.get("derived") or {},
            }
        )

    return snapshots


def compute_open_interest_trend(
    ticker: str,
    window_minutes: int = 5,
) -> Optional[str]:
    """
    Tendência do open interest baseada no history:<ticker>.
    Usa o primeiro e último OI válidos dentro da janela.
    """

    snapshots = get_history(ticker, window_minutes)
    if len(snapshots) < 2:
        return None

    # Encontra primeiro OI válido
    oi_first = None
    for snap in snapshots:
        val = (snap.get("state") or {}).get("structure", {}).get("open_interest")
        if isinstance(val, (int, float)):
            oi_first = val
            break

    # Encontra último OI válido
    oi_last = None
    for snap in reversed(snapshots):
        val = (snap.get("state") or {}).get("structure", {}).get("open_interest")
        if isinstance(val, (int, float)):
            oi_last = val
            break

    if oi_first is None or oi_last is None:
        return None

    delta = oi_last - oi_first

    # Threshold
    try:
        threshold = float(os.getenv("OI_TREND_THRESHOLD", "0"))
    except ValueError:
        threshold = 0.0

    if delta > threshold:
        return "increasing"
    if delta < -threshold:
        return "decreasing"
    return "flat"
