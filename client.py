import os
import time
import requests
from typing import Any, Dict, Optional

from number_normalizer import normalize_ptbr_number
from config import get_rtd_base_url


class ProfitAPIError(Exception):
    pass


class ProfitClient:
    def __init__(self, base_url: str | None = None):
        """
        Client for the Profit RTD API.

        - If `base_url` is not provided, uses the RTD_BASE_URL environment variable
          (loaded from .env if needed).
          Raises an error if it's not configured.
        """
        if base_url is None:
            base_url = get_rtd_base_url()

        self.base_url = str(base_url).rstrip("/")

    def _parse_number(self, raw: str) -> Any:
        """
        Converts numeric strings in PT-BR format ('.' as thousands separator,
        ',' as decimal separator) to float.
        If conversion fails, returns the original value unchanged to preserve
        the feed mirror.
        """
        if not isinstance(raw, str):
            return raw

        num = normalize_ptbr_number(raw)
        return raw if num is None else num

    def _parse_fluxo30s(self, value: str) -> Dict[str, Any]:
        """
        Converts the 101_Fluxo30s_Std field into a structured dict.

        Raw example:
        "20.474,00 1.218.097,00 1.197.623,00 -460.432,00"

        Mapped as:
        - agr_delta : aggression delta
        - agr_buy   : aggressive buyer volume
        - agr_sell  : aggressive seller volume
        - trades    : trades in the bar (~30s)
        """
        parts = [p for p in str(value).split() if p]
        nums = [self._parse_number(p) for p in parts]

        while len(nums) < 4:
            nums.append(None)

        return {
            "agr_delta": nums[0],
            "agr_buy": nums[1],
            "agr_sell": nums[2],
            "trades": nums[3],
        }

    def _parse_fluxopack(self, value: str) -> Dict[str, Any]:
        """
        Converts the 101_FluxoPack field into a structured dict.

        Series (see fluxopack.md):
        - 1: agrBuyVol  (aggressive buyer volume)
        - 2: agrSellVol (aggressive seller volume)
        - 3: agrDelta   (buy - sell difference)
        """
        parts = [p for p in str(value).split() if p]
        nums = [self._parse_number(p) for p in parts]
        while len(nums) < 3:
            nums.append(None)

        return {
            "agr_buy_vol": nums[0],
            "agr_sell_vol": nums[1],
            "agr_delta": nums[2],
        }

    def _parse_micropack(self, value: str) -> Dict[str, Any]:
        """
        Converts the 101_MicroPack field into a structured dict.

        Series (see micropack.md):
        - 1: tickDirProxy
        - 2: volIntra
        - 3: volRel
        - 4: barDirNorm
        """
        parts = [p for p in str(value).split() if p]
        nums = [self._parse_number(p) for p in parts]
        while len(nums) < 4:
            nums.append(None)

        return {
            "tick_dir_proxy": nums[0],
            "vol_intra": nums[1],
            "vol_rel": nums[2],
            "bar_dir_norm": nums[3],
        }

    def _parse_tradespack(self, value: str) -> Dict[str, Any]:
        """
        Converts the 101_TradesPack field into a structured dict.

        Series (see tradespack.md):
        - 1: tradesBar     (trades in the bar)
        - 2: avgTradeSize  (average size)
        - 3: agrRate       (aggression delta / trades)
        """
        parts = [p for p in str(value).split() if p]
        nums = [self._parse_number(p) for p in parts]
        while len(nums) < 3:
            nums.append(None)

        return {
            "trades_bar": nums[0],
            "avg_trade_size": nums[1],
            "agr_rate": nums[2],
        }

    def _parse_dompack(self, value: str) -> Dict[str, Any]:
        """
        Converts the 101_DomPack field into a structured dict.

        Series (see dompack.md):
        - 1: agressorDom (who dominates: buyer/seller)
        - 2: flowBias    (agrDelta * barDirNorm)
        """
        parts = [p for p in str(value).split() if p]
        nums = [self._parse_number(p) for p in parts]
        while len(nums) < 2:
            nums.append(None)

        return {
            "agressor_dom": nums[0],
            "flow_bias": nums[1],
        }

    def _parse_bookpack(self, value: str) -> Dict[str, Any]:
        """
        Converts the 101_BookPack field into a structured dict.

        Series (see bookpack.md):
        1: bestBid, 2: bestAsk, 3: bidQtd, 4: askQtd, 5: spread,
        6: totBuy, 7: totSell, 8: buyCnt, 9: sellCnt,
        10: imbalance, 11: depthImb,
        12: deltaBidQtd, 13: deltaAskQtd,
        14: deltaTotBuy, 15: deltaTotSell,
        16: deltaSpread,
        17: pressureIndex,
        18: absorptionBid, 19: absorptionAsk,
        20: pullingBid, 21: addingBid,
        22: pullingAsk, 23: addingAsk,
        24: stepUp, 25: stepDown,
        26: bpi.
        """
        parts = [p for p in str(value).split() if p]
        nums = [self._parse_number(p) for p in parts]
        while len(nums) < 26:
            nums.append(None)

        return {
            "best_bid": nums[0],
            "best_ask": nums[1],
            "bid_qty": nums[2],
            "ask_qty": nums[3],
            "spread": nums[4],
            "total_buy": nums[5],
            "total_sell": nums[6],
            "buy_count": nums[7],
            "sell_count": nums[8],
            "imbalance": nums[9],
            "depth_imbalance": nums[10],
            "delta_bid_qty": nums[11],
            "delta_ask_qty": nums[12],
            "delta_total_buy": nums[13],
            "delta_total_sell": nums[14],
            "delta_spread": nums[15],
            "pressure_index": nums[16],
            "absorption_bid": nums[17],
            "absorption_ask": nums[18],
            "pulling_bid": nums[19],
            "adding_bid": nums[20],
            "pulling_ask": nums[21],
            "adding_ask": nums[22],
            "step_up": nums[23],
            "step_down": nums[24],
            "bpi": nums[25],
        }

    def _parse_rtdraw(self, value: str) -> Dict[str, Any]:
        """
        Converts the 101_RTDRaw field into a structured dict.

        See nelogica/rtd.md:
        - agrBuyVol, agrSellVol, agrDelta
        - barDir, barDirNorm
        - agressorDom, flowBias
        - tickDirProxy
        - volIntra, volRel
        """
        parts = [p for p in str(value).split() if p]
        nums = [self._parse_number(p) for p in parts]
        while len(nums) < 10:
            nums.append(None)

        return {
            "agr_buy_vol": nums[0],
            "agr_sell_vol": nums[1],
            "agr_delta": nums[2],
            "bar_dir": nums[3],
            "bar_dir_norm": nums[4],
            "agressor_dom": nums[5],
            "flow_bias": nums[6],
            "tick_dir_proxy": nums[7],
            "vol_intra": nums[8],
            "vol_rel": nums[9],
        }

    def get_market_data(self, ticker: str, data_type: str) -> Any:
        """
        Queries a specific field for the ticker (e.g., ULT, VOL, ABE, 101_RTDRaw).

        Normalization:
        - If JSON comes in the format {"ticker": "...", "dataType": "...", "value": "..."}
          returns only the normalized "value" field.
        - For special fields (Fluxo30s, FluxoPack, BookPack, RTDRaw, etc.)
          returns structured dicts.
        """
        url = f"{self.base_url}/api/MarketData/{ticker}/{data_type}"
        #print(f"[ProfitClient] URL {ticker}/{data_type}: {url}")

        # Fields considered more sensitive to oscillations
        # VWAP = "67", TR aggression = "98", "99", "100"
        important_types = {"67", "98", "99", "100"}
        # For HTTP, we still differentiate (VWAP/TR may have more connection instability),
        # but at the content level ("-") we treat all fields robustly.
        max_attempts = 5 if data_type in important_types else 3
        last_error: Optional[str] = None

        resp: Optional[requests.Response] = None
        for attempt in range(1, max_attempts + 1):
            try:
                resp = requests.get(url, timeout=4)
                # print(
                #     f"[ProfitClient] {ticker}/{data_type} "
                #     f"attempt={attempt} status={resp.status_code}"
                # )
            except requests.RequestException as exc:
                last_error = f"Request error: {exc}"
                print(
                    f"[ProfitClient] ERROR {ticker}/{data_type} "
                    f"attempt={attempt}: {exc}"
                )
                if attempt < max_attempts:
                    time.sleep(0.2)
                    continue
                raise ProfitAPIError(last_error) from exc

            if resp.status_code == 200:
                break

            last_error = f"Error {resp.status_code}: {resp.text}"
            print(
                f"[ProfitClient] NON-200 {ticker}/{data_type} "
                f"attempt={attempt}: {last_error}"
            )
            if attempt < max_attempts:
                time.sleep(0.2)
                continue
            raise ProfitAPIError(last_error)

        assert resp is not None

        try:
            data = resp.json()
        except Exception as exc:  # noqa: BLE001
            print(
                f"[ProfitClient] JSON parse error for {ticker}/{data_type}: {exc}. "
                f"raw_body={resp.text[:200]!r}"
            )
            return resp.text

        if isinstance(data, dict) and "value" in data:
            raw_value = data["value"]

            # Instrumentation: always log the raw value of any field
            # print(
            #     f"[ProfitClient] VALUE {ticker}/{data_type} raw={raw_value!r}"
            # )

            # Some providers return "-" as a temporary sentinel.
            # If that happens, retry the same endpoint a few times
            # until we get an effective value or exhaust attempts.
            if raw_value in ("-", "", None):
                max_value_attempts = 5
                for val_attempt in range(1, max_value_attempts + 1):
                    try:
                        resp2 = requests.get(url, timeout=4)
                        # print(
                        #     f"[ProfitClient] RETRY_VALUE {ticker}/{data_type} "
                        #     f"attempt={val_attempt} status={resp2.status_code}"
                        # )
                    except requests.RequestException as exc:  # noqa: BLE001
                        print(
                            f"[ProfitClient] ERROR RETRY_VALUE {ticker}/{data_type} "
                            f"attempt={val_attempt}: {exc}"
                        )
                        break

                    if resp2.status_code != 200:
                        continue

                    try:
                        data2 = resp2.json()
                        if isinstance(data2, dict) and "value" in data2:
                            raw2 = data2["value"]
                            # print(
                            #     f"[ProfitClient] VALUE2 {ticker}/{data_type} "
                            #     f"attempt={val_attempt} raw={raw2!r}"
                            # )
                            raw_value = raw2
                            if raw_value not in ("-", "", None):
                                break
                    except Exception as exc:  # noqa: BLE001
                        print(
                            f"[ProfitClient] JSON parse error (retry) for "
                            f"{ticker}/{data_type}: {exc}. "
                            f"raw_body={resp2.text[:200]!r}"
                        )
                    time.sleep(0.2)

            if data_type == "101_Fluxo30s_Std":
                return self._parse_fluxo30s(raw_value)
            if data_type == "101_FluxoPack":
                return self._parse_fluxopack(raw_value)
            if data_type == "101_MicroPack":
                return self._parse_micropack(raw_value)
            if data_type == "101_TradesPack":
                return self._parse_tradespack(raw_value)
            if data_type == "101_DomPack":
                return self._parse_dompack(raw_value)
            if data_type == "101_BookPack":
                return self._parse_bookpack(raw_value)
            if data_type == "101_RTDRaw":
                return self._parse_rtdraw(raw_value)

            # Other fields: try to parse PT-BR number
            return self._parse_number(raw_value)

        # Atypical case: JSON response without a "value" field
        print(
            f"[ProfitClient] Unexpected MarketData shape for {ticker}/{data_type}: "
            f"type={type(data).__name__} keys={list(data.keys()) if isinstance(data, dict) else 'n/a'}"
        )
        return data

    def get_quote(self, ticker: str) -> Dict[str, Any]:
        """Returns some basic market fields in a structured way."""

        fields = ["ULT", "VOL", "ABE", "MAX", "MIN", "FEC", "HOR", "DAT"]
        result: Dict[str, Any] = {}

        for f in fields:
            try:
                result[f] = self.get_market_data(ticker, f)
            except ProfitAPIError:
                result[f] = None

        return result
