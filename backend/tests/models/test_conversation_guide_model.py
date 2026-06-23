"""Tests the ConversationGuide model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Account,
    ConversationGuide,
    ConversationGuideSection,
    Media,
    Project,
)
from app.models.enums import ConvoGuideStatus, ConvoGuideType, Visibility
from tests.constants import (
    TEST_BOOLEAN,
    TEST_CATEGORY,
    TEST_DESCRIPTION,
    TEST_ESTIMATED_TIME_MINS,
    TEST_GUIDE_STATUS,
    TEST_GUIDE_TYPE,
    TEST_OBJECTIVE,
    TEST_ORDER_INDEX,
    TEST_PROMPT,
    TEST_PROMPT_TYPE,
    TEST_TITLE,
    TEST_VISIBILITY,
)


@pytest.fixture(scope="function")
def conversation_guide_section(
    db_session: Session, conversation_guide: ConversationGuide
) -> ConversationGuideSection:
    """Create a test conversation guide section."""
    conversation_guide_section = ConversationGuideSection(
        title=TEST_TITLE,
        description=TEST_DESCRIPTION,
        prompt=TEST_PROMPT,
        prompt_type=TEST_PROMPT_TYPE,
        category=TEST_CATEGORY,
        objective=TEST_OBJECTIVE,
        estimated_time_mins=TEST_ESTIMATED_TIME_MINS,
        order_index=TEST_ORDER_INDEX,
        conversation_guide=conversation_guide,
    )
    db_session.add(conversation_guide_section)
    db_session.flush()
    return conversation_guide_section


@pytest.mark.parametrize(
    "use_media, use_section",
    [
        (False, False),
        (False, True),
        (True, False),
    ],
)
def test_conversation_guide_create(
    db_session: Session,
    account: Account,
    conversation_guide_section: ConversationGuideSection,
    project: Project,
    audio: Media,
    use_media: bool,
    use_section: bool,
) -> None:
    """Test creating conversation guide."""
    test_convo_guide = ConversationGuide(
        title=TEST_TITLE,
        description=TEST_DESCRIPTION,
        type=TEST_GUIDE_TYPE,
        ai_assisted_generation=TEST_BOOLEAN,
        facilitated=TEST_BOOLEAN,
        status=TEST_GUIDE_STATUS,
        visibility=TEST_VISIBILITY,
        creator_account=account,
        project=project,
    )
    db_session.add(test_convo_guide)
    db_session.flush()

    if use_media:
        test_convo_guide.media.append(audio)

    if use_section:
        test_convo_guide.sections.append(conversation_guide_section)

    # Commit changes
    db_session.commit()

    found_convo_guide = db_session.execute(
        select(ConversationGuide).where(ConversationGuide.title == TEST_TITLE)
    ).scalar_one_or_none()
    assert found_convo_guide is not None

    # Check fields
    assert found_convo_guide.title == TEST_TITLE
    assert found_convo_guide.description == TEST_DESCRIPTION
    assert found_convo_guide.type == ConvoGuideType(TEST_GUIDE_TYPE)
    assert found_convo_guide.ai_assisted_generation == TEST_BOOLEAN
    assert found_convo_guide.facilitated == TEST_BOOLEAN
    assert found_convo_guide.status == ConvoGuideStatus(TEST_GUIDE_STATUS)
    assert found_convo_guide.visibility == Visibility(TEST_VISIBILITY)

    # Check relationships
    assert found_convo_guide.creator_account_id == account.id
    assert found_convo_guide.project_id == project.id

    # Check media relationship
    assert len(found_convo_guide.media) == (1 if use_media else 0)
    assert found_convo_guide.media == ([audio] if use_media else [])
    if use_media:
        assert found_convo_guide.media[0].id == audio.id
        guide_media_query = (
            select(Media.id)
            .select_from(Media)
            .join(ConversationGuide.media.property.secondary)
            .join(ConversationGuide)
            .where(ConversationGuide.id == found_convo_guide.id)
        )
        guide_media_result = db_session.execute(guide_media_query).scalar_one_or_none()
        assert guide_media_result is not None
        assert guide_media_result == audio.id

    # Check section relationship
    assert len(found_convo_guide.sections) == (1 if use_section else 0)
    assert found_convo_guide.sections == (
        [conversation_guide_section] if use_section else []
    )
    if use_section:
        assert found_convo_guide.sections[0].id == conversation_guide_section.id


@pytest.mark.parametrize(
    "use_account, use_project, title, description, type, status, visibility",
    [
        (
            True,
            True,
            None,
            TEST_DESCRIPTION,
            TEST_GUIDE_TYPE,
            TEST_GUIDE_STATUS,
            TEST_VISIBILITY,
        ),
        (
            True,
            True,
            TEST_TITLE,
            None,
            TEST_GUIDE_TYPE,
            TEST_GUIDE_STATUS,
            TEST_VISIBILITY,
        ),
        (
            True,
            True,
            TEST_TITLE,
            TEST_DESCRIPTION,
            None,
            TEST_GUIDE_STATUS,
            TEST_VISIBILITY,
        ),
        # (
        #     True,
        #     True,
        #     TEST_TITLE,
        #     TEST_DESCRIPTION,
        #     "wrong_type",
        #     TEST_GUIDE_STATUS,
        #     TEST_VISIBILITY,
        # ),
        (
            True,
            True,
            TEST_TITLE,
            TEST_DESCRIPTION,
            TEST_GUIDE_TYPE,
            None,
            TEST_VISIBILITY,
        ),
        # (
        #     True,
        #     True,
        #     TEST_TITLE,
        #     TEST_DESCRIPTION,
        #     TEST_GUIDE_TYPE,
        #     "wrong_status",
        #     TEST_VISIBILITY,
        # ),
        (
            True,
            True,
            TEST_TITLE,
            TEST_DESCRIPTION,
            TEST_GUIDE_TYPE,
            TEST_GUIDE_STATUS,
            None,
        ),
        # (
        #     True,
        #     True,
        #     TEST_TITLE,
        #     TEST_DESCRIPTION,
        #     TEST_GUIDE_TYPE,
        #     TEST_GUIDE_STATUS,
        #     "wrong_visibility",
        # ),
        (
            False,
            True,
            TEST_TITLE,
            TEST_DESCRIPTION,
            TEST_GUIDE_TYPE,
            TEST_GUIDE_STATUS,
            TEST_VISIBILITY,
        ),
        (
            True,
            False,
            TEST_TITLE,
            TEST_DESCRIPTION,
            TEST_GUIDE_TYPE,
            TEST_GUIDE_STATUS,
            TEST_VISIBILITY,
        ),
    ],
)
def test_invalid_conversation_guide_create(
    db_session: Session,
    account: Account,
    project: Project,
    use_account: bool,
    use_project: bool,
    title: str | None,
    description: str | None,
    type: str | None,
    status: str | None,
    visibility: str | None,
) -> None:
    """Test creating conversation guide with invalid fields (should fail)."""
    test_account = account if use_account else None
    test_project = project if use_project else None

    with pytest.raises(IntegrityError):
        test_convo_guide = ConversationGuide(
            title=title,
            description=description,
            type=type,
            status=status,
            visibility=visibility,
            creator_account=test_account,
            project=test_project,
        )
        db_session.add(test_convo_guide)
        db_session.commit()


def test_conversation_guide_update(
    db_session: Session, account: Account, project: Project
) -> None:
    """Test updating conversation guide."""
    test_convo_guide = ConversationGuide(
        title=TEST_TITLE,
        description=TEST_DESCRIPTION,
        type=TEST_GUIDE_TYPE,
        ai_assisted_generation=TEST_BOOLEAN,
        facilitated=TEST_BOOLEAN,
        status=TEST_GUIDE_STATUS,
        visibility=TEST_VISIBILITY,
        creator_account=account,
        project=project,
    )
    db_session.add(test_convo_guide)
    db_session.commit()

    # Update guide title
    updated_title = f"{TEST_TITLE}_updated"
    test_convo_guide.title = updated_title
    db_session.commit()

    # Verify update
    updated_convo_guide = db_session.get(ConversationGuide, test_convo_guide.id)
    assert updated_convo_guide is not None
    assert updated_convo_guide.title == updated_title


def test_conversation_guide_delete(
    db_session: Session, account: Account, project: Project
) -> None:
    """Test deleting conversation guide."""
    test_convo_guide = ConversationGuide(
        title=TEST_TITLE,
        description=TEST_DESCRIPTION,
        type=TEST_GUIDE_TYPE,
        ai_assisted_generation=TEST_BOOLEAN,
        facilitated=TEST_BOOLEAN,
        status=TEST_GUIDE_STATUS,
        visibility=TEST_VISIBILITY,
        creator_account=account,
        project=project,
    )
    db_session.add(test_convo_guide)
    db_session.commit()

    # Delete guide
    db_session.delete(test_convo_guide)
    db_session.commit()

    # Verify deletion
    assert db_session.get(ConversationGuide, test_convo_guide.id) is None


def test_conversation_guide_delete_relationships(
    db_session: Session,
    account: Account,
    conversation_guide_section: ConversationGuideSection,
    project: Project,
    audio: Media,
) -> None:
    """
    Verify deleting a conversation guide does not delete associated sections, media,
    projects, or accounts.
    """
    test_convo_guide = ConversationGuide(
        title=TEST_TITLE,
        description=TEST_DESCRIPTION,
        type=TEST_GUIDE_TYPE,
        ai_assisted_generation=TEST_BOOLEAN,
        facilitated=TEST_BOOLEAN,
        status=TEST_GUIDE_STATUS,
        visibility=TEST_VISIBILITY,
        creator_account=account,
        project=project,
        media=[audio],
    )
    db_session.add(test_convo_guide)
    db_session.flush()

    # Add section to guide
    conversation_guide_section.conversation_guide = test_convo_guide
    db_session.commit()

    # Delete guide
    db_session.delete(test_convo_guide)
    db_session.commit()

    # Should not delete media, projects, or accounts
    assert db_session.get(Media, audio.id) is not None
    assert db_session.get(Project, project.id) is not None
    assert db_session.get(Account, account.id) is not None

    # Should delete sections
    assert (
        db_session.get(ConversationGuideSection, conversation_guide_section.id) is None
    )


def test_conversation_guide_repr(
    db_session: Session,
    account: Account,
    conversation_guide_section: ConversationGuideSection,
    project: Project,
) -> None:
    """Test conversation guide string representation."""
    test_convo_guide = ConversationGuide(
        title=TEST_TITLE,
        description=TEST_DESCRIPTION,
        type=TEST_GUIDE_TYPE,
        ai_assisted_generation=TEST_BOOLEAN,
        facilitated=TEST_BOOLEAN,
        status=TEST_GUIDE_STATUS,
        visibility=TEST_VISIBILITY,
        creator_account=account,
        project=project,
    )
    db_session.add(test_convo_guide)
    db_session.flush()

    # Add section to guide
    conversation_guide_section.conversation_guide = test_convo_guide
    db_session.commit()

    expected_repr = (
        f"<ConversationGuide(id={test_convo_guide.id},title='{test_convo_guide.title}',"
        f"type=<{test_convo_guide.type}: '{test_convo_guide.type.value}'>,"
        f"status=<{test_convo_guide.status}: '{test_convo_guide.status.value}'>)>"
    )
    assert repr(test_convo_guide) == expected_repr
