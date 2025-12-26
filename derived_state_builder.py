from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class PriceBlock:
    last: Optional[float]
    bid: Optional[float]
    ask: Optional[float]
    spread: Optional[float]
    dist_to_high: Optional[float]
    dist_to_low: Optional[float]
    dist_to_vwap: Optional[float]


@dataclass
class FlowBlock:
    buy: Optional[float]
    sell: Optional[float]
    delta: Optional[float]
    imbalance: Optional[float]
    agressor_dom: Optional[float]
    flow_bias: Optional[float]
    tick_dir_proxy: Optional[float]
    vol_intra: Optional[float]
    vol_rel: Optional[float]


@dataclass
class TrendBlock:
    bar_dir: Optional[float]
    bar_dir_norm: Optional[float]
    bpi: Optional[float]


@dataclass
class StructureBlock:
    open_interest: Optional[float]
    pct_month: Optional[float]


def _safe_float(x: Any) -> Optional[float]:
    return x if isinstance(x, (int, float)) else None


def _compute_price_to_vwap(price: PriceBlock) -> Optional[float]:
    if price.dist_to_vwap is None:
        return None
    diff = _safe_float(price.dist_to_vwap)
    spread = _safe_float(price.spread) or 0.0
    return diff / (spread + 0.5)


def _compute_micro_trend_strength(flow: FlowBlock, trend: TrendBlock) -> Optional[float]:
    bar_dir_norm = _safe_float(trend.bar_dir_norm)
    tick_dir_proxy = _safe_float(flow.tick_dir_proxy)
    if bar_dir_norm is None or tick_dir_proxy is None:
        return None
    return 0.6 * bar_dir_norm + 0.4 * tick_dir_proxy


def _compute_regime_volatility(flow: FlowBlock) -> Optional[str]:
    vol_rel = _safe_float(flow.vol_rel)
    if vol_rel is None:
        return None
    if vol_rel < 0.005:
        return "LOW"
    if vol_rel <= 0.02:
        return "NORMAL"
    return "HIGH"


def _compute_flow_balance_score(flow: FlowBlock) -> Optional[float]:
    buy = _safe_float(flow.buy)
    sell = _safe_float(flow.sell)
    delta = _safe_float(flow.delta)
    if buy is None or sell is None or delta is None:
        return None
    denom = buy + sell + 1e-9
    return delta / denom


def _compute_agressor_pressure(flow: FlowBlock) -> Optional[float]:
    agressor_dom = _safe_float(flow.agressor_dom)
    delta = _safe_float(flow.delta)
    vol_intra = _safe_float(flow.vol_intra) or 0.0
    if agressor_dom is None or delta is None:
        return None
    denom = max(1.0, abs(vol_intra))
    return agressor_dom * (abs(delta) / denom)


def _compute_absorption_signal(flow_balance_score: Optional[float], trend: TrendBlock) -> Optional[int]:
    bar_dir_norm = _safe_float(trend.bar_dir_norm)
    if bar_dir_norm is None or flow_balance_score is None:
        return None
    if abs(bar_dir_norm) < 0.15 and abs(flow_balance_score) > 0.20:
        return 1
    return 0


def _compute_effort_vs_result(flow: FlowBlock, trend: TrendBlock) -> Optional[float]:
    delta = _safe_float(flow.delta)
    bar_dir = _safe_float(trend.bar_dir)
    if delta is None or bar_dir is None:
        return None
    return abs(delta) / (abs(bar_dir) + 1.0)


def _compute_structural_bias(structure: StructureBlock, open_interest_trend: Optional[str]) -> Optional[str]:
    pct_month = _safe_float(structure.pct_month)
    trend_flag = (open_interest_trend or "").lower()

    if pct_month is None or trend_flag not in {"increasing", "decreasing"}:
        return "neutral"

    if pct_month > 0 and trend_flag == "increasing":
        return "trend_up"
    if pct_month < 0 and trend_flag == "decreasing":
        return "trend_down"
    return "neutral"


