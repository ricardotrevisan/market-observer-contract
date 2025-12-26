from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from llm_client import LLMClient, OpenAIChatLLM


CANONICAL_OUTPUT_SCHEMA = """{
  "regime_read": "trending | ranging | transitioning | unclear",

  "dominant_force": "buyers | sellers | balanced",

  "behavior_summary": {
    "flow_vs_price": "aligned | divergent | mixed",
    "effort_vs_result": "efficient | inefficient | mixed",
    "persistence": "high | medium | low"
  },

  "bias_assessment": {
    "primary_bias": "continuation | reversion | no_trade",
    "confidence": "low | medium | high",
    "time_horizon": "micro | short | session"
  },

  "risk_posture": {
    "risk_level": "low | medium | high",
    "fragility": "none | potential | elevated",
    "notes": "free text, short"
  },

  "invalidation_conditions": [
    "textual condition 1",
    "textual condition 2"
  ],

  "observer_notes": [
    "concise insight 1",
    "concise insight 2"
  ]
}"""


ANALYZER_SYSTEM_PROMPT = """You are a market observer.
Analyze the provided temporal market data.

Hard rules:
- Do not suggest entries, exits, prices, levels, or trade sizes.
- Do not give explicit actions (buy/sell/hold).
- Focus only on structural behavior, persistence, and change.
- Do not add any fields outside the requested schema.
- Return ONLY valid JSON (no markdown).

Interpretation rules:
- Use "transitioning" only when regime signals conflict across windows
  (e.g., macro window indicates ranging while micro window shows trending behavior).
- Use "balanced" for dominant_force only when buy/sell pressure and price response
  are symmetric or neutral across windows.
- Use "mixed" in behavior fields only when the interpretation differs materially
  between time windows (e.g., inefficient in 3m but efficient in 15m).

Data semantics (important):
- Each frame contains micro/event-level fields and should not be treated as aggregated candles.
- `trend.bar_dir` and `trend.bar_dir_norm` are micro/event-level measures (per-frame),
  not directly comparable to window aggregates like `windows.*` metrics.
- When reasoning across time horizons, avoid mixing event-level `trend.*`
  with window-level aggregates as if they were the same unit; use window-level summaries.
"""


ANALYZER_USER_PROMPT = """Analyze this temporal market dataset.

Return your analysis strictly in the following JSON schema:
{schema}

TEMPORAL_DATA_JSON:
"""



_REGIME_ALLOWED = {"trending", "ranging", "transitioning", "unclear"}
_FORCE_ALLOWED = {"buyers", "sellers", "balanced"}
_FLOW_VS_PRICE_ALLOWED = {"aligned", "divergent", "mixed"}
_EFFORT_VS_RESULT_ALLOWED = {"efficient", "inefficient", "mixed"}
_PERSISTENCE_ALLOWED = {"high", "medium", "low"}
_PRIMARY_BIAS_ALLOWED = {"continuation", "reversion", "no_trade"}
_CONF_ALLOWED = {"low", "medium", "high"}
_HORIZON_ALLOWED = {"micro", "short", "session"}
_RISK_ALLOWED = {"low", "medium", "high"}
_FRAGILITY_ALLOWED = {"none", "potential", "elevated"}


def _extract_json_object(text: Any) -> Optional[str]:
    if not isinstance(text, str):
        return None
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    return text[start : end + 1]


def _norm_text(value: Any, *, max_len: int = 220) -> str:
    if not isinstance(value, str):
        return ""
    s = " ".join(value.strip().split())
    return s[:max_len]


def _require_keys(d: Dict[str, Any], keys: List[str], *, context: str) -> None:
    missing = [k for k in keys if k not in d]
    if missing:
        raise ValueError(f"Missing keys in {context}: {missing}")


