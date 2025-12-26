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
        Cliente para a API RTD do Profit.

        - Se `base_url` não for informado, usa a variável de ambiente
          RTD_BASE_URL (carregada do .env se necessário).
          Lança erro se não estiver configurada.
        """
        if base_url is None:
            base_url = get_rtd_base_url()

        self.base_url = str(base_url).rstrip("/")

    def _parse_number(self, raw: str) -> Any:
        """
        Converte strings numéricas no formato PT-BR
        (pontos como milhar, vírgula como decimal) para float.
        Se não conseguir converter, devolve o valor original sem alterar,
        preservando o espelho do feed.
        """
        if not isinstance(raw, str):
            return raw

        num = normalize_ptbr_number(raw)
        return raw if num is None else num

    def _parse_fluxo30s(self, value: str) -> Dict[str, Any]:
        """
        Converte o campo 101_Fluxo30s_Std em um dicionário estruturado.

        Exemplo bruto:
        "20.474,00 1.218.097,00 1.197.623,00 -460.432,00"

        Mapeamos como:
        - agr_delta : delta de agressão
        - agr_buy   : volume agressor comprador
        - agr_sell  : volume agressor vendedor
        - trades    : negócios na barra (~30s)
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
        Converte o campo 101_FluxoPack em um dicionário estruturado.

        Série (ver fluxopack.md):
        - 1: agrBuyVol  (volume agressor comprador)
        - 2: agrSellVol (volume agressor vendedor)
        - 3: agrDelta   (diferença compra - venda)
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
        Converte o campo 101_MicroPack em um dicionário estruturado.

        Série (ver micropack.md):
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
        Converte o campo 101_TradesPack em um dicionário estruturado.

        Série (ver tradespack.md):
        - 1: tradesBar     (negócios na barra)
        - 2: avgTradeSize  (tamanho médio)
        - 3: agrRate       (delta de agressão / trades)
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
        Converte o campo 101_DomPack em um dicionário estruturado.

        Série (ver dompack.md):
        - 1: agressorDom (quem domina: comprador/vendedor)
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
        Converte o campo 101_BookPack em um dicionário estruturado.

        Séries (ver bookpack.md):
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
        Converte o campo 101_RTDRaw em um dicionário estruturado.

        Ver nelogica/rtd.md:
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
        Consulta um campo específico do ticker (ex.: ULT, VOL, ABE, 101_RTDRaw).

        Normalização:
        - Se vier JSON no formato {"ticker": "...", "dataType": "...", "value": "..."}
          retorna apenas o campo normalizado "value".
        - Para campos especiais (Fluxo30s, FluxoPack, BookPack, RTDRaw etc.)
          devolve dicionários estruturados.
        """
        url = f"{self.base_url}/api/MarketData/{ticker}/{data_type}"
        #print(f"[ProfitClient] URL {ticker}/{data_type}: {url}")

        # Campos considerados mais sensíveis a oscilações
        # VWAP = "67", TR agressão = "98", "99", "100"
        important_types = {"67", "98", "99", "100"}
        # Para HTTP, ainda diferenciamos (VWAP/TR podem ter mais instabilidade de conexão),
        # mas no nível de conteúdo ("-") tratamos todos os campos de forma robusta.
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

            last_error = f"Erro {resp.status_code}: {resp.text}"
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

            # Instrumentação: loga sempre o valor bruto de qualquer campo
            # print(
            #     f"[ProfitClient] VALUE {ticker}/{data_type} raw={raw_value!r}"
            # )

            # Alguns provedores devolvem "-" como sentinela temporária.
            # Se isso acontecer, tentamos ler o mesmo endpoint algumas
            # vezes até obter um valor efetivo ou esgotar as tentativas.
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

            # Demais campos: tenta converter número PT-BR
            return self._parse_number(raw_value)

        # Caso atípico: resposta JSON sem campo "value"
        print(
            f"[ProfitClient] Unexpected MarketData shape for {ticker}/{data_type}: "
            f"type={type(data).__name__} keys={list(data.keys()) if isinstance(data, dict) else 'n/a'}"
        )
        return data

    def get_quote(self, ticker: str) -> Dict[str, Any]:
        """Retorna alguns campos básicos de mercado de forma estruturada."""

        fields = ["ULT", "VOL", "ABE", "MAX", "MIN", "FEC", "HOR", "DAT"]
        result: Dict[str, Any] = {}

        for f in fields:
            try:
                result[f] = self.get_market_data(ticker, f)
            except ProfitAPIError:
                result[f] = None

        return result
