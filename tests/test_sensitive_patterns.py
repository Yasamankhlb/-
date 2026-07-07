from telegram_assistant.policy.sensitive_patterns import check_sensitive


def test_financial_keyword():
    result = check_sensitive("قرارداد وام رو امضا کنم؟")
    assert result.is_sensitive
    assert "legal_financial" in result.flags


def test_conflict_keyword():
    result = check_sensitive("خیلی عصبانی‌ام از این رفتار")
    assert result.is_sensitive


def test_routine_message_not_sensitive():
    result = check_sensitive("فردا ساعت ۵ می‌بینمت")
    assert not result.is_sensitive


def test_credentials_in_text():
    result = check_sensitive("password is secret123")
    assert result.is_sensitive
    assert "credentials" in result.flags
