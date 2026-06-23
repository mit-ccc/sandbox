"""Tests the Excerpt model."""

from datetime import datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Account, Conversation, Excerpt, ExcerptTag, Media, Persona, Tag
from app.models.enums import Visibility
from tests.constants import (
    TEST_BOOLEAN,
    TEST_MS_FROM_CONVO_END,
    TEST_MS_FROM_CONVO_START,
    TEST_ORDER_INDEX,
    TEST_TRANSCRIPT,
    TEST_VISIBILITY,
)


@pytest.mark.parametrize(
    "original_excerpt, additional_speaker, associated_tag",
    [
        (False, False, False),
        (True, False, False),
        (False, True, False),
        (False, False, True),
        (True, True, True),
    ],
)
def test_excerpt_create(
    db_session: Session,
    account: Account,
    audio: Media,
    conversation: Conversation,
    excerpt: Excerpt,
    persona: Persona,
    structural_tag: Tag,
    original_excerpt: bool,
    additional_speaker: bool,
    associated_tag: bool,
) -> None:
    """Test creating excerpt."""
    now = datetime.now()
    test_excerpt = Excerpt(
        start_ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        end_ms_from_convo_start=TEST_MS_FROM_CONVO_END,
        transformed=original_excerpt,
        transcript=TEST_TRANSCRIPT,
        automatically_generated=TEST_BOOLEAN,
        last_updated=now,
        visibility=TEST_VISIBILITY,
        audio=audio,
        conversation_record=conversation,
        creator_account=account,
        primary_speaker_persona=persona,
        original_excerpt=excerpt if original_excerpt else None,
    )
    db_session.add(test_excerpt)
    db_session.flush()

    if additional_speaker:
        test_excerpt.additional_speaker_personas.append(persona)
        db_session.flush()

    if associated_tag:
        # Create excerpt tag
        test_excerpt_tag = ExcerptTag(
            added_at_timestamp=now,
            display_order_index=TEST_ORDER_INDEX,
            excerpt=test_excerpt,
            tag=structural_tag,
            added_by_account=account,
        )
        db_session.add(test_excerpt_tag)
        db_session.flush()

        # Add excerpt tag to excerpt
        test_excerpt.tags.append(test_excerpt_tag)

    # Commit changes
    db_session.commit()

    if original_excerpt:
        found_excerpt = db_session.execute(
            select(Excerpt).where(Excerpt.transformed == True)  # noqa
        ).scalar_one_or_none()
    else:
        found_excerpt = db_session.execute(
            select(Excerpt).where(Excerpt.transcript == TEST_TRANSCRIPT)
        ).scalar_one_or_none()
    assert found_excerpt is not None

    # Check fields
    assert found_excerpt.start_ms_from_convo_start == TEST_MS_FROM_CONVO_START
    assert found_excerpt.end_ms_from_convo_start == TEST_MS_FROM_CONVO_END
    assert found_excerpt.transcript == TEST_TRANSCRIPT
    assert found_excerpt.transformed == original_excerpt
    assert found_excerpt.automatically_generated == TEST_BOOLEAN
    assert found_excerpt.visibility == Visibility(TEST_VISIBILITY)
    assert found_excerpt.last_updated == now
    assert found_excerpt.cortico_snippet_ids == []
    assert found_excerpt.duration == TEST_MS_FROM_CONVO_END - TEST_MS_FROM_CONVO_START

    # Check relationships
    assert found_excerpt.audio_id == audio.id
    assert found_excerpt.conversation_record_id == conversation.id
    assert found_excerpt.creator_account_id == account.id
    assert found_excerpt.primary_speaker_persona_id == persona.id

    # Check original excerpt relationship
    assert found_excerpt.original_excerpt_id == (
        excerpt.id if original_excerpt else None
    )
    if original_excerpt:
        assert found_excerpt.original_excerpt is not None
        assert found_excerpt.original_excerpt.id == excerpt.id
    else:
        assert found_excerpt.original_excerpt is None

    # Check additional speaker persona relationship
    assert len(found_excerpt.additional_speaker_personas) == (
        1 if additional_speaker else 0
    )
    assert found_excerpt.additional_speaker_personas == (
        [persona] if additional_speaker else []
    )
    if additional_speaker:
        assert found_excerpt.additional_speaker_personas[0].id == persona.id
        excerpt_additional_speaker_persona_query = (
            select(Persona.id)
            .select_from(Persona)
            .join(Excerpt.additional_speaker_personas.property.secondary)
            .join(Excerpt)
            .where(Excerpt.id == found_excerpt.id)
        )
        excerpt_additional_speaker_persona_result = db_session.execute(
            excerpt_additional_speaker_persona_query
        ).scalar_one_or_none()
        assert excerpt_additional_speaker_persona_result is not None
        assert excerpt_additional_speaker_persona_result == persona.id

    # Check tag relationship
    assert len(found_excerpt.tags) == (1 if associated_tag else 0)
    assert found_excerpt.tags == ([test_excerpt_tag] if associated_tag else [])
    if associated_tag:
        assert found_excerpt.tags[0].id == test_excerpt_tag.id


