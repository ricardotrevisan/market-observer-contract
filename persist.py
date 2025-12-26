import os
import time
from typing import List, Dict, Any

from redis_cache import get_history
from storage import init_db, save_batch_snapshots
from config import get_ticker


TICKER = get_ticker()
WINDOW_MINUTES = 60  # max window to flush
INTERVAL_MINUTES = 15  # flush frequency


def run_persist_loop() -> None:
    """
    Simple loop that, every INTERVAL_MINUTES, reads the recent window from Redis
    and batch-writes it to SQLite.
    """
    init_db()
    print(
        f"[persist] Starting persistence loop: "
        f"ticker={TICKER}, window={WINDOW_MINUTES}min, "
        f"interval={INTERVAL_MINUTES}min"
    )

    while True:
        try:
            snapshots: List[Dict[str, Any]] = get_history(TICKER, WINDOW_MINUTES)
            if snapshots:
                inserted = save_batch_snapshots(snapshots)
                print(f"[persist] Wrote {inserted} snapshots to SQLite.")
            else:
                print("[persist] No snapshots available in Redis.")
        except Exception as exc:  # noqa: BLE001
            print(f"[persist] Error during persistence: {exc}")

        time.sleep(INTERVAL_MINUTES * 60)


if __name__ == "__main__":
    run_persist_loop()
