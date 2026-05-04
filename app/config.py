from __future__ import annotations
import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    allowed_chat_ids: set[int]
    db_path: Path
    timezone: str

def _parse_chat_ids(raw: str) -> set[int]:
    out: set[int] = set()
    for item in raw.split(","):
        item = item.strip()
        if item:
            out.add(int(item))
    return out

def get_settings() -> Settings:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN")
    raw_ids = os.getenv("TELEGRAM_ALLOWED_CHAT_IDS", "").strip()
    if not raw_ids:
        raise RuntimeError("Missing TELEGRAM_ALLOWED_CHAT_IDS")
    db_path = Path(os.getenv("TASK_DB_PATH", "./data/tasks.db")).expanduser().resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return Settings(
        telegram_bot_token=token,
        allowed_chat_ids=_parse_chat_ids(raw_ids),
        db_path=db_path,
        timezone=os.getenv("TZ", "Asia/Taipei"),
    )