@pytest.mark.parametrize(
    "use_audio, use_conversation, creator_account, primary_speaker, start_ms, end_ms, "
    "transcript, visibility",
    [
        # (
        #     True,
        #     True,
        #     True,
        #     True,
        #     -1,
        #     TEST_MS_FROM_CONVO_END,
        #     TEST_TRANSCRIPT,
        #     TEST_VISIBILITY,
        # ),
        (
            True,
            True,
            True,
            True,
            None,
            TEST_MS_FROM_CONVO_END,
            TEST_TRANSCRIPT,
            TEST_VISIBILITY,
        ),
        # (
        #     True,
        #     True,
        #     True,
        #     True,
        #     TEST_EXCERPT["start_ms_from_convo_start"],
        #     -1,
        #     TEST_TRANSCRIPT,
        #     TEST_VISIBILITY,
        # ),
        (
            True,
            True,
            True,
            True,
            TEST_MS_FROM_CONVO_START,
            None,
            TEST_TRANSCRIPT,
            TEST_VISIBILITY,
        ),
        # (
        #     True,
        #     True,
        #     True,
        #     True,
        #     TEST_MS_FROM_CONVO_START,
        #     TEST_MS_FROM_CONVO_END,
        #     None,
        #     TEST_VISIBILITY,
        # ),
        # (
        #     True,
        #     True,
        #     True,
        #     True,
        #     TEST_MS_FROM_CONVO_START,
        #     TEST_MS_FROM_CONVO_END,
        #     TEST_TRANSCRIPT,
        #     "wrong_visibility",
        # ),
        (
            False,
            True,
            True,
            True,
            TEST_MS_FROM_CONVO_START,
            TEST_MS_FROM_CONVO_END,
            TEST_TRANSCRIPT,
            TEST_VISIBILITY,
        ),
        (
            True,
            False,
            True,
            True,
            TEST_MS_FROM_CONVO_START,
            TEST_MS_FROM_CONVO_END,
            TEST_TRANSCRIPT,
            TEST_VISIBILITY,
        ),
        (
            True,
            True,
            False,
            True,
            TEST_MS_FROM_CONVO_START,
            TEST_MS_FROM_CONVO_END,
            TEST_TRANSCRIPT,
            TEST_VISIBILITY,
        ),
        (
            True,
            True,
            True,
            False,
            TEST_MS_FROM_CONVO_START,
            TEST_MS_FROM_CONVO_END,
            TEST_TRANSCRIPT,
            TEST_VISIBILITY,
        ),
    ],
)
def test_invalid_excerpt_create(
    db_session: Session,
    audio: Media,
    conversation: Conversation,
    account: Account,
    persona: Persona,
    use_audio: bool,
    use_conversation: bool,
    creator_account: bool,
    primary_speaker: bool,
    start_ms: int | None,
    end_ms: int | None,
    transcript: dict[str, str] | None,
    visibility: str | None,
) -> None:
    """Test creating an excerpt with invalid fields (should fail)."""
    test_audio = audio if use_audio else None
    test_conversation = conversation if use_conversation else None
    test_creator_account = account if creator_account else None
    test_primary_speaker_persona = persona if primary_speaker else None

    with pytest.raises((IntegrityError, TypeError)):
        test_excerpt = Excerpt(
            start_ms_from_convo_start=start_ms,
            end_ms_from_convo_start=end_ms,
            transcript=transcript,
            last_updated=datetime.now(),
            visibility=visibility,
            audio=test_audio,
            conversation_record=test_conversation,
            creator_account=test_creator_account,
            primary_speaker_persona=test_primary_speaker_persona,
        )
        db_session.add(test_excerpt)
        db_session.commit()


