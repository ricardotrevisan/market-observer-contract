import os
import time
from typing import List, Dict, Any

from redis_cache import get_history
from storage import init_db, save_batch_snapshots
from config import get_ticker


TICKER = get_ticker()
WINDOW_MINUTES = 60  # janela máxima a considerar para flush
INTERVAL_MINUTES = 15  # frequência do flush


def run_persist_loop() -> None:
    """
    Loop simples que, a cada INTERVAL_MINUTES, lê do Redis
    a janela recente e grava em lote no SQLite.
    """
    init_db()
    print(
        f"[persist] Iniciando loop de persistência: "
        f"ticker={TICKER}, janela={WINDOW_MINUTES}min, "
        f"intervalo={INTERVAL_MINUTES}min"
    )

    while True:
        try:
            snapshots: List[Dict[str, Any]] = get_history(TICKER, WINDOW_MINUTES)
            if snapshots:
                inserted = save_batch_snapshots(snapshots)
                print(f"[persist] Gravados {inserted} snapshots no SQLite.")
            else:
                print("[persist] Nenhum snapshot disponível no Redis.")
        except Exception as exc:  # noqa: BLE001
            print(f"[persist] Erro durante persistência: {exc}")

        time.sleep(INTERVAL_MINUTES * 60)


if __name__ == "__main__":
    run_persist_loop()
