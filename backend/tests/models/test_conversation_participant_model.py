"""Tests the ConversationParticipant model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from app.models import Account, Conversation, ConversationParticipantPersona, Persona
from tests.constants import TEST_BOOLEAN


@pytest.mark.parametrize("facilitator", [True, False])
def test_conversation_participant_create(
    db_session: Session, conversation: Conversation, persona: Persona, facilitator: bool
) -> None:
    """Test creating conversation participant."""
    test_participant = ConversationParticipantPersona(
        facilitator=facilitator,
        conversation=conversation,
        participant_persona=persona,
    )
    db_session.add(test_participant)
    db_session.commit()

    found_participant = db_session.execute(
        select(ConversationParticipantPersona).where(
            ConversationParticipantPersona.conversation_id == conversation.id,
            ConversationParticipantPersona.participant_persona_id == persona.id,
        )
    ).scalar_one_or_none()
    assert found_participant is not None

    # Check fields
    assert found_participant.facilitator == facilitator
    assert found_participant.demographics == {}

    # Check relationships
    assert found_participant.conversation_id == conversation.id
    assert found_participant.participant_persona_id == persona.id


@pytest.mark.parametrize(
    "facilitator, use_conversation, use_persona",
    [("yes", True, True), (False, None, True), (False, True, None)],
)
def test_invalid_conversation_participant_create(
    db_session: Session,
    conversation: Conversation,
    persona: Persona,
    facilitator: bool | None,
    use_conversation: bool,
    use_persona: bool,
) -> None:
    """Test creating conversation participant with invalid fields (should fail)."""
    test_conversation = conversation if use_conversation else None
    test_persona = persona if use_persona else None

    with pytest.raises((IntegrityError, StatementError)):
        # Create participant
        test_participant = ConversationParticipantPersona(
            facilitator=facilitator,
            conversation=test_conversation,
            participant_persona=test_persona,
        )
        db_session.add(test_participant)
        db_session.commit()


def test_conversation_participant_update(
    db_session: Session, conversation: Conversation, persona: Persona
) -> None:
    """Test updating conversation participant."""
    test_participant = ConversationParticipantPersona(
        facilitator=TEST_BOOLEAN,
        conversation=conversation,
        participant_persona=persona,
    )
    db_session.add(test_participant)
    db_session.commit()

    # Update participant
    test_participant.facilitator = not TEST_BOOLEAN
    db_session.commit()

    # Verify update
    updated_participant = db_session.get(
        ConversationParticipantPersona, test_participant.id
    )
    assert updated_participant is not None
    assert updated_participant.facilitator == (not TEST_BOOLEAN)


def test_conversation_participant_delete(
    db_session: Session, conversation: Conversation, persona: Persona
) -> None:
    """Test deleting conversation participant."""
    test_participant = ConversationParticipantPersona(
        facilitator=TEST_BOOLEAN,
        conversation=conversation,
        participant_persona=persona,
    )
    db_session.add(test_participant)
    db_session.commit()

    # Delete participant
    db_session.delete(test_participant)
    db_session.commit()

    # Verify deletion
    assert db_session.get(ConversationParticipantPersona, test_participant.id) is None


def test_not_cascading_conversation_participant_delete(
    db_session: Session, account: Account, conversation: Conversation, persona: Persona
) -> None:
    """
    Verify deleting conversation participant doesn't delete associated conversation,
    persona, or account.
    """
    test_participant = ConversationParticipantPersona(
        facilitator=TEST_BOOLEAN,
        conversation=conversation,
        participant_persona=persona,
    )
    db_session.add(test_participant)
    db_session.commit()

    db_session.delete(test_participant)
    db_session.commit()

    # Should not delete conversation, persona, or account
    assert db_session.get(Conversation, conversation.id) is not None
    assert db_session.get(Persona, persona.id) is not None
    assert db_session.get(Account, account.id) is not None


def test_conversation_participant_repr(
    db_session: Session, conversation: Conversation, persona: Persona
) -> None:
    """Test conversation participant string representation."""
    test_participant = ConversationParticipantPersona(
        facilitator=TEST_BOOLEAN,
        conversation=conversation,
        participant_persona=persona,
    )
    db_session.add(test_participant)
    db_session.commit()

    expected_repr = (
        f"<ConversationParticipantPersona(convo={test_participant.conversation},"
        f"persona={test_participant.participant_persona},"
        f"facilitator={test_participant.facilitator})>"
    )
    assert repr(test_participant) == expected_repr
