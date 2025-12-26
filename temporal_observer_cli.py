import json
import os
import redis
from typing import Dict, List
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from llm_analyzer import run_llm_analyzer

# ---------------------------------------------------------------------
# Configuração
# ---------------------------------------------------------------------
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))

TICKER = os.getenv("TICKER", "WDOFUT_F_0")

HISTORY_KEY = f"history:{TICKER}"
AGENT_CONTEXT_KEY = f"agent_context:{TICKER}"

SAMPLING_SECONDS = 15
MICRO_FRAMES = 8  # apenas microtempo (15s)

OUTPUT_DIR = os.getenv("OUTPUT_DIR", "out")
LLM_INPUT_DIR = os.path.join(OUTPUT_DIR, "llm_input")
TEMPORAL_OBSERVER_DIR = os.path.join(OUTPUT_DIR, "temporal_observer")

r = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    db=REDIS_DB,
    decode_responses=True
)

# ---------------------------------------------------------------------
# Redis fetchers
# ---------------------------------------------------------------------
def fetch_agent_context() -> Dict:
    raw = r.get(AGENT_CONTEXT_KEY)
    if not raw:
        raise RuntimeError("agent_context não encontrado no Redis")
    return json.loads(raw)


def fetch_micro_frames(n: int) -> List[Dict]:
    raw = r.lrange(HISTORY_KEY, -n, -1)
    frames: List[Dict] = []

    for x in raw:
        try:
            frames.append(json.loads(x))
        except Exception:
            continue

    return frames


# ---------------------------------------------------------------------
# LLM input builder (VERSÃO FINAL)
# ---------------------------------------------------------------------
def build_llm_input(agent_ctx: Dict, micro_frames: List[Dict]) -> Dict:
    return {
        "ticker": agent_ctx["ticker"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sampling_seconds": SAMPLING_SECONDS,

        # -------------------------
        # CONTEXTO (macro governado)
        # -------------------------
        "context": {
            "purpose": "structural context / regime",
            "regime_context": agent_ctx["regime_context"],
            "state": {
                "price": agent_ctx["state"]["price"],
                "structure": agent_ctx["state"]["structure"],
            },
            "windows": {
                "3m": agent_ctx["windows"].get("3m"),
                "5m": agent_ctx["windows"].get("5m"),
            },
            "signals": {
                "regime_macro_5m": agent_ctx["signals"].get("regime_macro_5m"),
                "regime_micro": agent_ctx["signals"].get("regime_micro"),
            },
        },

        # -------------------------
        # FOCO (operacional – 5m)
        # -------------------------
        "focus": {
            "window": "5m",
            "purpose": "current behavior / dominant force",
            "window_stats": agent_ctx["windows"].get("5m"),
            "signals": {
                "price_curvature": agent_ctx["signals"].get("price_curvature"),
                "flow_curvature": agent_ctx["signals"].get("flow_curvature"),
            },
        },

        # -------------------------
        # RECENTE (micro – 15s)
        # -------------------------
        "recent": {
            "window": "15s",
            "purpose": "micro change / inflection detection",
            "frames": micro_frames,
        },
    }


# ---------------------------------------------------------------------
# Terminal dashboard (INALTERADO)
# ---------------------------------------------------------------------
def print_terminal_dashboard(analysis: dict, llm_input: dict) -> None:
    analysis["ticker"] = llm_input["ticker"]
    analysis["generated_at"] = datetime.now(
        ZoneInfo("America/Sao_Paulo")
    ).isoformat()
    analysis["sampling_seconds"] = llm_input["sampling_seconds"]

    sep = "─" * 56

    print("\n" + sep)
    print(f" {analysis['ticker']}  |  {analysis['generated_at']}")
    print(sep + "\n")

    print(f" REGIME        : {analysis['regime_read'].upper()}")
    print(f" FORÇA         : {analysis['dominant_force'].upper()}\n")

    bs = analysis["behavior_summary"]
    print(" COMPORTAMENTO")
    print(f"   • Fluxo x Preço      : {bs['flow_vs_price'].upper()}")
    print(f"   • Effort x Result    : {bs['effort_vs_result'].upper()}")
    print(f"   • Persistência       : {bs['persistence'].upper()}\n")

    ba = analysis["bias_assessment"]
    print(" VIÉS DE TRADE")
    print(f"   • Bias               : {ba['primary_bias'].upper()}")
    print(f"   • Horizonte          : {ba['time_horizon'].upper()}")
    print(f"   • Confiança          : {ba['confidence'].upper()}\n")

    rp = analysis["risk_posture"]
    print(" RISCO")
    print(f"   • Nível              : {rp['risk_level'].upper()}")
    print(f"   • Fragilidade        : {rp['fragility'].upper()}")
    if rp.get("notes"):
        print(f"   • Nota               : {rp['notes']}\n")

    print(" INVALIDAÇÕES")
    for cond in analysis["invalidation_conditions"]:
        print(f"   - {cond}")

    print("\n OBSERVER NOTES")
    for note in analysis["observer_notes"]:
        print(f"   • {note}")

    print("\n" + sep + "\n")


# ---------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------
if __name__ == "__main__":
    os.makedirs(LLM_INPUT_DIR, exist_ok=True)
    os.makedirs(TEMPORAL_OBSERVER_DIR, exist_ok=True)

    agent_ctx = fetch_agent_context()
    micro_frames = fetch_micro_frames(MICRO_FRAMES)

    llm_input = build_llm_input(agent_ctx, micro_frames)

    print("[OK] hierarchical timeline dataset ready")

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    llm_filename = os.path.join(LLM_INPUT_DIR, f"llm_input_{TICKER}_{ts}.json")

    with open(llm_filename, "w", encoding="utf-8") as f:
        json.dump(llm_input, f, ensure_ascii=False, indent=2)

    print(f"[OK] llm input salvo em {llm_filename}")

    analysis = run_llm_analyzer(llm_input)

    analysis_filename = os.path.join(TEMPORAL_OBSERVER_DIR, f"temporal_observer_{TICKER}_{ts}.json")
    with open(analysis_filename, "w", encoding="utf-8") as f:
        json.dump(analysis, f, ensure_ascii=False, indent=2)

    print_terminal_dashboard(analysis, llm_input)
