import json
import os
import threading
import time
import sys
from datetime import datetime

from client import ProfitClient, ProfitAPIError
from derived_state_builder import build_derived_state
from number_normalizer import normalize_ptbr_int, normalize_ptbr_number
from persist import run_persist_loop
from redis_cache import MarketRedis, compute_open_interest_trend
from config import get_ticker

client = ProfitClient()
redis_writer = MarketRedis()

# Ticker real do Profit (base para as chaves do Redis)
ticker = get_ticker()

SCHEMA_VERSION = 1


def _as_float(value):
    """
    Normaliza valores numéricos para float, convertendo sentinelas ('-', '', None)
    em None. Não altera o feed original, apenas o state.
    """
    return normalize_ptbr_number(value)


def _as_int(value):
    """
    Normaliza valores numéricos inteiros, convertendo sentinelas ('-', '', None)
    em None. Não altera o feed original, apenas o state.
    """
    return normalize_ptbr_int(value)


# Campos alinhados 1:1 com nelogica/rtd.md
FIELDS = {
    # Colunas básicas
    "Data": "DAT",
    "Hora": "HOR",
    "Ultimo": "ULT",
    "Abertura": "ABE",
    "Maximo": "MAX",
    "Minimo": "MIN",
    "Fechamento Anterior": "FEC",
    "Variacao %": "VAR",
    "Variacao (pts)": "VARPTS",
    "Media": "MED",
    "Negocios": "NEG",
    "QUL": "QUL",
    "Quantidade": "QTT",
    "Volume": "VOL",
    "Of. Compra": "OCP",
    "Of. Venda": "OVD",
    "VOC": "VOC",
    "VOV": "VOV",
    "Volume Projetado": "VPJ",
    "Semana": "SEM",
    "Mes": "MES",
    "3 meses": "3M",
    "6 meses": "6M",
    "12 meses": "12M",
    "Ano": "ANO",
    "Trimestre": "TRIM",
    "Semestre": "SEMES",
    "Vencimento": "VEN",
    "Validade": "VAL",
    "Cont. Abertos": "CAB",
    "Estado Atual": "EST",

    # Packs presentes em filtered_exporting.md
    "BookPack": "101_BookPack",

    # TR + VWAP
    "TR - Volume de Agressao - Compra": "98",
    "TR - Volume de Agressao - Saldo": "100",
    "TR - Volume de Agressao - Venda": "99",
    "VWAP": "67",
}


