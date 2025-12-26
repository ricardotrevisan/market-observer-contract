from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol

from openai import OpenAI
from extreme_validator import extreme_validator, ExtremeValidatorConfig


# ============================================================
# LLM INTERFACE (plug-in) + OpenAI client helper
# ============================================================
class LLMClient(Protocol):
    def generate(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.1,
        max_tokens: int = 240,
    ) -> str: ...


_openai_client: Optional[OpenAI] = None


def _load_api_key() -> Optional[str]:
    """
    Busca OPENAI_API_KEY no ambiente ou, em último caso,
    tenta carregar do arquivo .env na raiz do projeto.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        return api_key

    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, value = line.split("=", 1)
                    if key.strip() == "OPENAI_API_KEY":
                        value = value.strip().strip('"').strip("'")
                        os.environ["OPENAI_API_KEY"] = value
                        return value
        except Exception:
            return None

    return None


def _get_openai_client() -> Optional[OpenAI]:
    global _openai_client
    if _openai_client is not None:
        return _openai_client

    api_key = _load_api_key()
    if not api_key:
        return None

    _openai_client = OpenAI(api_key=api_key)
    return _openai_client


class OpenAIChatLLM:
    """
    Implementação concreta de LLMClient usando OpenAI Chat Completions,
    seguindo o padrão já usado em agent.py.
    """

    def __init__(self, model: str) -> None:
        self.model = model

    def generate(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 1.0,
        max_tokens: int = 240,
    ) -> str:
        client = _get_openai_client()
        if client is None:
            raise RuntimeError("OPENAI_API_KEY não encontrado para Top Specialist.")

        # Usamos o mesmo padrão do agent.py:
        # nenhum parâmetro extra além de model + messages.
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        
        # from pprint import pprint
        # pprint([
        #         {"role": "system", "content": system},
        #         {"role": "user", "content": user},
        #     ])
        choice = response.choices[0].message
        print(f"----> {choice}")
        return str(getattr(choice, "content", "")).strip()


