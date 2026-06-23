"""Tests the Medley model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from app.models import Account, Excerpt, Media, Medley, MedleyExcerpt
from tests.constants import TEST_BOOLEAN, TEST_TITLE


@pytest.mark.parametrize(
    "additional_media, cover_image, medley_excerpt",
    [
        (False, False, False),
        (True, False, False),
        (False, True, False),
        (False, False, True),
        (True, True, True),
    ],
)
def test_medley_create(
    db_session: Session,
    account: Account,
    audio: Media,
    excerpt: Excerpt,
    image: Media,
    additional_media: bool,
    cover_image: bool,
    medley_excerpt: bool,
) -> None:
    """Test creating medley."""
    test_cover_image = image if cover_image else None
    test_additional_media = [audio] if additional_media else []

    test_medley = Medley(
        title=TEST_TITLE,
        captioning=TEST_BOOLEAN,
        audio=audio,
        creator_account=account,
        cover_image=test_cover_image,
        additional_media=test_additional_media,
    )
    db_session.add(test_medley)
    db_session.flush()

    if medley_excerpt:
        test_medley_excerpt = MedleyExcerpt(
            excerpt=excerpt,
            excerpt_id=excerpt.id,
            medley_id=test_medley.id,
            added_by_account=account,
            track_order_index=0,
            start_ms_from_convo_start=excerpt.start_ms_from_convo_start,
            end_ms_from_convo_start=excerpt.end_ms_from_convo_start,
        )
        db_session.add(test_medley_excerpt)
        db_session.flush()

        # Add medley excerpt to medley
        test_medley.excerpts.append(test_medley_excerpt)
        db_session.add(test_medley)

    # Commit changes
    db_session.commit()

    # Find medley
    found_medley = db_session.execute(
        select(Medley).where(Medley.title == TEST_TITLE)
    ).scalar_one_or_none()
    assert found_medley is not None

    # Check fields
    assert found_medley.title == TEST_TITLE
    assert found_medley.captioning == TEST_BOOLEAN

    # Check relationships
    assert found_medley.audio_id == audio.id
    assert found_medley.creator_account_id == account.id
    assert found_medley.cover_image_id == (image.id if cover_image else None)

    # Check additional media relationshp
    assert len(found_medley.additional_media) == (1 if additional_media else 0)
    assert found_medley.additional_media == ([audio] if additional_media else [])
    if additional_media:
        assert found_medley.additional_media[0].id == audio.id

    # Check excerpt relationship
    assert len(found_medley.excerpts) == (1 if medley_excerpt else 0)
    assert found_medley.excerpts == ([test_medley_excerpt] if medley_excerpt else [])
    if medley_excerpt:
        assert found_medley.excerpts[0].id == test_medley_excerpt.id


@pytest.mark.parametrize(
    "title, captioning, use_audio, use_account",
    [
        (None, TEST_BOOLEAN, True, True),
        (TEST_TITLE, "yes", True, True),
        (TEST_TITLE, TEST_BOOLEAN, False, True),
        (TEST_TITLE, TEST_BOOLEAN, True, False),
    ],
)
def test_invalid_medley_create(
    db_session: Session,
    account: Account,
    audio: Media,
    title: str,
    captioning: bool,
    use_audio: bool,
    use_account: bool,
) -> None:
    """Test creating medley with invalid data (should fail)."""
    with pytest.raises((IntegrityError, StatementError)):
        medley = Medley(
            title=title,
            captioning=captioning,
            audio=audio if use_audio else None,
            creator_account=account if use_account else None,
        )
        db_session.add(medley)
        db_session.commit()


def test_medley_update(db_session: Session, account: Account, audio: Media) -> None:
    """Test updating medley."""
    test_medley = Medley(
        title=TEST_TITLE, captioning=TEST_BOOLEAN, audio=audio, creator_account=account
    )
    db_session.add(test_medley)
    db_session.commit()

    # Update medley
    updated_title = f"{TEST_TITLE}_updated"
    test_medley.title = updated_title
    db_session.commit()

    # Verify update
    updated_medley = db_session.get(Medley, test_medley.id)
    assert updated_medley is not None
    assert updated_medley.title == updated_title


def test_medley_delete(db_session: Session, account: Account, audio: Media) -> None:
    """Test deleting medley."""
    test_medley = Medley(
        title=TEST_TITLE, captioning=TEST_BOOLEAN, audio=audio, creator_account=account
    )
    db_session.add(test_medley)
    db_session.commit()

    # Delete medley
    db_session.delete(test_medley)
    db_session.commit()

    # Verify deletion
    assert db_session.get(Medley, test_medley.id) is None


def test_medley_delete_relationships(
    db_session: Session,
    account: Account,
    audio: Media,
    excerpt: Excerpt,
    image: Media,
) -> None:
    """Verify deleting medley deletes medley excerpt but not media or excerpt."""
    test_medley = Medley(
        title=TEST_TITLE,
        captioning=TEST_BOOLEAN,
        audio=audio,
        creator_account=account,
        cover_image=image,
        additional_media=[audio],
    )
    db_session.add(test_medley)
    db_session.flush()

    test_medley_excerpt = MedleyExcerpt(
        excerpt=excerpt,
        excerpt_id=excerpt.id,
        medley_id=test_medley.id,
        added_by_account=account,
        track_order_index=1,
        start_ms_from_convo_start=excerpt.start_ms_from_convo_start,
        end_ms_from_convo_start=excerpt.end_ms_from_convo_start,
    )
    db_session.add(test_medley_excerpt)
    db_session.flush()

    # Add medley excerpt to medley
    test_medley.excerpts.append(test_medley_excerpt)
    db_session.add(test_medley)
    db_session.commit()

    # Delete medley
    db_session.delete(test_medley)
    db_session.commit()

    # Should delete medley excerpt and cover image
    assert db_session.get(MedleyExcerpt, test_medley_excerpt.id) is None
    assert db_session.get(Media, image.id) is None

    # Should not cascade delete media or excerpt
    assert db_session.get(Media, audio.id) is not None
    assert db_session.get(Excerpt, excerpt.id) is not None


def test_medley_audio_validation(
    db_session: Session, account: Account, image: Media
) -> None:
    """Verify medley audio type validation."""
    with pytest.raises(ValueError):
        test_medley = Medley(
            title=TEST_TITLE,
            captioning=TEST_BOOLEAN,
            audio=image,
            creator_account=account,
        )
        db_session.add(test_medley)
        db_session.commit()


def test_medley_cover_image_validation(
    db_session: Session, account: Account, audio: Media
) -> None:
    """Verify medley cover image validation."""
    with pytest.raises(ValueError):
        test_medley = Medley(
            title=TEST_TITLE,
            captioning=TEST_BOOLEAN,
            audio=audio,
            creator_account=account,
            cover_image=audio,
        )
        db_session.add(test_medley)
        db_session.commit()


def test_medley_repr(
    db_session: Session, account: Account, audio: Media, excerpt: Excerpt
) -> None:
    """Test medley string representation."""
    test_medley = Medley(
        title=TEST_TITLE, captioning=TEST_BOOLEAN, audio=audio, creator_account=account
    )
    db_session.add(test_medley)
    db_session.commit()

    test_medley_excerpt = MedleyExcerpt(
        excerpt=excerpt,
        medley=test_medley,
        added_by_account=account,
        track_order_index=1,
        start_ms_from_convo_start=excerpt.start_ms_from_convo_start,
        end_ms_from_convo_start=excerpt.end_ms_from_convo_start,
    )
    db_session.add(test_medley_excerpt)
    db_session.commit()

    expected_repr = (
        f"<Medley(id={test_medley.id},title='{test_medley.title}',"
        f"excerpts={[test_medley_excerpt]})>"
    )
    assert repr(test_medley) == expected_repr
