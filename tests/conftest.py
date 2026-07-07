"""Pytest configuration and shared fixtures."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from telegram_assistant.db.models import Base, Chat, ContactPolicy, Draft, DraftStatus, Message, ReplyMode
from telegram_assistant.db.repository import Repository
from telegram_assistant.policy.engine import PolicyEngine
from telegram_assistant.policy.rate_limiter import RateLimiter


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture
def repo(db_session):
    return Repository(db_session)


@pytest.fixture
def policy_engine(db_session):
    return PolicyEngine(RateLimiter(db_session))


@pytest.fixture
def sample_chat(repo):
    return repo.get_or_create_chat("12345", "private", title="Test")


@pytest.fixture
def sample_policy(repo, sample_chat):
    return repo.get_or_create_policy(sample_chat.id, ReplyMode.APPROVE_BEFORE_SEND)


@pytest.fixture
def sample_message(repo, sample_chat):
    return repo.save_message(
        chat_id=sample_chat.id,
        telegram_message_id=1,
        text="سلام",
        sender_id="99",
        sender_name="Ali",
    )


@pytest.fixture
def sample_draft(repo, sample_message):
    return repo.create_draft(
        message_id=sample_message.id,
        generated_text="سلام، حتما.",
        mode=ReplyMode.APPROVE_BEFORE_SEND,
    )


@pytest.fixture
def send_gate_factory(repo, sample_chat, sample_draft, sample_policy):
    from telegram_assistant.services.approval_queue import SendGate

    def _factory(with_policy=True):
        engine = PolicyEngine(RateLimiter(repo.db))
        if with_policy:
            sample_policy.is_whitelisted = True
        send_gate = SendGate(repo, engine)
        return send_gate, sample_draft, sample_chat.id

    return _factory
