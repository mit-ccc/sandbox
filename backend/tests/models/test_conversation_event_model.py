"""Tests the ConversationEvent model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Conversation, ConversationEvent, Persona
from app.models.enums import ConvoEventType
from tests.constants import TEST_MS_FROM_CONVO_START, TEST_NAME, TEST_TYPE


def test_conversation_event_create(
    db_session: Session, conversation: Conversation, persona: Persona
) -> None:
    """Test creating conversation event."""
    # Create conversation event
    test_convo_event = ConversationEvent(
        name=TEST_NAME,
        type=TEST_TYPE,
        ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        actor_persona=persona,
        conversation=conversation,
    )
    db_session.add(test_convo_event)
    db_session.commit()

    found_event = db_session.execute(
        select(ConversationEvent).where(ConversationEvent.name == TEST_NAME)
    ).scalar_one_or_none()
    assert found_event is not None

    # Check fields
    assert found_event.name == TEST_NAME
    assert found_event.type == ConvoEventType(TEST_TYPE)
    assert found_event.ms_from_convo_start == TEST_MS_FROM_CONVO_START

    # Check relationships
    assert found_event.actor_persona_id == persona.id
    assert found_event.conversation_id == conversation.id


@pytest.mark.parametrize(
    "name, type, ms_from_convo_start, use_persona, use_conversation",
    [
        (None, TEST_TYPE, TEST_MS_FROM_CONVO_START, True, True),
        (TEST_NAME, None, TEST_MS_FROM_CONVO_START, False, True),
        # (TEST_TITLE, "wrong_type", TEST_MS_FROM_CONVO_START, True, True),
        (TEST_NAME, TEST_TYPE, None, True, True),
        # (TEST_TITLE, TEST_TYPE, -1, True, True),
        (TEST_NAME, TEST_TYPE, TEST_MS_FROM_CONVO_START, False, True),
        (TEST_NAME, TEST_TYPE, TEST_MS_FROM_CONVO_START, True, False),
    ],
)
def test_invalid_conversation_event_create(
    db_session: Session,
    conversation: Conversation,
    persona: Persona,
    use_persona: bool,
    use_conversation: bool,
    name: str | None,
    type: str | None,
    ms_from_convo_start: int | None,
) -> None:
    """Test creating conversation event with invalid fields (should fail)."""
    test_persona = persona if use_persona else None
    test_conversation = conversation if use_conversation else None

    with pytest.raises(IntegrityError):
        test_convo_event = ConversationEvent(
            name=name,
            type=type,
            ms_from_convo_start=ms_from_convo_start,
            actor_persona=test_persona,
            conversation=test_conversation,
        )
        db_session.add(test_convo_event)
        db_session.commit()


def test_conversation_event_update(
    db_session: Session, conversation: Conversation, persona: Persona
) -> None:
    """Test updating conversation event."""
    test_convo_event = ConversationEvent(
        name=TEST_NAME,
        type=TEST_TYPE,
        ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        actor_persona=persona,
        conversation=conversation,
    )
    db_session.add(test_convo_event)
    db_session.commit()

    # Update conversation event name
    updated_name = f"{TEST_NAME}_updated"
    test_convo_event.name = updated_name
    db_session.commit()

    # Verify update
    updated_convo_event = db_session.get(ConversationEvent, test_convo_event.id)
    assert updated_convo_event is not None
    assert updated_convo_event.name == updated_name


def test_conversation_event_delete(
    db_session: Session, conversation: Conversation, persona: Persona
) -> None:
    """Test deleting conversation event."""
    test_convo_event = ConversationEvent(
        name=TEST_NAME,
        type=TEST_TYPE,
        ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        actor_persona=persona,
        conversation=conversation,
    )
    db_session.add(test_convo_event)
    db_session.commit()

    # Delete conversation event
    db_session.delete(test_convo_event)
    db_session.commit()

    # Verify deletion
    assert db_session.get(ConversationEvent, test_convo_event.id) is None


def test_not_cascading_conversation_event_delete(
    db_session: Session, conversation: Conversation, persona: Persona
) -> None:
    """
    Verify deleting a conversation event does not delete associated persona or
    conversation.
    """
    test_convo_event = ConversationEvent(
        name=TEST_NAME,
        type=TEST_TYPE,
        ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        actor_persona=persona,
        conversation=conversation,
    )
    db_session.add(test_convo_event)
    db_session.commit()

    # Delete conversation event
    db_session.delete(test_convo_event)
    db_session.commit()

    # Should not delete personas or conversations
    assert db_session.get(Persona, persona.id) is not None
    assert db_session.get(Conversation, conversation.id) is not None


def test_conversation_event_repr(
    db_session: Session, conversation: Conversation, persona: Persona
) -> None:
    """Test conversation event string representation."""
    test_convo_event = ConversationEvent(
        name=TEST_NAME,
        type=TEST_TYPE,
        ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        actor_persona=persona,
        conversation=conversation,
    )
    db_session.add(test_convo_event)
    db_session.commit()

    expected_repr = (
        f"<ConversationEvent(id={test_convo_event.id},name='{test_convo_event.name}',"
        f"type=<{test_convo_event.type}: '{test_convo_event.type.value}'>,"
        f"convo_id={test_convo_event.conversation_id})>"
    )
    assert repr(test_convo_event) == expected_repr