def build_snapshot(feed: dict, server_now: datetime) -> dict:
    """
    Monta o snapshot completo:
    - feed: espelho do Profit (rtd.md)
    - state: visão limpa/normalizada (price/flow/trend/structure)
    """
    # timestamp do Profit (Data + Hora) ou do servidor
    market_dt: datetime | None = None
    data_str = feed.get("Data")
    hora_str = feed.get("Hora")
    if isinstance(data_str, str) and isinstance(hora_str, str):
        try:
            market_dt = datetime.strptime(f"{data_str} {hora_str}", "%d/%m/%Y %H:%M:%S")
        except ValueError:
            market_dt = None

    ts_iso = (market_dt or server_now).isoformat(timespec="seconds")

    # ----- Price -----
    last = _as_float(feed.get("Ultimo"))
    open_ = _as_float(feed.get("Abertura"))
    bid = _as_float(feed.get("Of. Compra"))
    ask = _as_float(feed.get("Of. Venda"))
    high_ = _as_float(feed.get("Maximo"))
    low_ = _as_float(feed.get("Minimo"))
    vwap = _as_float(feed.get("VWAP"))

    spread = None
    if isinstance(bid, (int, float)) and isinstance(ask, (int, float)):
        spread = ask - bid

    dist_to_high = None
    if isinstance(last, (int, float)) and isinstance(high_, (int, float)):
        # Distância positiva até a máxima do dia (0 quando em high)
        dist_to_high = high_ - last

    dist_to_low = None
    if isinstance(last, (int, float)) and isinstance(low_, (int, float)):
        # Distância positiva até a mínima do dia (0 quando em low)
        dist_to_low = last - low_

    dist_to_vwap = None
    if isinstance(last, (int, float)) and isinstance(vwap, (int, float)):
        dist_to_vwap = last - vwap

    # Cálculos derivados da barra (sob nosso controle)
    bar_dir = None
    bar_dir_norm = None
    tick_dir_proxy = None
    vol_intra = None
    vol_rel = None

    if all(isinstance(x, (int, float)) for x in (last, open_, high_, low_)):
        bar_dir = last - open_
        range_ = high_ - low_

        if range_ and range_ > 0:
            bar_dir_norm = bar_dir / range_
            tick_dir_proxy = (last - low_) / range_
        else:
            bar_dir_norm = 0.0
            tick_dir_proxy = 0.5

        vol_intra = range_
        if last:
            vol_rel = range_ / last
        else:
            vol_rel = 0.0

    price = {
        "last": last,
        "bid": bid,
        "ask": ask,
        "spread": spread,
        "dist_to_high": dist_to_high,
        "dist_to_low": dist_to_low,
        "dist_to_vwap": dist_to_vwap,
    }

    # ----- Flow (TR fields) -----
    buy = _as_float(feed.get("TR - Volume de Agressao - Compra"))
    delta = _as_float(feed.get("TR - Volume de Agressao - Saldo"))
    sell = _as_float(feed.get("TR - Volume de Agressao - Venda"))

    agressor_dom = None
    flow_bias = None

    imbalance = None
    if isinstance(delta, (int, float)) and isinstance(buy, (int, float)) and isinstance(sell, (int, float)):
        denom = buy + sell
        if denom:
            imbalance = delta / denom

    # Agressor dominante
    if isinstance(buy, (int, float)) and isinstance(sell, (int, float)):
        if buy > sell:
            agressor_dom = 1
        elif sell > buy:
            agressor_dom = -1
        else:
            agressor_dom = 0

    # Flow bias e pressão (sob nosso controle)
    if isinstance(delta, (int, float)) and isinstance(bar_dir_norm, (int, float)):
        flow_bias = delta * bar_dir_norm

    pressure = flow_bias if isinstance(flow_bias, (int, float)) else None

    flow = {
        "window": {
            "delta": delta,
            "buy": buy,
            "sell": sell,
            "imbalance": imbalance,
            "pressure": pressure,
            "flow_bias": flow_bias,
        },
        "micro": {
            "agressor_dom": agressor_dom,
            "tick_dir_proxy": tick_dir_proxy,
        },
        "vol": {
            "intra": vol_intra,
            "rel": vol_rel,
        },
    }

    # ----- Trend -----
    bookpack = feed.get("BookPack") or {}
    bpi = None
    if isinstance(bookpack, dict):
        bpi = _as_float(bookpack.get("bpi"))

    trend = {
        "bpi": bpi,
        "bar_dir": bar_dir,
        "bar_dir_norm": bar_dir_norm,
    }

    # ----- Structure -----
    open_interest = _as_int(feed.get("Cont. Abertos"))
    pct_month = _as_float(feed.get("Mes"))

    structure = {
        "open_interest": open_interest,
        "pct_month": pct_month,
    }

    state: dict = {
        "price": price,
        "flow": flow,
        "trend": trend,
        "structure": structure,
    }

    # Tendência de open interest baseada na janela recente (Redis history)
    oi_trend = compute_open_interest_trend(ticker, window_minutes=5)

    derived = build_derived_state(
        price=price,
        flow=flow,
        trend=trend,
        structure=structure,
        open_interest_trend=oi_trend,
        context={"timestamp": ts_iso},
    )

    snapshot = {
        "timestamp": ts_iso,
        "schema_version": SCHEMA_VERSION,
        "ticker": ticker,
        "feed": feed,
        "state": state,
        "derived": derived,
        "_ts": server_now.timestamp(),
    }

    return snapshot


def _maybe_start_persist_thread() -> None:
    """
    Opcionalmente inicia o loop de persistência em SQLite em background,
    para evitar precisar rodar outro executável separado.

    Controlado pela variável de ambiente ENABLE_SQLITE_PERSIST (default: 1).
    """
    enabled = os.getenv("ENABLE_SQLITE_PERSIST", "1")
    if enabled not in {"1", "true", "True"}:
        print("[main] Persistência SQLite desabilitada (ENABLE_SQLITE_PERSIST).")
        return

    thread = threading.Thread(target=run_persist_loop, daemon=True)
    thread.start()
    print("[main] Thread de persistência SQLite iniciada em background.")


