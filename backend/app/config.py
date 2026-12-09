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
GEMINI_MODEL = _clean("GEMINI_MODEL", "gemini-flash-latest")
GEMINI_VISION_MODEL = _clean("GEMINI_VISION_MODEL", "gemini-flash-latest")

#: The Gen AI SDK defaults to the ``v1`` endpoint, which does not expose the
#: current model aliases: a new API key calling ``gemini-flash-latest`` on v1
#: gets a 404 while the identical request on v1beta succeeds. Pinned here so
#: the whole adapter speaks one API version.
GEMINI_API_VERSION = _clean("GEMINI_API_VERSION", "v1beta")

#: Hard ceiling on a single generateContent call, in milliseconds.
#:
#: The Gen AI SDK applies no timeout of its own, and the agent turn budget
#: (AGENT_TURN_TIMEOUT_S) is only checked *between* tool-calling iterations. So
#: one stalled HTTP call hung the whole turn indefinitely: the function kept the
#: connection open, streamed nothing further, and the browser eventually gave up
#: with "could not reach the server". Observed in production when the API
#: stopped answering instead of returning 429. A bounded call turns that hang
#: into an honest error and lets the deterministic graph take over.
GEMINI_TIMEOUT_MS = int(_clean("GEMINI_TIMEOUT_MS", "30000") or 30000)

# --------------------------------------------------------------------------
# Intelligence layer — provider selection
# --------------------------------------------------------------------------
# "gemini" calls Google's hosted API; "local" calls an OpenAI-compatible server
# running on this machine (Ollama, llama.cpp). The local provider exists so the
# project can be demonstrated and developed with no API key and no network: the
# four invariants do not depend on which model writes the prose.
LLM_PROVIDER = (_clean("LLM_PROVIDER", "gemini") or "gemini").lower()

#: Base URL of the local OpenAI-compatible server. Ollama serves this at
#: /v1 on port 11434. Deliberately a loopback default — the local provider is
#: for this laptop, so nothing is exposed to a network by configuration alone.
LOCAL_LLM_BASE_URL = _clean("LOCAL_LLM_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
LOCAL_LLM_MODEL = _clean("LOCAL_LLM_MODEL", "qwen3:4b")

#: Ollama needs no key. Kept configurable because llama.cpp and vLLM accept one
#: and some setups put a token-checking proxy in front.
LOCAL_LLM_API_KEY = _clean("LOCAL_LLM_API_KEY", "not-needed")

#: A 4B model on a laptop is slower per token than a hosted flash model, and
#: loads on first call, so the read budget is wider than the Gemini path's.
LOCAL_LLM_TIMEOUT_S = float(_clean("LOCAL_LLM_TIMEOUT_S", "180") or 180)


def llm_provider_is_local() -> bool:
    return LLM_PROVIDER == "local"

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
