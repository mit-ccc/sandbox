"""Tests the ExcerptTag model."""

from datetime import datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Account, Excerpt, ExcerptTag, Tag
from tests.constants import TEST_ORDER_INDEX


def test_excerpt_tag_create(
    db_session: Session, account: Account, excerpt: Excerpt, structural_tag: Tag
) -> None:
    """Test creating an excerpt tag."""
    now = datetime.now()
    test_excerpt_tag = ExcerptTag(
        added_at_timestamp=now,
        display_order_index=TEST_ORDER_INDEX,
        added_by_account=account,
        excerpt=excerpt,
        tag=structural_tag,
    )
    db_session.add(test_excerpt_tag)
    db_session.commit()

    found_excerpt_tag = db_session.execute(
        select(ExcerptTag).where(
            ExcerptTag.excerpt_id == excerpt.id,
            ExcerptTag.tag_id == structural_tag.id,
        )
    ).scalar_one_or_none()
    assert found_excerpt_tag is not None

    # Check fields
    assert found_excerpt_tag.added_at_timestamp == now
    assert found_excerpt_tag.display_order_index == TEST_ORDER_INDEX

    # Check relationships
    assert found_excerpt_tag.added_by_account_id == account.id
    assert found_excerpt_tag.excerpt_id == excerpt.id
    assert found_excerpt_tag.tag_id == structural_tag.id


@pytest.mark.parametrize(
    "display_order_index, use_account, use_excerpt, use_tag",
    [
        (None, True, True, True),
        # ("invalid_index", True, True, True),
        (TEST_ORDER_INDEX, False, True, True),
        (TEST_ORDER_INDEX, True, False, True),
        (TEST_ORDER_INDEX, True, True, False),
    ],
)
def test_invalid_excerpt_tag_create(
    db_session: Session,
    account: Account,
    excerpt: Excerpt,
    structural_tag: Tag,
    display_order_index: int,
    use_account: bool,
    use_excerpt: bool,
    use_tag: bool,
) -> None:
    """Test creating an excerpt tag with invalid fields (should fail)."""
    test_account = account if use_account else None
    test_excerpt = excerpt if use_excerpt else None
    test_tag = structural_tag if use_tag else None

    with pytest.raises(IntegrityError):
        excerpt_tag = ExcerptTag(
            added_at_timestamp=datetime.now(),
            display_order_index=display_order_index,
            added_by_account=test_account,
            excerpt=test_excerpt,
            tag=test_tag,
        )
        db_session.add(excerpt_tag)
        db_session.commit()


def test_excerpt_tag_update(
    db_session: Session, account: Account, excerpt: Excerpt, structural_tag: Tag
) -> None:
    """Test updating an excerpt tag."""
    test_excerpt_tag = ExcerptTag(
        added_at_timestamp=datetime.now(),
        display_order_index=TEST_ORDER_INDEX,
        added_by_account=account,
        excerpt=excerpt,
        tag=structural_tag,
    )
    db_session.add(test_excerpt_tag)
    db_session.commit()

    # Update excerpt tag
    test_excerpt_tag.display_order_index = TEST_ORDER_INDEX + 1
    db_session.commit()

    # Verify update
    found_excerpt_tag = db_session.get(ExcerptTag, test_excerpt_tag.id)
    assert found_excerpt_tag is not None
    assert found_excerpt_tag.display_order_index == TEST_ORDER_INDEX + 1


def test_excerpt_tag_delete(
    db_session: Session, account: Account, excerpt: Excerpt, structural_tag: Tag
) -> None:
    """Test deleting an excerpt tag."""
    test_excerpt_tag = ExcerptTag(
        added_at_timestamp=datetime.now(),
        display_order_index=TEST_ORDER_INDEX,
        added_by_account=account,
        excerpt=excerpt,
        tag=structural_tag,
    )
    db_session.add(test_excerpt_tag)
    db_session.commit()

    # Delete excerpt tag
    db_session.delete(test_excerpt_tag)
    db_session.commit()

    # Verify deletion
    assert db_session.get(ExcerptTag, test_excerpt_tag.id) is None


def test_not_cascading_excerpt_tag_delete(
    db_session: Session, account: Account, excerpt: Excerpt, structural_tag: Tag
) -> None:
    """Verify deleting excerpt tag doesn't delete account, excerpt, or tag."""
    test_excerpt_tag = ExcerptTag(
        added_at_timestamp=datetime.now(),
        display_order_index=TEST_ORDER_INDEX,
        added_by_account=account,
        excerpt=excerpt,
        tag=structural_tag,
    )
    db_session.add(test_excerpt_tag)
    db_session.commit()

    # Delete excerpt tag
    db_session.delete(test_excerpt_tag)
    db_session.commit()

    # Should not delete account, excerpt, or tag
    assert db_session.get(Excerpt, excerpt.id) is not None
    assert db_session.get(Tag, structural_tag.id) is not None
    assert db_session.get(Account, account.id) is not None


def test_excerpt_tag_repr(
    db_session: Session, account: Account, excerpt: Excerpt, structural_tag: Tag
) -> None:
    """Test excerpt tag string representation."""
    test_excerpt_tag = ExcerptTag(
        added_at_timestamp=datetime.now(),
        display_order_index=TEST_ORDER_INDEX,
        added_by_account=account,
        excerpt=excerpt,
        tag=structural_tag,
    )
    db_session.add(test_excerpt_tag)
    db_session.commit()

    expected_repr = f"<ExcerptTag(excerpt={excerpt},tag={structural_tag})>"
    assert repr(test_excerpt_tag) == expected_repr
