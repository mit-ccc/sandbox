"""Tests the Tag model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Account, Project, Tag
from app.models.enums import TagType
from tests.constants import (
    TEST_COLOR,
    TEST_DESCRIPTION,
    TEST_NAME,
    TEST_ORDER_INDEX,
    TEST_TYPE,
)


@pytest.mark.parametrize("parent_tag", [False, True])
def test_tag_create(
    db_session: Session,
    account: Account,
    project: Project,
    structural_tag: Tag,
    parent_tag: bool,
) -> None:
    """Test creating tag."""
    test_tag = Tag(
        name=TEST_NAME,
        description=TEST_DESCRIPTION,
        type=TEST_TYPE,
        color=TEST_COLOR,
        display_order_index=TEST_ORDER_INDEX,
        creator_account=account,
        project=project,
        parent_tag=structural_tag if parent_tag else None,
    )
    db_session.add(test_tag)
    db_session.commit()

    found_tag = db_session.execute(
        select(Tag).where(Tag.name == TEST_NAME)
    ).scalar_one_or_none()
    assert found_tag is not None

    # Check fields
    assert found_tag.name == TEST_NAME
    assert found_tag.description == TEST_DESCRIPTION
    assert found_tag.type == TagType(TEST_TYPE)
    assert found_tag.color == TEST_COLOR
    assert found_tag.display_order_index == TEST_ORDER_INDEX

    # Check relationships
    assert found_tag.creator_account_id == account.id
    assert found_tag.project_id == project.id
    assert found_tag.parent_tag_id == (structural_tag.id if parent_tag else None)


@pytest.mark.parametrize(
    "name, description, type, color, display_order_index, use_account, use_project",
    [
        (
            TEST_NAME,
            None,
            TEST_TYPE,
            TEST_COLOR,
            TEST_ORDER_INDEX,
            True,
            False,
        ),
        (
            TEST_NAME,
            TEST_DESCRIPTION,
            None,
            TEST_COLOR,
            TEST_ORDER_INDEX,
            False,
            True,
        ),
        # (
        #     TEST_TITLE,
        #     TEST_DESCRIPTION,
        #     "invalid_type",
        #     TEST_COLOR,
        #     TEST_ORDER_INDEX,
        #     True,
        #     True,
        # ),
        (
            TEST_NAME,
            TEST_DESCRIPTION,
            TEST_TYPE,
            None,
            TEST_ORDER_INDEX,
            True,
            True,
        ),
        (
            TEST_NAME,
            TEST_DESCRIPTION,
            TEST_TYPE,
            "invalid_color",
            TEST_ORDER_INDEX,
            True,
            True,
        ),
        (
            TEST_NAME,
            TEST_DESCRIPTION,
            TEST_TYPE,
            TEST_COLOR,
            None,
            False,
            True,
        ),
        # (
        #     TEST_TITLE,
        #     TEST_DESCRIPTION,
        #     TEST_TYPE,
        #     TEST_COLOR,
        #     -1,
        #     False,
        #     True,
        # ),
        # (
        #     TEST_TITLE,
        #     TEST_DESCRIPTION,
        #     TEST_TYPE,
        #     TEST_COLOR,
        #     "1",
        #     False,
        #     True,
        # ),
        (
            TEST_NAME,
            TEST_DESCRIPTION,
            TEST_TYPE,
            TEST_COLOR,
            TEST_ORDER_INDEX,
            False,
            True,
        ),
        (
            TEST_NAME,
            TEST_DESCRIPTION,
            TEST_TYPE,
            TEST_COLOR,
            TEST_ORDER_INDEX,
            True,
            False,
        ),
    ],
)
def test_invalid_tag_create(
    db_session: Session,
    account: Account,
    project: Project,
    name: str,
    description: str,
    type: TagType,
    color: str,
    display_order_index: int,
    use_account: bool,
    use_project: bool,
) -> None:
    """Test creating tag with invalid fields (should fail)."""
    test_account = account if use_account else None
    test_project = project if use_project else None

    with pytest.raises((IntegrityError, TypeError, ValueError)):
        # Create tag
        test_tag = Tag(
            name=name,
            description=description,
            type=type,
            color=color,
            display_order_index=display_order_index,
            creator_account=test_account,
            project=test_project,
        )
        db_session.add(test_tag)
        db_session.commit()


def test_tag_update(db_session: Session, account: Account, project: Project) -> None:
    """Test updating tag."""
    test_tag = Tag(
        name=TEST_NAME,
        description=TEST_DESCRIPTION,
        type=TEST_TYPE,
        color=TEST_COLOR,
        display_order_index=TEST_ORDER_INDEX,
        creator_account=account,
        project=project,
    )
    db_session.add(test_tag)
    db_session.commit()

    # Update tag name
    updated_name = f"{TEST_NAME}_updated"
    test_tag.name = updated_name
    db_session.commit()

    # Verify updated tag name
    updated_tag = db_session.get(Tag, test_tag.id)
    assert updated_tag is not None
    assert updated_tag.name == updated_name


def test_tag_delete(db_session: Session, account: Account, project: Project) -> None:
    """Test deleting tag."""
    test_tag = Tag(
        name=TEST_NAME,
        description=TEST_DESCRIPTION,
        type=TEST_TYPE,
        color=TEST_COLOR,
        display_order_index=TEST_ORDER_INDEX,
        creator_account=account,
        project=project,
    )
    db_session.add(test_tag)
    db_session.commit()

    # Delete tag
    db_session.delete(test_tag)
    db_session.commit()

    # Verify tag is deleted
    assert db_session.get(Tag, test_tag.id) is None


def test_not_cascading_tag_delete(
    db_session: Session, account: Account, project: Project, structural_tag: Tag
) -> None:
    """Verify deleting tag does not cascade to account, project, or parent tag."""
    test_tag = Tag(
        name=TEST_NAME,
        description=TEST_DESCRIPTION,
        type=TEST_TYPE,
        color=TEST_COLOR,
        display_order_index=TEST_ORDER_INDEX,
        creator_account=account,
        project=project,
        parent_tag=structural_tag,
    )
    db_session.add(test_tag)
    db_session.commit()

    # Delete tag
    db_session.delete(test_tag)
    db_session.commit()

    # Should not delete project, account, or parent tag
    assert db_session.get(Project, project.id) is not None
    assert db_session.get(Account, account.id) is not None
    assert db_session.get(Tag, structural_tag.id) is not None


def test_tag_repr(db_session: Session, account: Account, project: Project) -> None:
    """Test tag string representation."""
    test_tag = Tag(
        name=TEST_NAME,
        description=TEST_DESCRIPTION,
        type=TEST_TYPE,
        color=TEST_COLOR,
        display_order_index=TEST_ORDER_INDEX,
        creator_account=account,
        project=project,
    )
    db_session.add(test_tag)
    db_session.commit()

    expected_repr = (
        f"<Tag(id={test_tag.id},name='{TEST_NAME}',"
        f"type=<{TagType(TEST_TYPE)}: '{TEST_TYPE}'>,"
        f"project={project})>"
    )
    assert repr(test_tag) == expected_repr
