import json
import time
from dataclasses import dataclass
from datetime import datetime, date
from typing import Any, Dict, List, Optional

from redis import Redis


@dataclass
class WindowSpec:
    name: str
    length_sec: int


WINDOW_SPECS = [
    WindowSpec(name="30s", length_sec=30),
    WindowSpec(name="3m", length_sec=180),
    WindowSpec(name="5m", length_sec=300),
]


REGIME_TO_SETUPS: Dict[str, Dict[str, Any]] = {
    "ranging": {
        "allowed": ["reversion", "absorption"],
        "discouraged": ["momentum", "breakout"],
        "absorption_pressure_max": 300.0,
    },
    "neutral": {
        "allowed": ["reversion", "absorption"],
        "discouraged": ["momentum", "breakout"],
        "absorption_pressure_max": 250.0,
    },
    "trending_up": {
        "allowed": ["momentum", "breakout"],
        "discouraged": ["reversion", "absorption"],
        "absorption_pressure_max": 80.0,
    },
    "trending_down": {
        "allowed": ["momentum", "breakout"],
        "discouraged": ["reversion", "absorption"],
        "absorption_pressure_max": 80.0,
    },
    "unknown": {
        "allowed": ["momentum", "reversion", "breakout", "absorption"],
        "discouraged": [],
        "absorption_pressure_max": 200.0,
    },
}


ABSORPTION_PRESSURE_MAX = 200.0


def _safe_number(value: Any) -> Optional[float]:
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _compute_day_bias(day_ctx: Dict[str, Any]) -> str:
    delta_day = _safe_number(day_ctx.get("delta_day"))
    range_pos = _safe_number(day_ctx.get("day_range_pos"))

    if delta_day is None:
        return "neutral"

    abs_delta = abs(delta_day)

    if abs_delta >= 0.6:
        return "long" if delta_day > 0 else "short"

    if abs_delta >= 0.3 and range_pos is not None:
        if delta_day > 0 and range_pos > 0.5:
            return "long"
        if delta_day < 0 and range_pos < 0.5:
            return "short"

    return "neutral"