def _maybe_start_interactive_llm() -> bool:
    """
    Opcional: modo operador para disparar análises LLM sob demanda (ENTER).

    Se ENABLE_INTERACTIVE_LLM=1:
    - o loop de coleta roda em background
    - o thread principal fica esperando input (ENTER) e executa um ciclo de análise
      (mesma lógica do `temporal_observer_cli.py`)
    """
    enabled = os.getenv("ENABLE_INTERACTIVE_LLM", "0")
    if enabled not in {"1", "true", "True"}:
        return False

    if not sys.stdin.isatty():
        raise RuntimeError("ENABLE_INTERACTIVE_LLM requer stdin TTY (terminal interativo).")

    def _interactive_loop() -> None:
        from datetime import timezone

        from llm_analyzer import run_llm_analyzer
        from temporal_observer_cli import (
            MICRO_FRAMES,
            build_llm_input,
            fetch_agent_context,
            fetch_micro_frames,
            print_terminal_dashboard,
        )

        output_dir = os.getenv("OUTPUT_DIR", "out")
        llm_input_dir = os.path.join(output_dir, "llm_input")
        temporal_observer_dir = os.path.join(output_dir, "temporal_observer")
        os.makedirs(llm_input_dir, exist_ok=True)
        os.makedirs(temporal_observer_dir, exist_ok=True)

        print("\n[main] Interactive LLM enabled. Press ENTER to run analysis (Ctrl+C to exit).")
        while True:
            try:
                cmd = input()
            except KeyboardInterrupt:
                print("\n[main] Ctrl+C received. Exiting.")
                return
            except EOFError:
                return

            if cmd.strip():
                print("[main] Unknown input. Press ENTER to run (Ctrl+C to exit).")
                continue

            try:
                agent_ctx = fetch_agent_context()
                micro_frames = fetch_micro_frames(MICRO_FRAMES)
                llm_input = build_llm_input(agent_ctx, micro_frames)

                ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
                llm_path = os.path.join(llm_input_dir, f"llm_input_{ticker}_{ts}.json")
                with open(llm_path, "w", encoding="utf-8") as f:
                    json.dump(llm_input, f, ensure_ascii=False, indent=2)

                analysis = run_llm_analyzer(llm_input)
                out_path = os.path.join(temporal_observer_dir, f"temporal_observer_{ticker}_{ts}.json")
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump(analysis, f, ensure_ascii=False, indent=2)

                print_terminal_dashboard(analysis, llm_input)
                print(f"[main] LLM analysis saved: {out_path}")
            except Exception as exc:  # noqa: BLE001
                print(f"[main][ERROR] interactive LLM failed: {exc}")
        # Se sair (EOF), apenas encerra o modo operador.

    # Coleta em background; input no thread principal (mais confiável que input() em thread).
    collector = threading.Thread(target=run_loop, args=(15,), daemon=True)
    collector.start()
    _interactive_loop()
    return True


def run_loop(interval_seconds: int = 30) -> None:
    """Loop principal: coleta dados a cada 30s e persiste no Redis."""
    print(f"Iniciando loop de coleta para {ticker} (intervalo {interval_seconds}s)")

    while True:
        now = datetime.now()

        # Timestamp anterior usado para detecção de fechamento de candle (via Redis).
        key = f"last_timestamp:{ticker}"
        prev_ts_raw = redis_writer.r.get(key)
        prev_ts: datetime | None = None
        if prev_ts_raw:
            # redis-py pode retornar bytes ou str dependendo da config
            if isinstance(prev_ts_raw, bytes):
                try:
                    prev_ts_raw = prev_ts_raw.decode("utf-8")
                except Exception:
                    prev_ts_raw = None
            if isinstance(prev_ts_raw, str):
                try:
                    prev_ts = datetime.fromisoformat(prev_ts_raw)
                except ValueError:
                    prev_ts = None

        feed: dict = {}
        for nome, codigo in FIELDS.items():
            try:
                valor = client.get_market_data(ticker, codigo)
            except ProfitAPIError as exc:
                valor = f"Erro: {exc}"
            feed[nome] = valor

        snapshot = build_snapshot(feed, now)
        #print(json.dumps(snapshot, ensure_ascii=False, indent=2))
        # print("\n\n---------------------------------------------------------")
        # print(snapshot)

        try:
            redis_writer.write_snapshot(
                ticker=ticker,
                feed=snapshot["feed"],
                state=snapshot["state"],
                derived=snapshot["derived"],
                ts=snapshot.get("_ts"),
            )
            # --- NEW: Enrich state with window engine ---
            try:
                from window_engine import MarketWindowEngine

                engine = MarketWindowEngine(redis_writer.r, ticker)
                enriched = engine.build_enriched_state()

                # salva o pacote completo para o orquestrador/agents
                redis_writer.r.set(f"agent_context:{ticker}", json.dumps(enriched))

                # debug opcional
                #print("\n[MarketWindowEngine] enriched_state gerado → agent_context\n")
                #print(json.dumps(enriched, ensure_ascii=False, indent=2))
            except Exception as exc:
                print(f"[WARN] MarketWindowEngine falhou: {exc}")

        except Exception as exc:  # noqa: BLE001
            print(f"[WARN] Falha ao salvar snapshot no Redis: {exc}")

        # Atualiza o timestamp anterior do candle no Redis
        try:
            redis_writer.r.set(key, now.isoformat(timespec="seconds"))
        except Exception as exc:  # noqa: BLE001
            print(f"[WARN] Falha ao atualizar last_timestamp no Redis: {exc}")

        time.sleep(interval_seconds)


if __name__ == "__main__":
    _maybe_start_persist_thread()
    if _maybe_start_interactive_llm():
        raise SystemExit(0)
    run_loop(15)
    
