import pytest

from telegram_assistant.db.models import DraftStatus
from telegram_assistant.services.approval_queue import ApprovalQueue


@pytest.mark.asyncio
async def test_approve_workflow(repo, policy_engine, sample_draft, sample_chat):
    queue = ApprovalQueue(repo, policy_engine)
    item = repo.create_approval_item(sample_draft.id, sample_chat.id)
    assert item.draft_id == sample_draft.id

    draft = await queue.approve(sample_draft.id, actor="test")
    assert draft.status == DraftStatus.APPROVED


@pytest.mark.asyncio
async def test_reject_workflow(repo, policy_engine, sample_draft, sample_chat):
    queue = ApprovalQueue(repo, policy_engine)
    repo.create_approval_item(sample_draft.id, sample_chat.id)
    await queue.reject(sample_draft.id, actor="test")
    assert sample_draft.status == DraftStatus.REJECTED
