"""Agrisense runtime configuration.

SE-331 Software Engineering Design Capstone — Daffodil International University,
Department of Software Engineering, Group 17.

Every secret and endpoint the agent backend needs is resolved here, once, from
the repository-root ``.env.local`` (falling back to ``.env``). Nothing else in
the codebase reads ``os.environ`` directly, so the configuration surface stays
auditable for the capstone defense.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent        # backend/
REPO_ROOT = BASE_DIR.parent                              # repository root
IS_VERCEL = bool(os.getenv("VERCEL", "").strip())

# .env.local is the developer's private file and wins; .env is the shared default.
load_dotenv(REPO_ROOT / ".env", override=False)
load_dotenv(REPO_ROOT / ".env.local", override=True)


def _clean(name: str, default: str = "") -> str:
    """Read an env var, tolerating the quoting and stray whitespace that creep
    into hand-edited .env files."""
    return (os.getenv(name) or default).strip().strip('"').strip("'")


# --------------------------------------------------------------------------
# Intelligence layer — Google Gemini (Google Gen AI SDK)
# --------------------------------------------------------------------------
# Accept either spelling: GEMINI_API_KEY is what the Google AI Studio console
# hands out; GOOGLE_API_KEY is what the SDK reads by default.
GEMINI_API_KEY = _clean("GEMINI_API_KEY") or _clean("GOOGLE_API_KEY")
GEMINI_MODEL = _clean("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_VISION_MODEL = _clean("GEMINI_VISION_MODEL", "gemini-2.5-flash")

# --------------------------------------------------------------------------
# Data layer — Convex (reactive document store, primary persistence)
# --------------------------------------------------------------------------
CONVEX_URL = (
    _clean("CONVEX_URL")
    or _clean("VITE_CONVEX_URL")
    or _clean("NEXT_PUBLIC_CONVEX_URL")
).rstrip("/")
# Server-side deploy key. NEVER expose this to frontend code.
CONVEX_DEPLOY_KEY = _clean("CONVEX_DEPLOY_KEY")

#: True when the backend has everything it needs to talk to a live Convex
#: deployment. When False the backend degrades to the local SQLite mirror so
#: the app still runs offline at a village demo.
CONVEX_ENABLED = bool(CONVEX_URL and CONVEX_DEPLOY_KEY)

# --------------------------------------------------------------------------
# Action layer — bdapps TAP CaaS (mobile-balance checkout + SMS receipts)
# --------------------------------------------------------------------------
# Leave the credentials blank to run the byte-identical local simulation.
BDAPPS_APP_ID = _clean("BDAPPS_APP_ID")
BDAPPS_PASSWORD = _clean("BDAPPS_PASSWORD")
BDAPPS_BASE_URL = _clean("BDAPPS_BASE_URL", "https://developer.bdapps.com")

# --------------------------------------------------------------------------
# ML inference microservice (4-model comparative analysis, Group 17 / ML lead)
# --------------------------------------------------------------------------
ML_INFERENCE_URL = _clean("ML_INFERENCE_URL", "http://127.0.0.1:8001/api/v1").rstrip("/")

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
DATA_DIR = BASE_DIR / "data"
KB_DIR = DATA_DIR / "kb"
CHROMA_DIR = str(BASE_DIR / ".chroma")
#: Offline mirror of the Convex tables, and the store used when Convex is off.
#: Serverless hosts (Vercel) mount the repo read-only, so SQLite uses /tmp there.
DB_PATH = _clean("AGRISENSE_DB_PATH") or (
    "/tmp/agrisense.sqlite3" if IS_VERCEL else str(BASE_DIR / "agrisense.sqlite3")
)
#: Static client served by FastAPI at "/".
FRONTEND_DIR = REPO_ROOT / "public"

# --------------------------------------------------------------------------
# Agent guardrails
# --------------------------------------------------------------------------
#: Hard ceiling on tool-calling rounds in a single turn. Bounds the loop so a
#: confused model can never spin indefinitely (capstone invariant #2).
MAX_AGENT_ITERATIONS = 10
#: Wall-clock budget for one agent turn, in seconds.
AGENT_TURN_TIMEOUT_S = 120
