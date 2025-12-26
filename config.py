import os

_ENV_LOADED = False


def _load_env_from_file() -> None:
    """
    Carrega variáveis do arquivo .env na raiz do projeto, se existir,
    sem sobrescrever variáveis já definidas no ambiente.
    """
    global _ENV_LOADED
    if _ENV_LOADED:
        return

    # Procura .env no diretório do projeto (onde está este arquivo)
    base_dir = os.path.dirname(__file__)
    env_path = os.path.join(base_dir, ".env")

    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, value = line.split("=", 1)
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")
                    if key and key not in os.environ:
                        os.environ[key] = value
        except Exception:
            # Em caso de erro de leitura, seguimos adiante e deixamos
            # o getter falhar de forma explícita depois.
            pass

    _ENV_LOADED = True


def get_ticker() -> str:
    """
    Retorna o ticker configurado via variável de ambiente TICKER
    (carregando do .env local se necessário).

    Lança RuntimeError se não estiver definido, para evitar defaults silenciosos.
    """
    _load_env_from_file()
    ticker = os.getenv("TICKER")
    if not ticker:
        raise RuntimeError("Environment variable TICKER must be set in .env")
    return ticker


def get_rtd_base_url() -> str:
    """
    Retorna a URL base do servidor RTD (RTD_BASE_URL),
    carregando do .env local se necessário.

    Lança RuntimeError se não estiver definida.
    """
    _load_env_from_file()
    base_url = os.getenv("RTD_BASE_URL")
    if not base_url:
        raise RuntimeError("Environment variable RTD_BASE_URL must be set in .env")
    return base_url


def get_agent_candle_minutes(default: int = 5) -> int:
    """
    Retorna o timeframe base (em minutos) usado pelo agent_runner
    para acionar a LLM no fechamento de candle.

    - Lido da variável de ambiente AGENT_CANDLE_MINUTES.
    - Se não definido, usa o default (5 minutos).
    - Se definido com valor inválido (não inteiro ou <= 0), falha explicitamente.
    """
    _load_env_from_file()
    raw = os.getenv("AGENT_CANDLE_MINUTES")
    if raw is None or raw == "":
        return default

    try:
        value = int(raw)
    except ValueError as exc:  # noqa: BLE001
        raise RuntimeError("AGENT_CANDLE_MINUTES must be an integer (minutes).") from exc

    if value <= 0:
        raise RuntimeError("AGENT_CANDLE_MINUTES must be > 0.")

    return value
