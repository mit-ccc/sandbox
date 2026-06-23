"""Tests the ConversionVoice model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import ConversionVoice, Tag
from tests.constants import (
    TEST_COLOR,
    TEST_NAME,
    TEST_VOICE_MODEL,
    TEST_VOICE_MODEL_IDENTIFIER,
)


@pytest.mark.parametrize("use_tag", [True, False])
def test_conversion_voice_create(
    db_session: Session, identity_tag: Tag, use_tag: bool
) -> None:
    """Test creating conversion voice."""
    test_conversion_voice = ConversionVoice(
        name=TEST_NAME,
        color=TEST_COLOR,
        conversion_model=TEST_VOICE_MODEL,
        conversion_model_identifier=TEST_VOICE_MODEL_IDENTIFIER,
        meronymity_tags=[identity_tag] if use_tag else [],
    )
    db_session.add(test_conversion_voice)
    db_session.commit()

    # Find conversion voice
    found_voice = db_session.execute(
        select(ConversionVoice).where(
            ConversionVoice.conversion_model_identifier
            == test_conversion_voice.conversion_model_identifier
        )
    ).scalar_one_or_none()
    assert found_voice is not None

    # Check fields
    assert found_voice.name == TEST_NAME
    assert found_voice.color == TEST_COLOR
    assert found_voice.conversion_model == TEST_VOICE_MODEL
    assert found_voice.conversion_model_identifier == TEST_VOICE_MODEL_IDENTIFIER

    # Check tag relationship
    assert len(found_voice.meronymity_tags) == (1 if use_tag else 0)
    assert found_voice.meronymity_tags == ([identity_tag] if use_tag else [])
    if use_tag:
        assert found_voice.meronymity_tags[0].id == identity_tag.id
        conversion_voice_tag_query = (
            select(Tag.id)
            .select_from(Tag)
            .join(ConversionVoice.meronymity_tags.property.secondary)
            .join(ConversionVoice)
            .where(ConversionVoice.id == found_voice.id)
        )
        conversion_voice_tag_result = db_session.execute(
            conversion_voice_tag_query
        ).scalar_one_or_none()
        assert conversion_voice_tag_result is not None
        assert conversion_voice_tag_result == identity_tag.id


@pytest.mark.parametrize(
    "name, color, conversion_model, conversion_model_identifier, use_tag",
    [
        (None, TEST_COLOR, TEST_VOICE_MODEL, TEST_VOICE_MODEL_IDENTIFIER, False),
        (TEST_NAME, "green", TEST_VOICE_MODEL, TEST_VOICE_MODEL_IDENTIFIER, False),
        (TEST_NAME, TEST_COLOR, None, TEST_VOICE_MODEL_IDENTIFIER, False),
        (TEST_NAME, TEST_COLOR, TEST_VOICE_MODEL, None, False),
        (
            TEST_NAME,
            TEST_COLOR,
            TEST_VOICE_MODEL,
            TEST_VOICE_MODEL_IDENTIFIER,
            True,
        ),  # Test structural tag
    ],
)
def test_invalid_conversion_voice_create(
    db_session: Session,
    structural_tag: Tag,
    name: str | None,
    color: str | None,
    conversion_model: str | None,
    conversion_model_identifier: str | None,
    use_tag: bool,
) -> None:
    """Test creating a conversion voice with invalid fields (should fail)."""
    test_tags = [structural_tag] if use_tag else []
    with pytest.raises((IntegrityError, ValueError)):
        test_conversion_voice = ConversionVoice(
            name=name,
            color=color,
            conversion_model=conversion_model,
            conversion_model_identifier=conversion_model_identifier,
            meronymity_tags=test_tags,
        )
        db_session.add(test_conversion_voice)
        db_session.commit()


def test_conversion_voice_update(db_session: Session) -> None:
    """Test updating conversion voice."""
    test_conversion_voice = ConversionVoice(
        name=TEST_NAME,
        color=TEST_COLOR,
        conversion_model=TEST_VOICE_MODEL,
        conversion_model_identifier=TEST_VOICE_MODEL_IDENTIFIER,
    )
    db_session.add(test_conversion_voice)
    db_session.commit()

    # Update voice name
    updated_name = f"{TEST_NAME}_updated"
    test_conversion_voice.name = updated_name
    db_session.commit()

    # Verify update
    updated_voice = db_session.get(ConversionVoice, test_conversion_voice.id)
    assert updated_voice is not None
    assert updated_voice.name == updated_name


def test_conversion_voice_delete(db_session: Session) -> None:
    """Test deleting conversion voice."""
    test_conversion_voice = ConversionVoice(
        name=TEST_NAME,
        color=TEST_COLOR,
        conversion_model=TEST_VOICE_MODEL,
        conversion_model_identifier=TEST_VOICE_MODEL_IDENTIFIER,
    )
    db_session.add(test_conversion_voice)
    db_session.commit()

    # Delete voice
    db_session.delete(test_conversion_voice)
    db_session.commit()

    # Verify deletion
    assert db_session.get(ConversionVoice, test_conversion_voice.id) is None


def test_not_cascading_conversion_voice_delete(
    db_session: Session, identity_tag: Tag
) -> None:
    """Verify deleting conversion voice doesn't delete associated tag."""
    test_conversion_voice = ConversionVoice(
        name=TEST_NAME,
        color=TEST_COLOR,
        conversion_model=TEST_VOICE_MODEL,
        conversion_model_identifier=TEST_VOICE_MODEL_IDENTIFIER,
        meronymity_tags=[identity_tag],
    )
    db_session.add(test_conversion_voice)
    db_session.commit()

    # Delete conversion voice
    db_session.delete(test_conversion_voice)
    db_session.commit()

    # Should not delete tag
    assert db_session.get(Tag, identity_tag.id) is not None


def test_conversion_voice_identifier_uniqueness_constraint(db_session: Session) -> None:
    """Test conversion voice identifier uniqueness constraint."""
    test_conversion_voice = ConversionVoice(
        name=TEST_NAME,
        color=TEST_COLOR,
        conversion_model=TEST_VOICE_MODEL,
        conversion_model_identifier=TEST_VOICE_MODEL_IDENTIFIER,
    )
    db_session.add(test_conversion_voice)
    db_session.commit()

    with pytest.raises(IntegrityError):
        db_session.add(
            ConversionVoice(
                name=f"{TEST_NAME}_2",
                color=TEST_COLOR,
                conversion_model=TEST_VOICE_MODEL,
                conversion_model_identifier=TEST_VOICE_MODEL_IDENTIFIER,
            )
        )
        db_session.commit()


def test_conversion_voice_repr(db_session: Session, identity_tag: Tag) -> None:
    """Test conversion voice string representation."""
    test_conversion_voice = ConversionVoice(
        name=TEST_NAME,
        color=TEST_COLOR,
        conversion_model=TEST_VOICE_MODEL,
        conversion_model_identifier=TEST_VOICE_MODEL_IDENTIFIER,
        meronymity_tags=[identity_tag],
    )
    db_session.add(test_conversion_voice)
    db_session.commit()

    expected_repr = (
        f"<ConversionVoice(id={test_conversion_voice.id},"
        f"conversion_model='{test_conversion_voice.conversion_model_identifier}',"
        f"tags={test_conversion_voice.meronymity_tags})>"
    )
    assert repr(test_conversion_voice) == expected_repr
