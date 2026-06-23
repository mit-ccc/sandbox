"""Tests the SpeakerTurn model."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Conversation, Persona, SpeakerTurn
from tests.constants import TEST_CORTICO_ID, TEST_ORDER_INDEX

TEST_WORDS = ["Hello", "world"]
TEST_WORD_TIMESTAMPS = [[100, 200], [300, 400]]
TEST_EMBEDDING = [0.7, -0.1, 0.3, 0.9, 0.5]


def test_speaker_turn_create(
    db_session: Session, conversation: Conversation, persona: Persona
) -> None:
    """Test creating speaker turn."""
    now = datetime.now()
    test_speaker_turn = SpeakerTurn(
        cortico_id=TEST_CORTICO_ID,
        index_in_conversation=TEST_ORDER_INDEX,
        last_updated=now,
        speaker_name=persona.name,
        words=TEST_WORDS,
        word_timestamps=TEST_WORD_TIMESTAMPS,
        conversation=conversation,
        speaker=persona,
    )
    db_session.add(test_speaker_turn)
    db_session.commit()

    found_speaker_turn = db_session.execute(
        select(SpeakerTurn).where(SpeakerTurn.cortico_id == TEST_CORTICO_ID)
    ).scalar_one_or_none()
    assert found_speaker_turn is not None

    # Check fields
    assert found_speaker_turn.cortico_id == TEST_CORTICO_ID
    assert found_speaker_turn.index_in_conversation == TEST_ORDER_INDEX
    assert found_speaker_turn.last_updated == now
    assert found_speaker_turn.speaker_name == persona.name
    assert found_speaker_turn.words == TEST_WORDS
    assert found_speaker_turn.word_timestamps == TEST_WORD_TIMESTAMPS
    assert found_speaker_turn.highlights == []
    assert found_speaker_turn.is_highlighted is False
    assert (
        found_speaker_turn.duration
        == TEST_WORD_TIMESTAMPS[-1][1] - TEST_WORD_TIMESTAMPS[0][0]
    )

    # Check relationships
    assert found_speaker_turn.conversation == conversation
    assert found_speaker_turn.conversation_id == conversation.id
    assert found_speaker_turn.speaker == persona
    assert found_speaker_turn.speaker_id == persona.id


def test_speaker_turn_update(
    db_session: Session, conversation: Conversation, persona: Persona
) -> None:
    """Test updating speaker turn."""
    test_speaker_turn = SpeakerTurn(
        cortico_id=TEST_CORTICO_ID,
        index_in_conversation=TEST_ORDER_INDEX,
        last_updated=datetime.now(),
        speaker_name=persona.name,
        words=TEST_WORDS,
        word_timestamps=TEST_WORD_TIMESTAMPS,
        conversation=conversation,
        speaker=persona,
    )
    db_session.add(test_speaker_turn)
    db_session.commit()

    # Update highlights
    test_speaker_turn.highlights = [1, 2]
    db_session.commit()

    # Verify update
    updated_speaker_turn = db_session.get(SpeakerTurn, test_speaker_turn.id)
    assert updated_speaker_turn is not None
    assert updated_speaker_turn.highlights == [1, 2]
    assert updated_speaker_turn.is_highlighted is True


def test_speaker_turn_delete(
    db_session: Session, conversation: Conversation, persona: Persona
) -> None:
    """Test deleting speaker turn."""
    test_speaker_turn = SpeakerTurn(
        cortico_id=TEST_CORTICO_ID,
        index_in_conversation=TEST_ORDER_INDEX,
        last_updated=datetime.now(),
        speaker_name=persona.name,
        words=TEST_WORDS,
        word_timestamps=TEST_WORD_TIMESTAMPS,
        conversation=conversation,
        speaker=persona,
    )
    db_session.add(test_speaker_turn)
    db_session.commit()

    # Delete speaker turn
    db_session.delete(test_speaker_turn)
    db_session.commit()

    # Verify deletion
    assert db_session.get(SpeakerTurn, test_speaker_turn.id) is None


def test_not_cascading_speaker_turn_delete(
    db_session: Session, conversation: Conversation, persona: Persona
) -> None:
    """Test deleting speaker turn."""
    test_speaker_turn = SpeakerTurn(
        cortico_id=TEST_CORTICO_ID,
        index_in_conversation=TEST_ORDER_INDEX,
        last_updated=datetime.now(),
        speaker_name=persona.name,
        words=TEST_WORDS,
        word_timestamps=TEST_WORD_TIMESTAMPS,
        conversation=conversation,
        speaker=persona,
    )
    db_session.add(test_speaker_turn)
    db_session.commit()

    db_session.delete(test_speaker_turn)
    db_session.commit()

    # Should not delete conversation or persona
    assert db_session.get(Conversation, conversation.id) is not None
    assert db_session.get(Persona, persona.id) is not None


def test_speaker_turn_repr(
    db_session: Session, conversation: Conversation, persona: Persona
) -> None:
    """Test speaker turn representation."""
    test_speaker_turn = SpeakerTurn(
        cortico_id=TEST_CORTICO_ID,
        index_in_conversation=TEST_ORDER_INDEX,
        last_updated=datetime.now(),
        speaker_name=persona.name,
        words=TEST_WORDS,
        word_timestamps=TEST_WORD_TIMESTAMPS,
        conversation=conversation,
        speaker=persona,
    )
    db_session.add(test_speaker_turn)
    db_session.commit()

    expected_repr = (
        f"<SpeakerTurn(conversation='{conversation.title}',"
        f"speaker='{persona.name}',start={TEST_WORD_TIMESTAMPS[0][0]},"
        f"end={TEST_WORD_TIMESTAMPS[-1][1]},highlights=[])>"
    )
    assert repr(test_speaker_turn) == expected_repr
