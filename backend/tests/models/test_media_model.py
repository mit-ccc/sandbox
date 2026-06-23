"""Tests the Media model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Media
from app.models.enums import MediaType
from tests.constants import AUDIO, TEST_NAME

TEST_S3_LINK = "https://s3.example.com/media"


def test_media_create(db_session: Session) -> None:
    """Test creating media."""
    test_media = Media(name=TEST_NAME, type=AUDIO, s3_link=TEST_S3_LINK)
    db_session.add(test_media)
    db_session.commit()

    found_media = db_session.execute(
        select(Media).where(Media.name == TEST_NAME)
    ).scalar_one_or_none()
    assert found_media is not None

    # Check fields
    assert found_media.name == TEST_NAME
    assert found_media.type == MediaType(AUDIO)
    assert found_media.s3_link == TEST_S3_LINK


@pytest.mark.parametrize(
    "name, type, s3_link",
    [
        (None, AUDIO, TEST_S3_LINK),
        (TEST_NAME, None, TEST_S3_LINK),
        (TEST_NAME, AUDIO, None),
    ],
)
def test_invalid_media_create(
    db_session: Session, name: str, type: MediaType, s3_link: str
) -> None:
    """Test creating media with invalid fields (should fail)."""
    with pytest.raises(IntegrityError):
        test_media = Media(name=name, type=type, s3_link=s3_link)
        db_session.add(test_media)
        db_session.commit()


def test_media_update(db_session: Session) -> None:
    """Test updating media."""
    test_media = Media(name=TEST_NAME, type=AUDIO, s3_link=TEST_S3_LINK)
    db_session.add(test_media)
    db_session.commit()

    # Update media
    updated_name = f"{TEST_NAME}_updated"
    test_media.name = updated_name
    db_session.commit()

    # Verify update
    updated_media = db_session.get(Media, test_media.id)
    assert updated_media is not None
    assert updated_media.name == updated_name


def test_media_delete(db_session: Session) -> None:
    """Test deleting media."""
    test_media = Media(name=TEST_NAME, type=AUDIO, s3_link=TEST_S3_LINK)
    db_session.add(test_media)
    db_session.commit()

    # Delete media
    db_session.delete(test_media)
    db_session.commit()

    # Verify deletion
    assert db_session.get(Media, test_media.id) is None


def test_media_s3_link_uniqueness_constraint(db_session: Session) -> None:
    """Test S3 link uniqueness constraint."""
    test_media = Media(name=TEST_NAME, type=AUDIO, s3_link=TEST_S3_LINK)
    db_session.add(test_media)
    db_session.commit()

    with pytest.raises(IntegrityError):
        # Try to create media with same S3 link (should fail)
        db_session.add(
            Media(
                name=TEST_NAME,
                type=AUDIO,
                s3_link=TEST_S3_LINK,
            )
        )
        db_session.commit()


def test_media_repr(db_session: Session) -> None:
    """Test media string representation."""
    test_media = Media(name=TEST_NAME, type=AUDIO, s3_link=TEST_S3_LINK)
    db_session.add(test_media)
    db_session.commit()

    expected_repr = (
        f"<Media(id={test_media.id},name='{test_media.name}',s3_link="
        f"'{test_media.s3_link}')>"
    )
    assert repr(test_media) == expected_repr