def test_excerpt_update(
    db_session: Session,
    audio: Media,
    account: Account,
    conversation: Conversation,
    persona: Persona,
) -> None:
    """Test updating an excerpt."""
    test_excerpt = Excerpt(
        start_ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        end_ms_from_convo_start=TEST_MS_FROM_CONVO_END,
        transcript=TEST_TRANSCRIPT,
        transformed=TEST_BOOLEAN,
        automatically_generated=TEST_BOOLEAN,
        last_updated=datetime.now(),
        visibility=TEST_VISIBILITY,
        audio=audio,
        conversation_record=conversation,
        creator_account=account,
        primary_speaker_persona=persona,
    )
    db_session.add(test_excerpt)
    db_session.commit()

    # Update excerpt
    updated_transcript = {"text": "Updated transcript"}
    test_excerpt.transcript = updated_transcript
    db_session.commit()

    # Verify update
    updated_excerpt = db_session.get(Excerpt, test_excerpt.id)
    assert updated_excerpt is not None
    assert updated_excerpt.transcript == updated_transcript


def test_excerpt_delete(
    db_session: Session,
    audio: Media,
    account: Account,
    conversation: Conversation,
    persona: Persona,
) -> None:
    """Test deleting an excerpt."""
    test_excerpt = Excerpt(
        start_ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        end_ms_from_convo_start=TEST_MS_FROM_CONVO_END,
        transcript=TEST_TRANSCRIPT,
        transformed=TEST_BOOLEAN,
        automatically_generated=TEST_BOOLEAN,
        last_updated=datetime.now(),
        visibility=TEST_VISIBILITY,
        audio=audio,
        conversation_record=conversation,
        creator_account=account,
        primary_speaker_persona=persona,
    )
    db_session.add(test_excerpt)
    db_session.commit()

    # Delete excerpt
    db_session.delete(test_excerpt)
    db_session.commit()

    # Verify deletion
    assert db_session.get(Excerpt, test_excerpt.id) is None


