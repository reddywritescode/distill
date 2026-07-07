from __future__ import annotations

from distill_llm.curate import heuristic_score, scrub_messages
from distill_llm.curate.dedup import similarity
from distill_llm.prices import savings_percent


def test_pii_scrub_redacts_common_secrets() -> None:
    messages = [
        {"role": "user", "content": "Email jane@example.com and rotate sk-testkey1234567890."}
    ]
    scrubbed, redactions, drop = scrub_messages(messages, ["email", "api_key"], "redact")
    assert redactions == 2
    assert not drop
    assert "jane@example.com" not in scrubbed[0]["content"]
    assert "sk-testkey" not in scrubbed[0]["content"]


def test_quality_score_penalizes_refusals() -> None:
    good = heuristic_score(
        [
            {"role": "user", "content": "Explain incident response"},
            {"role": "assistant", "content": "Open the timeline and identify the owner."},
        ]
    )
    bad = heuristic_score(
        [{"role": "assistant", "content": "As an AI language model, I cannot help."}]
    )
    assert good > bad
    assert bad < 0.6


def test_near_duplicate_similarity() -> None:
    left = "reset sso for locked user by revoking the old saml session"
    right = "reset sso for locked user by revoking the old saml session now"
    assert similarity(left, right) > 0.7


def test_savings_percent() -> None:
    assert savings_percent(12.40, 0.91) == 93
