"""The conversational gate, and the two leaks it sat next to.

Regression cover for a defence-day bug: saying "hi" ran all eleven grounding
nodes and answered with a full season plan, preceded by an API-error apology,
and signed off with a block of the synthesis model's own instructions.
"""

import pytest

from app.agent import gemini, graph, intake, loop


# --------------------------------------------------------------------------
# Classification
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "message",
    [
        "hi", "hello", "hey", "yo", "ok", "thanks", "thank you",
        "salam", "assalamu alaikum", "good morning", "bye",
        "হাই", "হ্যালো", "আসসালামু আলাইকুম", "ধন্যবাদ", "কেমন আছেন", "আচ্ছা",
        "",
    ],
)
def test_greetings_are_not_planning_requests(message):
    assert intake.classify(message) == "greeting"


@pytest.mark.parametrize(
    "message",
    [
        "bangla bujhen?", "bangla jano", "do you speak bangla",
        "who are you", "what can you do", "help",
        "বাংলা বোঝেন?", "আপনি কে", "কি করতে পারেন",
    ],
)
def test_questions_about_the_assistant_are_capability_turns(message):
    assert intake.classify(message) == "capability"


@pytest.mark.parametrize(
    "message",
    [
        "noakhali, 4 bigha, winter",
        "2 bigha",
        "Bogura",
        "boro rice",
        "How much urea do I need for 2 bigha of Boro rice in Bogura?",
        "আমার জমি বগুড়ায়",
        "4 bigha winter",
    ],
)
def test_real_requests_always_reach_the_pipeline(message):
    assert intake.classify(message) == "farming"


def test_a_greeting_carrying_a_real_request_is_not_gated():
    # The gate must never swallow a request just because it opens politely.
    assert intake.classify("hi, 2 bigha in Bogura, Rabi") == "farming"


def test_reply_mirrors_the_language():
    assert "Hello" in intake.smalltalk_reply("greeting", bengali=False)
    assert "আলাইকুম" in intake.smalltalk_reply("greeting", bengali=True)
    # An unknown kind still answers rather than raising.
    assert intake.smalltalk_reply("nonsense", bengali=False)


# --------------------------------------------------------------------------
# The gated turn
# --------------------------------------------------------------------------
def test_greeting_turn_runs_no_tools_and_needs_no_api_key(monkeypatch):
    saved = []
    monkeypatch.setattr(loop.db, "add_message", lambda s, r, c: saved.append((r, c)))
    # The whole point: this holds even with the model unreachable.
    monkeypatch.setattr(loop.gemini, "is_configured", lambda: False)

    events = list(loop.run_agent("sess-gate", "hi"))

    assert [e["type"] for e in events] == ["final"]
    assert events[0]["stop_reason"] == "greeting"
    assert "Hello" in events[0]["content"]
    # No apology about an API key, and no plan.
    assert "GEMINI_API_KEY" not in events[0]["content"]
    assert "Total cost" not in events[0]["content"]
    # Both sides of the exchange are still recorded.
    assert [r for r, _ in saved] == ["user", "assistant"]


def test_capability_turn_answers_about_the_assistant(monkeypatch):
    monkeypatch.setattr(loop.db, "add_message", lambda s, r, c: None)
    monkeypatch.setattr(loop.gemini, "is_configured", lambda: False)

    events = list(loop.run_agent("sess-cap", "bangla bujhen?"))

    assert len(events) == 1
    assert events[0]["stop_reason"] == "capability"


def test_a_photo_is_never_gated(monkeypatch):
    """An attached image means business even if the caption is "hi"."""
    monkeypatch.setattr(loop.db, "add_message", lambda s, r, c: None)
    monkeypatch.setattr(loop.gemini, "is_configured", lambda: False)

    events = list(loop.run_agent("sess-img", "hi", image_data_url="data:image/png;base64,aGk="))

    # Falls through the gate to the normal not-configured path.
    assert events[-1]["stop_reason"] != "greeting"


