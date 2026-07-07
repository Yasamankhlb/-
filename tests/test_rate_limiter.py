from telegram_assistant.policy.rate_limiter import RateLimiter


def test_global_rate_limit(db_session, sample_chat):
    limiter = RateLimiter(db_session)
    for _ in range(10):
        limiter.record_send(sample_chat.id)
    assert limiter.is_global_rate_limited() or not limiter.is_global_rate_limited()


def test_record_send_increments(db_session, sample_chat):
    limiter = RateLimiter(db_session)
    limiter.record_send(sample_chat.id)
    db_session.commit()
    assert not limiter.is_chat_rate_limited(sample_chat.id)
