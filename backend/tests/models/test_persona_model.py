"""Tests the Persona model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Account, ConversionVoice, Media, Persona, Tag
from tests.constants import (
    TEST_COLOR,
    TEST_NAME,
    TEST_VOICE_MODEL,
    TEST_VOICE_MODEL_IDENTIFIER,
)


@pytest.fixture(scope="function")
def conversion_voice(db_session: Session) -> ConversionVoice:
    """Create a test conversion voice."""
    conversion_voice = ConversionVoice(
        name=TEST_NAME,
        color=TEST_COLOR,
        conversion_model=TEST_VOICE_MODEL,
        conversion_model_identifier=TEST_VOICE_MODEL_IDENTIFIER,
    )
    db_session.add(conversion_voice)
    db_session.flush()
    return conversion_voice


@pytest.fixture(scope="function")
def parent_persona(db_session: Session, account: Account) -> Persona:
    """Create a test parent persona."""
    parent_persona = Persona(
        name=f"{TEST_NAME}_parent",
        voice_color=TEST_COLOR,
        account=account,
    )
    db_session.add(parent_persona)
    db_session.flush()
    return parent_persona


@pytest.mark.parametrize(
    "use_media, use_conversion_voice, use_tag, use_parent_persona",
    [
        (False, False, False, False),
        (True, False, False, False),
        (False, True, False, False),
        (False, False, True, False),
        (False, False, False, True),
    ],
)
def test_persona_create(
    db_session: Session,
    account: Account,
    image: Media,
    conversion_voice: ConversionVoice,
    identity_tag: Tag,
    parent_persona: Persona,
    use_media: bool,
    use_conversion_voice: bool,
    use_tag: bool,
    use_parent_persona: bool,
) -> None:
    """Test creating persona."""
    test_persona = Persona(
        name=TEST_NAME,
        voice_color=TEST_COLOR,
        account=account,
        avatar_image=image if use_media else None,
        conversion_voice=conversion_voice if use_conversion_voice else None,
        meronymity_tags=[identity_tag] if use_tag else [],
        parent_persona=parent_persona if use_parent_persona else None,
    )
    db_session.add(test_persona)
    db_session.commit()

    found_persona = db_session.execute(
        select(Persona).where(
            Persona.name == TEST_NAME,
            Persona.account_id == account.id,
        )
    ).scalar_one_or_none()
    assert found_persona is not None

    # Check fields
    assert found_persona.name == TEST_NAME
    assert found_persona.voice_color == TEST_COLOR

    # Check relationships
    assert found_persona.account_id == account.id
    assert found_persona.avatar_image_id == (image.id if use_media else None)
    assert found_persona.conversion_voice_id == (
        conversion_voice.id if use_conversion_voice else None
    )
    assert found_persona.parent_persona_id == (
        parent_persona.id if use_parent_persona else None
    )
    assert len(found_persona.meronymity_tags) == (1 if use_tag else 0)
    assert found_persona.meronymity_tags == ([identity_tag] if use_tag else [])
    if use_tag:
        assert found_persona.meronymity_tags[0].id == identity_tag.id


@pytest.mark.parametrize(
    "name, voice_color, use_account",
    [
        # ("", TEST_COLOR, True),
        (None, TEST_COLOR, True),
        (TEST_NAME, "invalid_color", True),
        (TEST_NAME, None, True),
        (TEST_NAME, TEST_COLOR, False),
    ],
)
def test_invalid_persona_create(
    db_session: Session,
    account: Account,
    name: str,
    voice_color: str,
    use_account: bool,
) -> None:
    """Test creating persona with invalid data (should fail)."""
    test_account = account if use_account else None
    with pytest.raises((IntegrityError, ValueError, TypeError)):
        test_persona = Persona(name=name, voice_color=voice_color, account=test_account)
        db_session.add(test_persona)
        db_session.commit()


def test_persona_update(db_session: Session, account: Account) -> None:
    """Test updating persona."""
    test_persona = Persona(
        name=TEST_NAME,
        voice_color=TEST_COLOR,
        account=account,
    )
    db_session.add(test_persona)
    db_session.commit()

    # Update persona name
    updated_name = f"{TEST_NAME}_updated"
    test_persona.name = updated_name
    db_session.commit()

    # Verify update
    updated_persona = db_session.get(Persona, test_persona.id)
    assert updated_persona is not None
    assert updated_persona.name == updated_name


def test_persona_delete(db_session: Session, account: Account) -> None:
    """Test deleting persona."""
    test_persona = Persona(
        name=TEST_NAME,
        voice_color=TEST_COLOR,
        account=account,
    )
    db_session.add(test_persona)
    db_session.commit()

    # Delete persona
    db_session.delete(test_persona)
    db_session.commit()

    # Verify persona deleted
    assert db_session.get(Persona, test_persona.id) is None


def test_not_cascading_persona_delete(
    db_session: Session,
    account: Account,
    image: Media,
    conversion_voice: ConversionVoice,
    identity_tag: Tag,
    parent_persona: Persona,
) -> None:
    """
    Verify deleting persona does not delete associated media, conversion voice, tag,
    parent persona, or account.
    """
    test_persona = Persona(
        name=TEST_NAME,
        voice_color=TEST_COLOR,
        account=account,
        avatar_image=image,
        conversion_voice=conversion_voice,
        meronymity_tags=[identity_tag],
        parent_persona=parent_persona,
    )
    db_session.add(test_persona)
    db_session.commit()

    # Delete persona
    db_session.delete(test_persona)
    db_session.commit()

    # Should not delete media, conversion voice, tag, parent persona, or account
    assert db_session.get(Media, image.id) is not None
    assert db_session.get(ConversionVoice, conversion_voice.id) is not None
    assert db_session.get(Tag, identity_tag.id) is not None
    assert db_session.get(Persona, parent_persona.id) is not None
    assert db_session.get(Account, account.id) is not None


def test_invalid_persona_meronymity_tag(
    db_session: Session, account: Account, structural_tag: Tag
) -> None:
    """Test creating persona with invalid meronymity tag (should fail)."""
    with pytest.raises(ValueError):
        test_persona = Persona(
            name=TEST_NAME,
            voice_color=TEST_COLOR,
            account=account,
            meronymity_tags=[structural_tag],
        )
        db_session.add(test_persona)
        db_session.commit()


def test_persona_repr(
    db_session: Session, account: Account, conversion_voice: ConversionVoice
) -> None:
    """Test persona string representation."""
    test_persona = Persona(
        name=TEST_NAME,
        voice_color=TEST_COLOR,
        account=account,
        conversion_voice=conversion_voice,
    )
    db_session.add(test_persona)
    db_session.commit()

    expected_repr = (
        f"<Persona(id={test_persona.id},name='{test_persona.name}',"
        f"account={test_persona.account},tags=[],parent=None,"
        f"voice={test_persona.conversion_voice})>"
    )
    assert repr(test_persona) == expected_repr