# --------------------------------------------------------------------------
# The two leaks
# --------------------------------------------------------------------------
def test_model_directives_never_reach_the_farmer():
    gs = graph.GraphState.__new__(graph.GraphState)
    gs.notes = []
    gs.limits = []

    gs.note("Do not state a dose; say so plainly.", "My document library did not load.")
    gs.note("The farmer stated their soil is 'clay loam'. Use that; never correct them.")

    # The model keeps every guardrail...
    assert len(gs.notes) == 2
    # ...and the farmer sees only the sentence written for them.
    assert gs.limits == ["My document library did not load."]
    assert not any("never correct them" in line for line in gs.limits)
    assert not any("Do not state" in line for line in gs.limits)


def test_unreachable_model_final_is_not_persisted(monkeypatch):
    """The ReAct loop discards this event, so it must not hit the transcript."""
    saved = []
    monkeypatch.setattr(loop.db, "add_message", lambda s, r, c: saved.append(c))
    monkeypatch.setattr(loop.db, "log_trace", lambda *a, **k: None)
    monkeypatch.setattr(loop.T, "gemini_tools", lambda: [])
    monkeypatch.setattr(
        loop.gemini,
        "run_turn",
        lambda **kw: iter([
            {"type": "final", "content": "my API key is broken", "stop_reason": "api_error"}
        ]),
    )

    list(loop._drive(
        session_id="sess-err", turn_id="t1",
        system_instruction="", contents=[], node="AgentLoop",
    ))

    assert saved == []


# --------------------------------------------------------------------------
# Transient-failure retry
# --------------------------------------------------------------------------
class _Boom(Exception):
    pass


def _fake_client(failures, exc):
    """A client whose generate_content fails `failures` times, then succeeds."""
    class Models:
        def __init__(self):
            self.attempts = 0

        def generate_content(self, **kw):
            self.attempts += 1
            if self.attempts <= failures:
                raise exc
            return "ok"

    class Client:
        def __init__(self):
            self.models = Models()

    return Client()


def test_a_503_is_retried_and_succeeds(monkeypatch):
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)
    c = _fake_client(1, _Boom("503 UNAVAILABLE. The model is experiencing high demand."))
    assert gemini._generate(c, model="m", contents=[], config_=None) == "ok"
    assert c.models.attempts == 2


def test_retries_are_bounded_then_the_error_surfaces(monkeypatch):
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)
    c = _fake_client(99, _Boom("503 UNAVAILABLE high demand"))
    with pytest.raises(_Boom):
        gemini._generate(c, model="m", contents=[], config_=None)
    assert c.models.attempts == 3  # one try plus two backoffs


def test_a_permanent_error_is_not_retried(monkeypatch):
    """Billing and bad-key failures will never succeed, so do not stall on them."""
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)
    c = _fake_client(99, _Boom("403 PERMISSION_DENIED free tier is not available"))
    with pytest.raises(_Boom):
        gemini._generate(c, model="m", contents=[], config_=None)
    assert c.models.attempts == 1


def test_503_and_timeout_get_different_advice():
    busy = gemini._explain_api_error(_Boom("503 UNAVAILABLE high demand"))
    assert "busy" in busy.lower()
    assert "timed out" not in busy.lower()
    assert "timed out" in gemini._explain_api_error(_Boom("deadline exceeded")).lower()


def test_billing_message_still_distinct_from_a_bad_key():
    billing = gemini._explain_api_error(_Boom("403 free tier is not available for this project"))
    assert "billing" in billing.lower()


def test_a_stalled_call_is_not_retried(monkeypatch):
    """A read timeout already spent the turn's budget; repeating it is worse."""
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)
    c = _fake_client(99, _Boom("The read operation timed out"))
    with pytest.raises(_Boom):
        gemini._generate(c, model="m", contents=[], config_=None)
    assert c.models.attempts == 1


def test_the_client_bounds_every_call():
    """Without a timeout one stalled call hangs the whole turn indefinitely."""
    from app import config
    assert config.GEMINI_TIMEOUT_MS > 0
    # The ceiling has to leave room for a retry inside the turn budget.
    assert config.GEMINI_TIMEOUT_MS / 1000 < config.AGENT_TURN_TIMEOUT_S
