"""Shared settings for Audition. Secrets and seeds come from .env (never hardcoded)."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

READMES = ROOT / "readmes"
REPORTS = ROOT / "reports"
RUGPULL_FLAG = ROOT / "rugpull.flag"
PULSE_FILE = ROOT / "pulse_watches.json"


def env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    return value if value not in (None, "") else default


def seed(name: str) -> str:
    value = env(f"{name}_SEED")
    if not value:
        raise SystemExit(f"Missing {name}_SEED in .env. Run: python setup_env.py")
    return value


PORT = int(env("PORT", "8000"))
QUESTION_TIMEOUT = float(env("QUESTION_TIMEOUT", "25"))
# After a candidate's first reply, wait this long for follow-up messages.
REPLY_GRACE = float(env("REPLY_GRACE", "1.5"))

AGENTVERSE_API_KEY = env("AGENTVERSE_API_KEY")
AISA_API_KEY = env("AISA_API_KEY")
AISA_JUDGE_MODELS = [m.strip() for m in (env("AISA_JUDGE_MODELS", "") or "").split(",") if m.strip()]
ASI1_API_KEY = env("ASI1_API_KEY")
ASI1_MODEL = env("ASI1_MODEL", "asi1-mini")