def test_not_cascading_excerpt_delete(
    db_session: Session,
    audio: Media,
    account: Account,
    conversation: Conversation,
    excerpt: Excerpt,
    persona: Persona,
    structural_tag: Tag,
) -> None:
    """
    Verify deleting excerpt does not delete the original associated account, persona,
    excerpt, or tag, but does delete the excerpt tag.
    """
    additional_speaker = Persona(
        name="Additional speaker",
        voice_color="#FFF",
        account=account,
    )
    db_session.add(additional_speaker)
    db_session.flush()

    test_excerpt = Excerpt(
        start_ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        end_ms_from_convo_start=TEST_MS_FROM_CONVO_END,
        transcript=TEST_TRANSCRIPT,
        transformed=TEST_BOOLEAN,
        automatically_generated=TEST_BOOLEAN,
        last_updated=datetime.now(),
        visibility=TEST_VISIBILITY,
        audio=audio,
        conversation_record=conversation,
        creator_account=account,
        primary_speaker_persona=persona,
        original_excerpt=excerpt,
        additional_speaker_personas=[additional_speaker],
    )
    db_session.add(test_excerpt)
    db_session.flush()

    # Create excerpt tag
    test_excerpt_tag = ExcerptTag(
        added_at_timestamp=datetime.now(),
        display_order_index=TEST_ORDER_INDEX,
        excerpt=test_excerpt,
        tag=structural_tag,
        added_by_account=account,
    )
    db_session.add(test_excerpt_tag)
    db_session.flush()

    # Add excerpt tag to excerpt
    test_excerpt.tags.append(test_excerpt_tag)
    db_session.commit()

    # Delete excerpt
    db_session.delete(test_excerpt)
    db_session.commit()

    # Should not delete account, persona, original excerpt, or tag
    assert db_session.get(Account, account.id) is not None
    assert db_session.get(Persona, persona.id) is not None
    assert db_session.get(Persona, additional_speaker.id) is not None
    assert db_session.get(Excerpt, excerpt.id) is not None
    assert db_session.get(Tag, structural_tag.id) is not None

    # Should delete excerpt tag
    assert db_session.get(ExcerptTag, test_excerpt_tag.id) is None


def test_end_after_start_validation(
    db_session: Session,
    audio: Media,
    account: Account,
    conversation: Conversation,
    persona: Persona,
) -> None:
    pass
    """Test creating an excerpt with end ms before start ms (should fail)."""
    with pytest.raises(IntegrityError):
        test_excerpt = Excerpt(
            start_ms_from_convo_start=TEST_MS_FROM_CONVO_END,
            end_ms_from_convo_start=TEST_MS_FROM_CONVO_START,
            transcript=TEST_TRANSCRIPT,
            transformed=False,
            automatically_generated=TEST_BOOLEAN,
            last_updated=datetime.now(),
            visibility=TEST_VISIBILITY,
            audio=audio,
            conversation_record=conversation,
            creator_account=account,
            primary_speaker_persona=persona,
        )
        db_session.add(test_excerpt)
        db_session.commit()


# def test_transformed_original_excerpt_check_constraint(
#     db_session: Session,
#     audio: Media,
#     account: Account,
#     conversation: Conversation,
#     persona: Persona,
# ) -> None:
#     """
#     Test creating an excerpt with transformed and original excerpt (should fail).
#     """
#     with pytest.raises(ValueError):
#         test_excerpt = Excerpt(
#             start_ms_from_convo_start=TEST_MS_FROM_CONVO_START,
#             end_ms_from_convo_start=TEST_MS_FROM_CONVO_END,
#             transcript=TEST_TRANSCRIPT,
#             transformed=True,
#             automatically_generated=TEST_BOOLEAN,
#             last_updated=datetime.now(),
#             visibility=TEST_VISIBILITY,
#             audio=audio,
#             conversation_record=conversation,
#             creator_account=account,
#             primary_speaker_persona=persona,
#         )
#         db_session.add(test_excerpt)
#         db_session.flush()


def test_excerpt_repr(
    db_session: Session,
    audio: Media,
    account: Account,
    conversation: Conversation,
    persona: Persona,
) -> None:
    """Test excerpt string representation."""
    test_excerpt = Excerpt(
        start_ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        end_ms_from_convo_start=TEST_MS_FROM_CONVO_END,
        transcript=TEST_TRANSCRIPT,
        transformed=TEST_BOOLEAN,
        automatically_generated=TEST_BOOLEAN,
        last_updated=datetime.now(),
        visibility=TEST_VISIBILITY,
        audio=audio,
        conversation_record=conversation,
        creator_account=account,
        primary_speaker_persona=persona,
    )
    db_session.add(test_excerpt)
    db_session.commit()

    expected_repr = (
        f"<Excerpt(id={test_excerpt.id},location={test_excerpt.share_location},"
        f"convo={test_excerpt.conversation_record},"
        f"transformed={test_excerpt.transformed})>"
    )
    assert repr(test_excerpt) == expected_repr
