"""Tests the MedleyExcerpt model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Account, Excerpt, Media, Medley, MedleyExcerpt
from tests.constants import (
    TEST_BOOLEAN,
    TEST_MS_FROM_CONVO_END,
    TEST_MS_FROM_CONVO_START,
    TEST_ORDER_INDEX,
    TEST_TITLE,
)


@pytest.fixture(scope="function")
def medley(db_session: Session, account: Account, audio: Media) -> Medley:
    """Create a test medley."""
    medley = Medley(
        title=TEST_TITLE,
        captioning=TEST_BOOLEAN,
        audio=audio,
        creator_account=account,
    )
    db_session.add(medley)
    db_session.flush()
    return medley


def test_medley_excerpt_create(
    db_session: Session, account: Account, medley: Medley, excerpt: Excerpt
) -> None:
    """Test creating medley excerpt."""
    test_medley_excerpt = MedleyExcerpt(
        start_ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        end_ms_from_convo_start=TEST_MS_FROM_CONVO_END,
        track_order_index=TEST_ORDER_INDEX,
        added_by_account=account,
        excerpt=excerpt,
        medley=medley,
    )
    db_session.add(test_medley_excerpt)
    db_session.commit()

    found_medley_excerpt = db_session.execute(
        select(MedleyExcerpt).where(
            MedleyExcerpt.excerpt_id == excerpt.id,
            MedleyExcerpt.medley_id == medley.id,
        )
    ).scalar_one_or_none()
    assert found_medley_excerpt is not None

    # Check fields
    assert found_medley_excerpt.start_ms_from_convo_start == TEST_MS_FROM_CONVO_START
    assert found_medley_excerpt.end_ms_from_convo_start == TEST_MS_FROM_CONVO_END
    assert found_medley_excerpt.track_order_index == TEST_ORDER_INDEX

    # Check relationships
    assert found_medley_excerpt.added_by_account_id == account.id
    assert found_medley_excerpt.excerpt_id == excerpt.id
    assert found_medley_excerpt.medley_id == medley.id


@pytest.mark.parametrize(
    "use_account, use_excerpt, use_medley, start_ms_from_convo_start, "
    "track_order_index",
    [
        (True, True, True, "invalid_start_ms", TEST_ORDER_INDEX),
        # (True, True, True, -1, TEST_ORDER_INDEX),
        (True, True, True, None, TEST_ORDER_INDEX),
        # (True, True, True, TEST_MS_FROM_CONVO_START, "invalid_index"),
        (True, True, True, TEST_MS_FROM_CONVO_START, None),
        (False, True, True, TEST_MS_FROM_CONVO_START, TEST_ORDER_INDEX),
        (True, False, True, TEST_MS_FROM_CONVO_START, TEST_ORDER_INDEX),
        (True, True, False, TEST_MS_FROM_CONVO_START, TEST_ORDER_INDEX),
    ],
)
def test_invalid_medley_excerpt_create(
    db_session: Session,
    account: Account,
    medley: Medley,
    excerpt: Excerpt,
    use_account: bool,
    use_excerpt: bool,
    use_medley: bool,
    start_ms_from_convo_start: int | None,
    track_order_index: int | None,
) -> None:
    """Test creating medley excerpt with invalid fields (should fail)."""
    test_account = account if use_account else None
    test_excerpt = excerpt if use_excerpt else None
    test_medley = medley if use_medley else None

    with pytest.raises((IntegrityError, TypeError)):
        # Create medley excerpt
        test_medley_excerpt = MedleyExcerpt(
            start_ms_from_convo_start=start_ms_from_convo_start,
            end_ms_from_convo_start=(
                start_ms_from_convo_start + 1000 if start_ms_from_convo_start else 1000
            ),
            track_order_index=track_order_index,
            added_by_account=test_account,
            excerpt=test_excerpt,
            medley=test_medley,
        )
        db_session.add(test_medley_excerpt)
        db_session.commit()


def test_medley_excerpt_update(
    db_session: Session, account: Account, medley: Medley, excerpt: Excerpt
) -> None:
    """Test updating medley excerpt."""
    test_medley_excerpt = MedleyExcerpt(
        start_ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        end_ms_from_convo_start=TEST_MS_FROM_CONVO_END,
        track_order_index=TEST_ORDER_INDEX,
        added_by_account=account,
        excerpt=excerpt,
        medley=medley,
    )
    db_session.add(test_medley_excerpt)
    db_session.commit()

    # Update medley excerpt
    test_medley_excerpt.track_order_index = TEST_ORDER_INDEX + 1
    db_session.commit()

    # Verify update
    found_medley_excerpt = db_session.get(MedleyExcerpt, test_medley_excerpt.id)
    assert found_medley_excerpt is not None
    assert found_medley_excerpt.track_order_index == TEST_ORDER_INDEX + 1


def test_medley_excerpt_delete(
    db_session: Session, account: Account, medley: Medley, excerpt: Excerpt
) -> None:
    """Test deleting medley excerpt."""
    test_medley_excerpt = MedleyExcerpt(
        start_ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        end_ms_from_convo_start=TEST_MS_FROM_CONVO_END,
        track_order_index=TEST_ORDER_INDEX,
        added_by_account=account,
        excerpt=excerpt,
        medley=medley,
    )
    db_session.add(test_medley_excerpt)
    db_session.commit()

    # Delete medley excerpt
    db_session.delete(test_medley_excerpt)
    db_session.commit()

    # Verify deletion
    assert db_session.get(MedleyExcerpt, test_medley_excerpt.id) is None


def test_not_cascading_medley_excerpt_delete(
    db_session: Session, account: Account, medley: Medley, excerpt: Excerpt
) -> None:
    """
    Verify deleting medley excerpt does not delete associated account, excerpt,
    or medley.
    """
    test_medley_excerpt = MedleyExcerpt(
        start_ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        end_ms_from_convo_start=TEST_MS_FROM_CONVO_END,
        track_order_index=TEST_ORDER_INDEX,
        added_by_account=account,
        excerpt=excerpt,
        medley=medley,
    )
    db_session.add(test_medley_excerpt)
    db_session.commit()

    # Delete medley excerpt
    db_session.delete(test_medley_excerpt)
    db_session.commit()

    # Should not delete account, excerpt, or medley
    assert db_session.get(Account, account.id) is not None
    assert db_session.get(Excerpt, excerpt.id) is not None
    assert db_session.get(Medley, medley.id) is not None


def test_medley_excerpt_repr(
    db_session: Session, account: Account, medley: Medley, excerpt: Excerpt
) -> None:
    """Test medley excerpt string representation."""
    test_medley_excerpt = MedleyExcerpt(
        start_ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        end_ms_from_convo_start=TEST_MS_FROM_CONVO_END,
        track_order_index=TEST_ORDER_INDEX,
        added_by_account=account,
        excerpt=excerpt,
        medley=medley,
    )
    db_session.add(test_medley_excerpt)
    db_session.commit()

    expected_repr = f"<MedleyExcerpt(medley_id={medley.id},excerpt={excerpt})>"
    assert repr(test_medley_excerpt) == expected_repr