def _compute_market_regime(
    regime_volatility: Optional[str],
    bpi: Optional[float],
    micro_trend_strength: Optional[float],
) -> Optional[str]:
    vol = regime_volatility
    bpi_val = _safe_float(bpi)
    micro = _safe_float(micro_trend_strength)

    if vol is None or bpi_val is None or micro is None:
        return None

    if vol == "LOW" and abs(bpi_val) <= 0.1:
        return "compression"
    if vol == "NORMAL" and bpi_val > 0.3:
        return "up-trend"
    if vol == "NORMAL" and bpi_val < -0.3:
        return "down-trend"
    if vol == "HIGH" and micro > 0.6:
        return "momentum"
    if vol == "HIGH" and micro < 0.4:
        return "volatility-noise"

    return "neutral"


def build_derived_state(
    price: Dict[str, Any],
    flow: Dict[str, Any],
    trend: Dict[str, Any],
    structure: Dict[str, Any],
    *,
    open_interest_trend: Optional[str] = None,
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Constrói o derived state conforme docs/derived_state_builder.md.

    Espera dicionários exatamente no formato de state.price, state.flow,
    state.trend, state.structure.
    """
    price_block = PriceBlock(
        last=_safe_float(price.get("last")),
        bid=_safe_float(price.get("bid")),
        ask=_safe_float(price.get("ask")),
        spread=_safe_float(price.get("spread")),
        dist_to_high=_safe_float(price.get("dist_to_high")),
        dist_to_low=_safe_float(price.get("dist_to_low")),
        dist_to_vwap=_safe_float(price.get("dist_to_vwap")),
    )

    grouped_flow = isinstance(flow.get("window"), dict) or isinstance(flow.get("micro"), dict) or isinstance(flow.get("vol"), dict)
    if grouped_flow:
        flow_window: Dict[str, Any] = flow.get("window") if isinstance(flow.get("window"), dict) else {}
        flow_micro: Dict[str, Any] = flow.get("micro") if isinstance(flow.get("micro"), dict) else {}
        flow_vol: Dict[str, Any] = flow.get("vol") if isinstance(flow.get("vol"), dict) else {}
    else:
        # Compatibilidade temporária com o layout antigo (flow flat).
        flow_window = flow
        flow_micro = {}
        flow_vol = {}

    flow_block = FlowBlock(
        buy=_safe_float(flow_window.get("buy")),
        sell=_safe_float(flow_window.get("sell")),
        delta=_safe_float(flow_window.get("delta")),
        imbalance=_safe_float(flow_window.get("imbalance")),
        agressor_dom=_safe_float(flow_micro.get("agressor_dom") if grouped_flow else flow.get("agressor_dom")),
        flow_bias=_safe_float(flow_window.get("flow_bias")),
        tick_dir_proxy=_safe_float(flow_micro.get("tick_dir_proxy") if grouped_flow else flow.get("tick_dir_proxy")),
        vol_intra=_safe_float(flow_vol.get("intra") if grouped_flow else flow.get("vol_intra")),
        vol_rel=_safe_float(flow_vol.get("rel") if grouped_flow else flow.get("vol_rel")),
    )

    trend_block = TrendBlock(
        bar_dir=_safe_float(trend.get("bar_dir")),
        bar_dir_norm=_safe_float(trend.get("bar_dir_norm")),
        bpi=_safe_float(trend.get("bpi")),
    )

    structure_block = StructureBlock(
        open_interest=_safe_float(structure.get("open_interest")),
        pct_month=_safe_float(structure.get("pct_month")),
    )

    price_to_vwap = _compute_price_to_vwap(price_block)
    micro_trend_strength = _compute_micro_trend_strength(flow_block, trend_block)
    regime_volatility = _compute_regime_volatility(flow_block)
    flow_balance_score = _compute_flow_balance_score(flow_block)
    agressor_pressure = _compute_agressor_pressure(flow_block)
    effort_vs_result = _compute_effort_vs_result(flow_block, trend_block)
    structural_bias = _compute_structural_bias(structure_block, open_interest_trend)
    absorption_signal = _compute_absorption_signal(flow_balance_score, trend_block)
    market_regime = _compute_market_regime(regime_volatility, trend_block.bpi, micro_trend_strength)

    return {
        "micro_trend_strength": micro_trend_strength,
        "regime_volatility": regime_volatility,
        "flow_balance_score": flow_balance_score,
        "agressor_pressure": agressor_pressure,
        "absorption_signal": absorption_signal,
        "effort_vs_result": effort_vs_result,
        "structural_bias": structural_bias,
        "market_regime": market_regime,
    }
