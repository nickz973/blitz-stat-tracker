import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def load_dotenv(path: str = ".env") -> None:
    env_path = Path(path)
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


@dataclass(frozen=True)
class Settings:
    app_name: str = "Blitz Stat Tracker"
    app_env: str = "development"
    app_debug: bool = True
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/blitz_stat_tracker"
    redis_url: str = "redis://localhost:6379/0"
    discord_bot_token: str = ""
    discord_guild_id: str = ""
    wargaming_application_id: str = ""
    wargaming_api_base_url: str = "https://api.wotblitz.com/wotb"
    wargaming_cache_ttl_seconds: int = 3600
    replay_storage_path: str = "storage/replays"
    max_replay_upload_bytes: int = 52_428_800
    max_batch_replay_upload_count: int = 16
    replay_processing_mode: str = "queue"
    replay_parser_mode: str = "fake"
    replay_parser_command: str = "wotbreplay-inspector battle-results"
    replay_parser_version: str = ""


@lru_cache
def get_settings() -> Settings:
    load_dotenv()
    return Settings(
        app_name=os.getenv("APP_NAME", Settings.app_name),
        app_env=os.getenv("APP_ENV", Settings.app_env),
        app_debug=_as_bool(os.getenv("APP_DEBUG"), Settings.app_debug),
        api_host=os.getenv("API_HOST", Settings.api_host),
        api_port=int(os.getenv("API_PORT", str(Settings.api_port))),
        database_url=os.getenv("DATABASE_URL", Settings.database_url),
        redis_url=os.getenv("REDIS_URL", Settings.redis_url),
        discord_bot_token=os.getenv("DISCORD_BOT_TOKEN", Settings.discord_bot_token),
        discord_guild_id=os.getenv("DISCORD_GUILD_ID", Settings.discord_guild_id),
        wargaming_application_id=os.getenv(
            "WARGAMING_APPLICATION_ID",
            Settings.wargaming_application_id,
        ),
        wargaming_api_base_url=os.getenv(
            "WARGAMING_API_BASE_URL",
            Settings.wargaming_api_base_url,
        ),
        wargaming_cache_ttl_seconds=int(
            os.getenv(
                "WARGAMING_CACHE_TTL_SECONDS",
                str(Settings.wargaming_cache_ttl_seconds),
            )
        ),
        replay_storage_path=os.getenv("REPLAY_STORAGE_PATH", Settings.replay_storage_path),
        max_replay_upload_bytes=int(
            os.getenv("MAX_REPLAY_UPLOAD_BYTES", str(Settings.max_replay_upload_bytes))
        ),
        max_batch_replay_upload_count=int(
            os.getenv(
                "MAX_BATCH_REPLAY_UPLOAD_COUNT",
                str(Settings.max_batch_replay_upload_count),
            )
        ),
        replay_processing_mode=os.getenv(
            "REPLAY_PROCESSING_MODE",
            Settings.replay_processing_mode,
        ),
        replay_parser_mode=os.getenv("REPLAY_PARSER_MODE", Settings.replay_parser_mode),
        replay_parser_command=os.getenv(
            "REPLAY_PARSER_COMMAND",
            Settings.replay_parser_command,
        ),
        replay_parser_version=os.getenv("REPLAY_PARSER_VERSION", Settings.replay_parser_version),
    )
