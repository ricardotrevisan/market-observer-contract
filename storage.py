import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


DB_PATH = Path("ticks.db")


def _get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """
    Garante a existência da tabela ticks_30s com o mínimo necessário
    para backtest/analytics do pipeline atual.
    """
    conn = _get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ticks_30s (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                ticker TEXT NOT NULL,
                price REAL
            )
            """
        )

        cols = [row["name"] for row in conn.execute("PRAGMA table_info(ticks_30s)")]
        if "state_json" not in cols:
            conn.execute("ALTER TABLE ticks_30s ADD COLUMN state_json TEXT")
        if "derived_json" not in cols:
            conn.execute("ALTER TABLE ticks_30s ADD COLUMN derived_json TEXT")

        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_ticks_30s_ticker_ts
            ON ticks_30s(ticker, timestamp)
            """
        )

        conn.commit()
    finally:
        conn.close()


def _normalize_row(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """
    Converte o snapshot (main.py) em um registro pronto
    para inserção em ticks_30s.
    """
    timestamp = snapshot.get("timestamp")
    ticker = snapshot.get("ticker") or "WDOFUT_F_0"

    state = snapshot.get("state") or {}
    derived = snapshot.get("derived") or {}

    price_state = state.get("price") or {}

    price = price_state.get("last")

    def to_float(value: Any) -> Optional[float]:
        return float(value) if isinstance(value, (int, float)) else None

    def to_int(value: Any) -> Optional[int]:
        return int(value) if isinstance(value, (int, float)) else None

    return {
        "timestamp": str(timestamp) if timestamp is not None else None,
        "ticker": str(ticker),
        "price": to_float(price),
        "state_json": json.dumps(state, ensure_ascii=False),
        "derived_json": json.dumps(derived, ensure_ascii=False),
    }


def save_batch_snapshots(snapshots: List[Dict[str, Any]]) -> int:
    """
    Persiste uma lista de snapshots no SQLite em uma única transação.

    Usa o timestamp para evitar gravar duplicados quando a entrada
    vem de uma janela de Redis (3, 5, 15, 60 minutos etc.).
    Retorna o número de registros efetivamente inseridos.
    """
    if not snapshots:
        return 0

    conn = _get_connection()
    try:
        cur = conn.execute("SELECT MAX(timestamp) AS max_ts FROM ticks_30s")
        row = cur.fetchone()
        last_ts = row["max_ts"] if row and row["max_ts"] else None
    finally:
        conn.close()

    filtered: List[Dict[str, Any]] = []
    for snap in snapshots:
        ts = snap.get("timestamp")
        if not isinstance(ts, str):
            continue
        if last_ts is None or ts > last_ts:
            filtered.append(snap)

    if not filtered:
        return 0

    rows = [_normalize_row(s) for s in filtered]

    conn = _get_connection()
    try:
        conn.executemany(
            """
            INSERT INTO ticks_30s (
                timestamp,
                ticker,
                price,
                state_json,
                derived_json
            )
            VALUES (
                :timestamp,
                :ticker,
                :price,
                :state_json,
                :derived_json
            )
            """,
            rows,
        )
        conn.commit()
        return len(rows)
    finally:
        conn.close()


def save_agent_decision(
    ticker: str,
    output_json: str,
    *,
    timestamp: Optional[str] = None,
) -> None:
    """
    Persiste uma decisão do agente em uma tabela dedicada.

    - ticker: identificador do ativo (ex.: WDOFUT_F_0)
    - output_json: JSON produzido pelo agente (string)
    - timestamp: ISO string; se não informado, usa UTC atual.
    """
    ts = timestamp or datetime.utcnow().isoformat(timespec="seconds")

    conn = _get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_decisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                ticker TEXT NOT NULL,
                agent_output_json TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_agent_decisions_ticker_ts
            ON agent_decisions(ticker, timestamp)
            """
        )

        conn.execute(
            """
            INSERT OR REPLACE INTO agent_decisions (timestamp, ticker, agent_output_json)
            VALUES (?, ?, ?)
            """,
            (ts, ticker, output_json),
        )
        conn.commit()
    finally:
        conn.close()


def save_agent_dataset(
    ticker: str,
    enriched_state_json: str,
    llm_raw_json: str,
    decision_json: str,
    *,
    timestamp: Optional[str] = None,
    trade_result: Optional[float] = None,
    context_window: Optional[str] = None,
) -> None:
    """
    Persiste um exemplo completo para dataset de treinamento/avaliação.

    - ticker: identificador do ativo (ex.: WDOFUT_F_0)
    - enriched_state_json: estado enriquecido (input da LLM)
    - llm_raw_json: output bruto da LLM (antes da Decision Layer)
    - decision_json: decisão pós Decision Layer
    - trade_result: label futuro (+R, -R etc.) ou None
    - context_window: metadado opcional para reconstrução futura
    """
    ts = timestamp or datetime.utcnow().isoformat(timespec="seconds")
    created_at = datetime.utcnow().isoformat(timespec="seconds")

    conn = _get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_dataset (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                enriched_state_json TEXT NOT NULL,
                llm_raw_json TEXT NOT NULL,
                decision_json TEXT NOT NULL,
                trade_result REAL,
                context_window TEXT,
                created_at TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            INSERT INTO agent_dataset (
                ticker,
                timestamp,
                enriched_state_json,
                llm_raw_json,
                decision_json,
                trade_result,
                context_window,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ticker,
                ts,
                enriched_state_json,
                llm_raw_json,
                decision_json,
                trade_result,
                context_window,
                created_at,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def save_agent2_audit(
    ticker: str,
    *,
    timestamp: Optional[str],
    agent1_input_json: str,
    agent1_output_json: str,
    agent2_input_json: str,
    agent2_output_json: str,
    base_decision_json: str,
    final_decision_json: str,
    decision_path: str,
    trade_result: Optional[float] = None,
) -> None:
    """
    Persiste um registro completo de auditoria do Agent 2.

    Fields principais:
    - agent1_input_json: input completo do Agent 1 (enriched_state)
    - agent1_output_json: output completo do Agent 1
    - agent2_input_json: payload enviado ao Agent 2
    - agent2_output_json: saída completa do Agent 2
    - base_decision_json: decisão antes do override
    - final_decision_json: decisão final aplicada
    - decision_path: CONFIRM / CANCEL / OVERRIDE_LONG / OVERRIDE_SHORT / REDUCE_RISK
    - trade_result: resultado da operação, quando houver (label futuro opcional)
    """
    ts = timestamp or datetime.utcnow().isoformat(timespec="seconds")
    created_at = datetime.utcnow().isoformat(timespec="seconds")

    conn = _get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS agent2_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                agent1_input_json TEXT NOT NULL,
                agent1_output_json TEXT NOT NULL,
                agent2_input_json TEXT NOT NULL,
                agent2_output_json TEXT NOT NULL,
                base_decision_json TEXT NOT NULL,
                final_decision_json TEXT NOT NULL,
                decision_path TEXT NOT NULL,
                trade_result REAL,
                created_at TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            INSERT INTO agent2_audit (
                ticker,
                timestamp,
                agent1_input_json,
                agent1_output_json,
                agent2_input_json,
                agent2_output_json,
                base_decision_json,
                final_decision_json,
                decision_path,
                trade_result,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ticker,
                ts,
                agent1_input_json,
                agent1_output_json,
                agent2_input_json,
                agent2_output_json,
                base_decision_json,
                final_decision_json,
                decision_path,
                trade_result,
                created_at,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def save_step27_tags(
    ticker: str,
    trade_timestamp: str,
    step27_json: str,
) -> None:
    """
    Persiste as tags do Step 27 (Attribution & Outcome Tagging) em uma tabela dedicada.

    - ticker: identificador do ativo (ex.: WDOFUT_F_0)
    - trade_timestamp: timestamp de referência do trade (ex.: timestamp de entrada ou fechamento)
    - step27_json: JSON com o payload retornado por compute_step27_tags(...)

    Esta função é pensada para ser chamada ex-post, pelo executor/fechamento de trade,
    sem alterar nenhuma lógica de decisão em tempo real.
    """
    conn = _get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS step27_tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                trade_timestamp TEXT NOT NULL,
                step27_json TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_step27_tags_ticker_ts
            ON step27_tags(ticker, trade_timestamp)
            """
        )

        conn.execute(
            """
            INSERT OR REPLACE INTO step27_tags (ticker, trade_timestamp, step27_json)
            VALUES (?, ?, ?)
            """,
            (ticker, trade_timestamp, step27_json),
        )
        conn.commit()
    finally:
        conn.close()