def _validate_choice(value: Any, allowed: set[str], *, field: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{field} must be a string")
    v = value.strip().lower()
    if v not in allowed:
        raise ValueError(f"{field} must be one of {sorted(allowed)} (got {value!r})")
    return v


def _validate_list_of_text(value: Any, *, field: str, max_items: int = 6, max_len: int = 220) -> List[str]:
    if not isinstance(value, list):
        raise TypeError(f"{field} must be a list of strings")
    out: List[str] = []
    for item in value:
        if not isinstance(item, str):
            raise TypeError(f"{field} must be a list of strings")
        s = _norm_text(item, max_len=max_len)
        if not s:
            raise ValueError(f"{field} entries must be non-empty strings")
        out.append(s)
        if len(out) >= max_items:
            break
    return out


def _validate_text(value: Any, *, field: str, max_len: int = 220, allow_empty: bool = True) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{field} must be a string")
    s = _norm_text(value, max_len=max_len)
    if not allow_empty and not s:
        raise ValueError(f"{field} must be a non-empty string")
    return s


def _normalize_candidate(candidate: Any) -> Dict[str, Any]:
    if not isinstance(candidate, dict):
        raise TypeError("LLM output must be a JSON object")

    behavior = candidate.get("behavior_summary") if isinstance(candidate.get("behavior_summary"), dict) else {}
    bias = candidate.get("bias_assessment") if isinstance(candidate.get("bias_assessment"), dict) else {}
    risk = candidate.get("risk_posture") if isinstance(candidate.get("risk_posture"), dict) else {}

    _require_keys(
        candidate,
        [
            "regime_read",
            "dominant_force",
            "behavior_summary",
            "bias_assessment",
            "risk_posture",
            "invalidation_conditions",
            "observer_notes",
        ],
        context="root",
    )
    _require_keys(behavior, ["flow_vs_price", "effort_vs_result", "persistence"], context="behavior_summary")
    _require_keys(bias, ["primary_bias", "confidence", "time_horizon"], context="bias_assessment")
    _require_keys(risk, ["risk_level", "fragility", "notes"], context="risk_posture")

    return {
        "regime_read": _validate_choice(candidate.get("regime_read"), _REGIME_ALLOWED, field="regime_read"),
        "dominant_force": _validate_choice(candidate.get("dominant_force"), _FORCE_ALLOWED, field="dominant_force"),
        "behavior_summary": {
            "flow_vs_price": _validate_choice(behavior.get("flow_vs_price"), _FLOW_VS_PRICE_ALLOWED, field="behavior_summary.flow_vs_price"),
            "effort_vs_result": _validate_choice(behavior.get("effort_vs_result"), _EFFORT_VS_RESULT_ALLOWED, field="behavior_summary.effort_vs_result"),
            "persistence": _validate_choice(behavior.get("persistence"), _PERSISTENCE_ALLOWED, field="behavior_summary.persistence"),
        },
        "bias_assessment": {
            "primary_bias": _validate_choice(bias.get("primary_bias"), _PRIMARY_BIAS_ALLOWED, field="bias_assessment.primary_bias"),
            "confidence": _validate_choice(bias.get("confidence"), _CONF_ALLOWED, field="bias_assessment.confidence"),
            "time_horizon": _validate_choice(bias.get("time_horizon"), _HORIZON_ALLOWED, field="bias_assessment.time_horizon"),
        },
        "risk_posture": {
            "risk_level": _validate_choice(risk.get("risk_level"), _RISK_ALLOWED, field="risk_posture.risk_level"),
            "fragility": _validate_choice(risk.get("fragility"), _FRAGILITY_ALLOWED, field="risk_posture.fragility"),
            "notes": _validate_text(risk.get("notes"), field="risk_posture.notes", max_len=220, allow_empty=True),
        },
        "invalidation_conditions": _validate_list_of_text(candidate.get("invalidation_conditions"), field="invalidation_conditions"),
        "observer_notes": _validate_list_of_text(candidate.get("observer_notes"), field="observer_notes"),
    }


@dataclass(frozen=True)
class AnalyzerConfig:
    model: str = "gpt-5-mini"
    temperature: float = 0.0
    max_tokens: int = 420


def run_llm_analyzer(
    llm_input: Dict[str, Any],
    *,
    llm: Optional[LLMClient] = None,
    config: Optional[AnalyzerConfig] = None,
) -> Dict[str, Any]:
    """
    Consumes the temporal view llm_input and produces a canonical, non-trading read.

    Controlled by:
    - OPENAI_API_KEY (required for LLM calls)
    - LLM_ANALYZER_MODEL (optional)
    """
    if config is None:
        config = AnalyzerConfig(
            model=os.getenv("AGENT_MODEL", "gpt-5-mini"),
            temperature=0.0,
            max_tokens=420,
        )

    if llm is None:
        llm = OpenAIChatLLM(model=config.model)
    try:
        raw = llm.generate(
            system=ANALYZER_SYSTEM_PROMPT,
            user=ANALYZER_USER_PROMPT.format(schema=CANONICAL_OUTPUT_SCHEMA)
            + json.dumps(llm_input, ensure_ascii=False),
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )
        # print(f"LLM raw: {raw}")
        json_text = _extract_json_object(raw)
        if not json_text:
            raise ValueError("LLM response does not contain a JSON object")
        parsed = json.loads(json_text)
        return _normalize_candidate(parsed)
    except Exception as exc:
        raise RuntimeError(f"LLM analyzer failed (strict): {exc}") from exc


def _parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run LLM analyzer on a temporal llm_input JSON.")
    p.add_argument("--in", dest="in_path", required=True, help="Path to llm_input_*.json")
    p.add_argument("--out", dest="out_path", required=False, help="Path to write analysis JSON")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = _parse_args(argv)
    with open(args.in_path, "r", encoding="utf-8") as f:
        llm_input = json.load(f)

    try:
        analysis = run_llm_analyzer(llm_input)
    except Exception as exc:
        print(f"[ERROR] {exc}")
        return 1

    out_path = args.out_path
    if not out_path:
        base = os.path.basename(args.in_path)
        out_name = base.replace("llm_input_", "temporal_observer_")
        if out_name == base:
            out_name = f"{base}.analysis.json"
        out_path = os.path.join(os.getenv("OUTPUT_DIR", "out"), "temporal_observer", out_name)

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(analysis, f, ensure_ascii=False, indent=2)

    print(f"[OK] analysis saved to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
