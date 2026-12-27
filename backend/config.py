from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass
class Settings:
    github_token: str = ""
    hf_endpoint: str = "https://huggingface.co"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    refresh_interval_seconds: int = 900
    database_path: str = "data/radar.db"
    port: int = 8000

    @property
    def resolved_db_path(self) -> Path:
        p = Path(self.database_path)
        if not p.is_absolute():
            return BASE_DIR / p
        return p


def load_settings() -> Settings:
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        load_dotenv(env_file)
    else:
        load_dotenv()

    try:
        interval = max(60, int(os.getenv("REFRESH_INTERVAL_SECONDS", "900")))
    except ValueError:
        interval = 900

    try:
        port = int(os.getenv("PORT", "8000"))
    except ValueError:
        port = 8000

    return Settings(
        github_token=os.getenv("GITHUB_TOKEN", "").strip(),
        hf_endpoint=os.getenv("HF_ENDPOINT", "https://huggingface.co").strip().rstrip("/"),
        llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
        llm_base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini").strip(),
        refresh_interval_seconds=interval,
        database_path=os.getenv("DATABASE_PATH", "data/radar.db").strip(),
        port=port,
    )
