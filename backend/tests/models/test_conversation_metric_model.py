"""Tests the ConversationMetric model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Account, Conversation, ConversationMetric
from tests.constants import TEST_DESCRIPTION, TEST_NAME

TEST_CALCULATION = "1 + 1"
TEST_VALUE = "2"


def test_conversation_metric_create(
    db_session: Session, account: Account, conversation: Conversation
) -> None:
    """Test creating conversation metric."""
    test_metric = ConversationMetric(
        name=TEST_NAME,
        description=TEST_DESCRIPTION,
        calculation=TEST_CALCULATION,
        value=TEST_VALUE,
        conversation=conversation,
        creator_account=account,
    )
    db_session.add(test_metric)
    db_session.commit()

    found_metric = db_session.execute(
        select(ConversationMetric).where(ConversationMetric.name == TEST_NAME)
    ).scalar_one_or_none()
    assert found_metric is not None

    # Check fields
    assert found_metric.name == TEST_NAME
    assert found_metric.description == TEST_DESCRIPTION
    assert found_metric.calculation == TEST_CALCULATION
    assert found_metric.value == TEST_VALUE

    # Check relationships
    assert found_metric.conversation_id == conversation.id
    assert found_metric.creator_account_id == account.id


@pytest.mark.parametrize(
    "use_account, use_conversation, name, description, calculation, value",
    [
        (True, True, None, TEST_DESCRIPTION, TEST_CALCULATION, TEST_VALUE),
        (True, True, TEST_NAME, None, TEST_CALCULATION, TEST_VALUE),
        (True, True, TEST_NAME, TEST_DESCRIPTION, None, TEST_VALUE),
        (True, True, TEST_NAME, TEST_DESCRIPTION, TEST_CALCULATION, None),
        # (True, True,TEST_TITLE, TEST_DESCRIPTION, TEST_CALCULATION, 2),
        (False, True, TEST_NAME, TEST_DESCRIPTION, TEST_CALCULATION, TEST_VALUE),
        (True, False, TEST_NAME, TEST_DESCRIPTION, TEST_CALCULATION, TEST_VALUE),
    ],
)
def test_invalid_conversation_metric_create(
    db_session: Session,
    account: Account,
    conversation: Conversation,
    use_account: bool,
    use_conversation: bool,
    name: str | None,
    description: str | None,
    calculation: str | None,
    value: str | None,
) -> None:
    """Test creating conversation metric with invalid fields (should fail)."""
    test_account = account if use_account else None
    test_conversation = conversation if use_conversation else None

    with pytest.raises(IntegrityError):
        metric = ConversationMetric(
            name=name,
            description=description,
            calculation=calculation,
            value=value,
            conversation=test_conversation,
            creator_account=test_account,
        )
        db_session.add(metric)
        db_session.commit()


def test_conversation_metric_update(
    db_session: Session, account: Account, conversation: Conversation
) -> None:
    """Test updating conversation metric."""
    test_metric = ConversationMetric(
        name=TEST_NAME,
        description=TEST_DESCRIPTION,
        calculation=TEST_CALCULATION,
        value=TEST_VALUE,
        conversation=conversation,
        creator_account=account,
    )
    db_session.add(test_metric)
    db_session.commit()

    # Update conversation metric value
    updated_value = "90.0"
    test_metric.value = updated_value
    db_session.commit()

    # Verify update
    updated_metric = db_session.get(ConversationMetric, test_metric.id)
    assert updated_metric is not None
    assert updated_metric.value == updated_value


def test_conversation_metric_delete(
    db_session: Session, account: Account, conversation: Conversation
) -> None:
    """Test deleting conversation metric."""
    test_metric = ConversationMetric(
        name=TEST_NAME,
        description=TEST_DESCRIPTION,
        calculation=TEST_CALCULATION,
        value=TEST_VALUE,
        conversation=conversation,
        creator_account=account,
    )
    db_session.add(test_metric)
    db_session.commit()

    # Delete conversation metric
    db_session.delete(test_metric)
    db_session.commit()

    # Verify deletion
    assert db_session.get(ConversationMetric, test_metric.id) is None


def test_not_cascading_conversation_metric_delete(
    db_session: Session, account: Account, conversation: Conversation
) -> None:
    """Verify deleting conversation metric doesn't delete conversation or account."""
    test_metric = ConversationMetric(
        name=TEST_NAME,
        description=TEST_DESCRIPTION,
        calculation=TEST_CALCULATION,
        value=TEST_VALUE,
        conversation=conversation,
        creator_account=account,
    )
    db_session.add(test_metric)
    db_session.commit()

    # Delete conversation metric
    db_session.delete(test_metric)
    db_session.commit()

    # Should not delete conversations or accounts
    assert db_session.get(Conversation, conversation.id) is not None
    assert db_session.get(Account, account.id) is not None


def test_conversation_metric_repr(
    db_session: Session, account: Account, conversation: Conversation
) -> None:
    """Test conversation metric string representation."""
    test_metric = ConversationMetric(
        name=TEST_NAME,
        description=TEST_DESCRIPTION,
        calculation=TEST_CALCULATION,
        value=TEST_VALUE,
        conversation=conversation,
        creator_account=account,
    )
    db_session.add(test_metric)
    db_session.commit()

    expected_repr = (
        f"<ConversationMetric(id={test_metric.id},name='{test_metric.name}',"
        f"value='{test_metric.value}',convo={test_metric.conversation})>"
    )
    assert repr(test_metric) == expected_repr
