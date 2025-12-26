import os

_ENV_LOADED = False


def _load_env_from_file() -> None:
    """
    Loads variables from the project's root .env file (if it exists),
    without overriding variables already set in the environment.
    """
    global _ENV_LOADED
    if _ENV_LOADED:
        return

    # Look for .env in the project directory (where this file lives)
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
            # If reading fails, keep going and let the getter fail explicitly later.
            pass

    _ENV_LOADED = True


def get_ticker() -> str:
    """
    Returns the ticker configured via the TICKER environment variable
    (loading from local .env if needed).

    Raises RuntimeError if not set, to avoid silent defaults.
    """
    _load_env_from_file()
    ticker = os.getenv("TICKER")
    if not ticker:
        raise RuntimeError("Environment variable TICKER must be set in .env")
    return ticker


def get_rtd_base_url() -> str:
    """
    Returns the base URL of the RTD server (RTD_BASE_URL),
    loading from local .env if needed.

    Raises RuntimeError if not set.
    """
    _load_env_from_file()
    base_url = os.getenv("RTD_BASE_URL")
    if not base_url:
        raise RuntimeError("Environment variable RTD_BASE_URL must be set in .env")
    return base_url


def get_agent_candle_minutes(default: int = 5) -> int:
    """
    Returns the base timeframe (in minutes) used by agent_runner
    to trigger the LLM on candle close.

    - Read from the AGENT_CANDLE_MINUTES environment variable.
    - If not set, uses the default (5 minutes).
    - If set to an invalid value (non-integer or <= 0), fails explicitly.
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
