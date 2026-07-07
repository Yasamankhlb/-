from unittest.mock import MagicMock

from telegram_assistant.db.models import Classification
from telegram_assistant.policy.sensitive_patterns import check_sensitive
from telegram_assistant.services.classifier import MessageClassifier, CATEGORY_MAP


def test_classifier_overrides_sensitive(repo, sample_chat):
    hermes = MagicMock()
    hermes.classify.return_value = MagicMock(
        category="can_auto_reply",
        sensitivity_flags=[],
        needs_reply=True,
        confidence=0.9,
    )
    classifier = MessageClassifier(hermes, repo)
    category, flags, _ = classifier.classify(
        "دکتر گفت این دارو رو بخور", None, sample_chat.id
    )
    assert category == Classification.SENSITIVE
    assert "medical" in flags


def test_category_map_complete():
    assert "routine" in CATEGORY_MAP
    assert CATEGORY_MAP["routine"] == Classification.ROUTINE