class MarketWindowEngine:
    def __init__(
        self,
        redis_client: Redis,
        ticker: str,
        history_max_fetch: int = 200,
        now_provider=time.time,
    ):
        self.r = redis_client
        self.ticker = ticker
        self.history_key = f"history:{ticker}"
        self.state_key = f"state:{ticker}:latest"
        self.derived_key = f"derived:{ticker}:latest"
        self.history_max_fetch = history_max_fetch
        self.now_provider = now_provider

    @staticmethod
    def _safe_float(x: Any) -> Optional[float]:
        try:
            if x is None:
                return None
            return float(x)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _get_ts(frame: Dict[str, Any]) -> Optional[float]:
        if "ts" in frame and frame["ts"] is not None:
            return float(frame["ts"])
        if "_ts" in frame and frame["_ts"] is not None:
            return float(frame["_ts"])
        return None

    @staticmethod
    def _extract_point(frame: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        try:
            if "state" in frame:
                state = frame["state"]
                price = state["price"]
                flow = state["flow"]
                trend = state["trend"]
            else:
                price = frame.get("price") or {}
                flow = frame.get("flow") or {}
                trend = frame.get("trend") or {}

            flow_window = {}
            flow_micro = {}
            flow_vol = {}

            if isinstance(flow, dict) and any(k in flow for k in ("window", "micro", "vol")):
                flow_window = flow.get("window") or {}
                flow_micro = flow.get("micro") or {}
                flow_vol = flow.get("vol") or {}
            elif isinstance(flow, dict):
                flow_window = flow

            ts = MarketWindowEngine._get_ts(frame)
            if ts is None:
                return None

            last = MarketWindowEngine._safe_float(price.get("last"))
            delta = MarketWindowEngine._safe_float(flow_window.get("delta"))

            if last is None or delta is None:
                return None

            return {
                "ts": ts,
                "last": last,
                "delta": delta,
                "agressor": MarketWindowEngine._safe_float(flow_micro.get("agressor_dom")),
                "flow_bias": MarketWindowEngine._safe_float(flow_window.get("flow_bias")),
                "pressure": MarketWindowEngine._safe_float(flow_window.get("pressure")),
                "tick_dir": MarketWindowEngine._safe_float(flow_micro.get("tick_dir_proxy")),
                "bpi": MarketWindowEngine._safe_float(trend.get("bpi")),
                "vol_intra": MarketWindowEngine._safe_float(flow_vol.get("intra")),
            }
        except Exception:
            return None

    def _load_recent_history(self) -> List[Dict[str, Any]]:
        raw_items = self.r.lrange(self.history_key, -self.history_max_fetch, -1)
        frames: List[Dict[str, Any]] = []

        for raw in raw_items:
            try:
                if isinstance(raw, bytes):
                    raw = raw.decode("utf-8")
                frames.append(json.loads(raw))
            except Exception:
                continue

        frames.sort(key=lambda f: self._get_ts(f) or 0.0)
        return frames

    def _load_intraday_frames(self, frames: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        frames = frames[-2000:]
        today = datetime.now().date()
        out: List[Dict[str, Any]] = []

        for fr in frames:
            ts = self._get_ts(fr)
            if ts is None:
                continue
            if datetime.fromtimestamp(ts).date() == today:
                out.append(fr)

        return out

    def _build_window_points(self, frames: List[Dict[str, Any]], length_sec: int) -> List[Dict[str, Any]]:
        if not frames:
            return []

        now_ts = self._get_ts(frames[-1]) or self.now_provider()
        cutoff = now_ts - length_sec

        pts: List[Dict[str, Any]] = []
        for fr in frames:
            ts = self._get_ts(fr)
            if ts is None or ts < cutoff:
                continue
            pt = self._extract_point(fr)
            if pt:
                pts.append(pt)

        return pts

    @staticmethod
    def _window_stats(points: List[Dict[str, Any]]) -> Dict[str, Any]:
        if len(points) < 2:
            return {"count": len(points)}

        first, last = points[0], points[-1]
        prices = [p["last"] for p in points]
        deltas = [p["delta"] for p in points]

        price_change = last["last"] - first["last"]
        price_change_pct = price_change / first["last"] if first["last"] else None

        delta_sum = sum(deltas)
        delta_mean = delta_sum / len(deltas)

        effort_vs_result = abs(delta_sum) / abs(price_change) if price_change else None

        return {
            "count": len(points),
            "price_change": price_change,
            "price_change_pct": price_change_pct,
            "delta_sum": delta_sum,
            "delta_mean": delta_mean,
            "effort_vs_result": effort_vs_result,
        }

    @staticmethod
    def _compute_signals(w3m: Dict[str, Any], w5m: Dict[str, Any]) -> Dict[str, Any]:
        price_momentum_fast = w3m.get("price_change_pct")
        price_momentum_slow = w5m.get("price_change_pct")
        price_curvature = (
            price_momentum_fast - price_momentum_slow
            if price_momentum_fast is not None and price_momentum_slow is not None
            else None
        )

        flow_delta_fast = w3m.get("delta_mean")
        flow_delta_slow = w5m.get("delta_mean")
        flow_curvature = (
            flow_delta_fast - flow_delta_slow
            if flow_delta_fast is not None and flow_delta_slow is not None
            else None
        )

        regime_macro = "unknown"
        if price_momentum_slow is not None:
            if price_momentum_slow > 0.001:
                regime_macro = "trending_up"
            elif price_momentum_slow < -0.001:
                regime_macro = "trending_down"
            else:
                regime_macro = "ranging"

        return {
            "price_momentum_fast": price_momentum_fast,
            "price_momentum_slow": price_momentum_slow,
            "price_curvature": price_curvature,
            "flow_delta_fast": flow_delta_fast,
            "flow_delta_slow": flow_delta_slow,
            "flow_curvature": flow_curvature,
            "regime_macro_5m": regime_macro,
        }

    def build_enriched_state(self) -> Dict[str, Any]:
        raw_state = self.r.get(self.state_key)
        raw_derived = self.r.get(self.derived_key)

        state = json.loads(raw_state) if raw_state else {}
        derived = json.loads(raw_derived) if raw_derived else {}

        frames = self._load_recent_history()
        intraday = self._load_intraday_frames(frames)

        windows: Dict[str, Any] = {}
        points: Dict[str, List[Dict[str, Any]]] = {}

        for spec in WINDOW_SPECS:
            pts = self._build_window_points(frames, spec.length_sec)
            points[spec.name] = pts
            windows[spec.name] = self._window_stats(pts)

        w3m = windows.get("3m", {})
        w5m = windows.get("5m", {})

        signals = self._compute_signals(w3m, w5m)

        regime_macro = signals["regime_macro_5m"]
        regime_micro = derived.get("market_regime", "unknown")
        signals["regime_micro"] = regime_micro

        count = w5m.get("count", 0) or 0
        if count >= 6:
            regime_confidence = 1.0
        elif count >= 4:
            regime_confidence = 0.75
        elif count >= 3:
            regime_confidence = 0.6
        else:
            regime_confidence = 0.4

        regime_cfg = REGIME_TO_SETUPS.get(regime_macro, REGIME_TO_SETUPS["unknown"])
        allowed = list(regime_cfg["allowed"])
        discouraged = list(regime_cfg["discouraged"])

        flow_curvature = signals.get("flow_curvature")
        absorption_signal = derived.get("absorption_signal")
        agressor_pressure = derived.get("agressor_pressure")
        pressure_max = regime_cfg.get("absorption_pressure_max", ABSORPTION_PRESSURE_MAX)

        absorption_block_reason = None
        if not isinstance(flow_curvature, (int, float)):
            absorption_block_reason = "MISSING_FLOW_CURVATURE"
        elif flow_curvature < 0:
            absorption_block_reason = "NEGATIVE_FLOW_CURVATURE"
        elif absorption_signal != 1:
            absorption_block_reason = "MICRO_ABSORPTION_NOT_CONFIRMED"
        elif agressor_pressure is not None and abs(float(agressor_pressure)) > pressure_max:
            absorption_block_reason = "EXCESSIVE_AGGRESSOR_PRESSURE"

        if absorption_block_reason and "absorption" in allowed:
            allowed.remove("absorption")
            discouraged.append("absorption")

        return {
            "ticker": self.ticker,
            "ts": self._get_ts(frames[-1]) if frames else None,
            "timestamp": datetime.fromtimestamp(self._get_ts(frames[-1])).isoformat() if frames else None,
            "state": state,
            "derived": derived,
            "windows": windows,
            "signals": signals,
            "regime_context": {
                "regime": regime_macro,
                "regime_confidence": regime_confidence,
                "allowed_setups": allowed,
                "discouraged_setups": discouraged,
                "absorption_block_reason": absorption_block_reason,
            },
        }
