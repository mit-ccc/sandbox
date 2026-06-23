"""Tests the ConversationGuideSection model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import ConversationGuide, ConversationGuideSection, Media, Tag
from app.models.enums import ConvoGuideSectionCategory, ConvoGuideSectionPromptType
from tests.constants import (
    TEST_CATEGORY,
    TEST_DESCRIPTION,
    TEST_ESTIMATED_TIME_MINS,
    TEST_OBJECTIVE,
    TEST_ORDER_INDEX,
    TEST_PROMPT,
    TEST_PROMPT_TYPE,
    TEST_TITLE,
)


@pytest.fixture(scope="function")
def parent_prompt(
    db_session: Session, conversation_guide: ConversationGuide
) -> ConversationGuideSection:
    """Create a test parent prompt"""
    parent_prompt = ConversationGuideSection(
        title=f"{TEST_TITLE} Parent",
        description=TEST_DESCRIPTION,
        prompt=TEST_PROMPT,
        prompt_type=TEST_PROMPT_TYPE,
        category=TEST_CATEGORY,
        objective=TEST_OBJECTIVE,
        estimated_time_mins=TEST_ESTIMATED_TIME_MINS,
        order_index=TEST_ORDER_INDEX + 1,
        conversation_guide=conversation_guide,
    )
    db_session.add(parent_prompt)
    db_session.flush()
    return parent_prompt


@pytest.fixture(scope="function")
def child_prompt(
    db_session: Session, conversation_guide: ConversationGuide
) -> ConversationGuideSection:
    """Create a test child prompt"""
    child_prompt = ConversationGuideSection(
        title=f"{TEST_TITLE} Child",
        description=TEST_DESCRIPTION,
        prompt=TEST_PROMPT,
        prompt_type=TEST_PROMPT_TYPE,
        category=TEST_CATEGORY,
        objective=TEST_OBJECTIVE,
        estimated_time_mins=TEST_ESTIMATED_TIME_MINS,
        order_index=TEST_ORDER_INDEX + 2,
        conversation_guide=conversation_guide,
    )
    db_session.add(child_prompt)
    db_session.flush()
    return child_prompt


@pytest.mark.parametrize(
    "use_media, use_tag, use_parent_prompt, use_child_prompt",
    [
        (False, False, False, False),
        (True, False, False, False),
        (False, True, False, False),
        (False, False, True, False),
        (False, False, False, True),
        (True, True, True, True),
    ],
)
def test_conversation_guide_section_create(
    db_session: Session,
    image: Media,
    child_prompt: ConversationGuideSection,
    conversation_guide: ConversationGuide,
    parent_prompt: ConversationGuideSection,
    structural_tag: Tag,
    use_media: bool,
    use_tag: bool,
    use_parent_prompt: bool,
    use_child_prompt: bool,
) -> None:
    """Test creating conversation guide section."""
    test_convo_guide_section = ConversationGuideSection(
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
    db_session.add(test_convo_guide_section)

    if use_media:
        test_convo_guide_section.media.append(image)

    if use_tag:
        test_convo_guide_section.structural_tag = structural_tag

    if use_parent_prompt:
        test_convo_guide_section.parent_prompt = parent_prompt

    if use_child_prompt:
        child_prompt.parent_prompt = test_convo_guide_section

    # Commit changes
    db_session.commit()

    found_section = db_session.execute(
        select(ConversationGuideSection).where(
            ConversationGuideSection.title == TEST_TITLE
        )
    ).scalar_one_or_none()
    assert found_section is not None

    # Check fields
    assert found_section.title == TEST_TITLE
    assert found_section.description == TEST_DESCRIPTION
    assert found_section.prompt == TEST_PROMPT
    assert found_section.prompt_type == ConvoGuideSectionPromptType(TEST_PROMPT_TYPE)
    assert found_section.category == ConvoGuideSectionCategory(TEST_CATEGORY)
    assert found_section.objective == TEST_OBJECTIVE
    assert found_section.estimated_time_mins == TEST_ESTIMATED_TIME_MINS
    assert found_section.order_index == TEST_ORDER_INDEX

    # Check relationships
    assert found_section.conversation_guide_id == conversation_guide.id
    assert found_section.structural_tag_id == (structural_tag.id if use_tag else None)
    assert found_section.parent_prompt_id == (
        parent_prompt.id if use_parent_prompt else None
    )

    # Check media relationship
    assert len(found_section.media) == (1 if use_media else 0)
    assert found_section.media == ([image] if use_media else [])
    if use_media:
        assert found_section.media[0].id == image.id
        guide_media_query = (
            select(Media.id)
            .select_from(Media)
            .join(ConversationGuideSection.media.property.secondary)
            .join(ConversationGuideSection)
            .where(ConversationGuideSection.id == found_section.id)
        )
        guide_media_result = db_session.execute(guide_media_query).scalar_one_or_none()
        assert guide_media_result is not None
        assert guide_media_result == image.id

    # Check child prompt relationship
    assert len(found_section.child_prompts) == (1 if use_child_prompt else 0)  # type: ignore[attr-defined]  # noqa: E501
    assert found_section.child_prompts == ([child_prompt] if use_child_prompt else [])  # type: ignore[attr-defined]  # noqa: E501
    if use_child_prompt:
        assert found_section.child_prompts[0].id == child_prompt.id  # type: ignore[attr-defined]  # noqa: E501


@pytest.mark.parametrize(
    "use_convo_guide, title, description, prompt, prompt_type, category, objective,"
    "estimated_time_mins, order_index",
    [
        (
            True,
            None,
            TEST_DESCRIPTION,
            TEST_PROMPT,
            TEST_PROMPT_TYPE,
            TEST_CATEGORY,
            TEST_OBJECTIVE,
            TEST_ESTIMATED_TIME_MINS,
            TEST_ORDER_INDEX,
        ),
        (
            True,
            TEST_TITLE,
            None,
            TEST_PROMPT,
            TEST_PROMPT_TYPE,
            TEST_CATEGORY,
            TEST_OBJECTIVE,
            TEST_ESTIMATED_TIME_MINS,
            TEST_ORDER_INDEX,
        ),
        (
            True,
            TEST_TITLE,
            TEST_DESCRIPTION,
            None,
            TEST_PROMPT_TYPE,
            TEST_CATEGORY,
            TEST_OBJECTIVE,
            TEST_ESTIMATED_TIME_MINS,
            TEST_ORDER_INDEX,
        ),
        (
            True,
            TEST_TITLE,
            TEST_DESCRIPTION,
            TEST_PROMPT,
            None,
            TEST_CATEGORY,
            TEST_OBJECTIVE,
            TEST_ESTIMATED_TIME_MINS,
            TEST_ORDER_INDEX,
        ),
        # (
        #     True,
        #     TEST_TITLE,
        #     TEST_DESCRIPTION,
        #     TEST_PROMPT,
        #     "wrong_prompt_type",
        #     TEST_CATEGORY,
        #     TEST_OBJECTIVE,
        #     TEST_ESTIMATED_TIME_MINS,
        #     TEST_ORDER_INDEX,
        # ),
        (
            True,
            TEST_TITLE,
            TEST_DESCRIPTION,
            TEST_PROMPT,
            TEST_PROMPT_TYPE,
            None,
            TEST_OBJECTIVE,
            TEST_ESTIMATED_TIME_MINS,
            TEST_ORDER_INDEX,
        ),
        # (
        #     True,
        #     TEST_TITLE,
        #     TEST_DESCRIPTION,
        #     TEST_PROMPT,
        #     TEST_PROMPT_TYPE,
        #     "wrong_category",
        #     TEST_OBJECTIVE,
        #     TEST_ESTIMATED_TIME_MINS,
        #     TEST_ORDER_INDEX,
        # ),
        (
            True,
            TEST_TITLE,
            TEST_DESCRIPTION,
            TEST_PROMPT,
            TEST_PROMPT_TYPE,
            TEST_CATEGORY,
            None,
            TEST_ESTIMATED_TIME_MINS,
            TEST_ORDER_INDEX,
        ),
        (
            True,
            TEST_TITLE,
            TEST_DESCRIPTION,
            TEST_PROMPT,
            TEST_PROMPT_TYPE,
            TEST_CATEGORY,
            TEST_OBJECTIVE,
            None,
            TEST_ORDER_INDEX,
        ),
        # (
        #    True,
        #     TEST_TITLE,
        #     TEST_DESCRIPTION,
        #     TEST_PROMPT,
        #     TEST_PROMPT_TYPE,
        #     TEST_CATEGORY,
        #     TEST_OBJECTIVE,
        #     -1,
        #     TEST_ORDER_INDEX,
        # ),
        (
            True,
            TEST_TITLE,
            TEST_DESCRIPTION,
            TEST_PROMPT,
            TEST_PROMPT_TYPE,
            TEST_CATEGORY,
            TEST_OBJECTIVE,
            TEST_ESTIMATED_TIME_MINS,
            None,
        ),
        # (
        #     True,
        #     TEST_TITLE,
        #     TEST_DESCRIPTION,
        #     TEST_PROMPT,
        #     TEST_PROMPT_TYPE,
        #     TEST_CATEGORY,
        #     TEST_OBJECTIVE,
        #     TEST_ESTIMATED_TIME_MINS,
        #     -1,
        # ),
        (
            False,
            TEST_TITLE,
            TEST_DESCRIPTION,
            TEST_PROMPT,
            TEST_PROMPT_TYPE,
            TEST_CATEGORY,
            TEST_OBJECTIVE,
            TEST_ESTIMATED_TIME_MINS,
            TEST_ORDER_INDEX,
        ),
    ],
)
def test_invalid_conversation_guide_section_create(
    db_session: Session,
    conversation_guide: ConversationGuide,
    use_convo_guide: bool,
    title: str | None,
    description: str | None,
    prompt: str | None,
    prompt_type: str | None,
    category: str | None,
    objective: str | None,
    estimated_time_mins: int | None,
    order_index: int | None,
) -> None:
    """Test creating conversation guide section with invalid fields (should fail)."""
    test_conversation_guide = conversation_guide if use_convo_guide else None

    with pytest.raises(IntegrityError):
        # Create conversation guide section
        test_convo_guide_section = ConversationGuideSection(
            title=title,
            description=description,
            prompt=prompt,
            prompt_type=prompt_type,
            category=category,
            objective=objective,
            estimated_time_mins=estimated_time_mins,
            order_index=order_index,
            conversation_guide=test_conversation_guide,
        )
        db_session.add(test_convo_guide_section)
        db_session.commit()


def test_conversation_guide_section_update(
    db_session: Session, conversation_guide: ConversationGuide
) -> None:
    """Test updating conversation guide section."""
    test_convo_guide_section = ConversationGuideSection(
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
    db_session.add(test_convo_guide_section)
    db_session.commit()

    # Update convo guide section title
    updated_title = f"{TEST_TITLE}_updated"
    test_convo_guide_section.title = updated_title
    db_session.commit()

    # Verify update
    updated_section = db_session.get(
        ConversationGuideSection, test_convo_guide_section.id
    )
    assert updated_section is not None
    assert updated_section.title == updated_title


def test_conversation_guide_section_delete(
    db_session: Session, conversation_guide: ConversationGuide
) -> None:
    """Test deleting conversation guide section."""
    test_convo_guide_section = ConversationGuideSection(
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
    db_session.add(test_convo_guide_section)
    db_session.commit()

    # Delete convo guide section
    db_session.delete(test_convo_guide_section)
    db_session.commit()

    # Verify deletion
    assert db_session.get(ConversationGuideSection, test_convo_guide_section.id) is None


def test_not_cascading_conversation_guide_section_delete(
    db_session: Session,
    image: Media,
    child_prompt: ConversationGuideSection,
    conversation_guide: ConversationGuide,
    parent_prompt: ConversationGuideSection,
    structural_tag: Tag,
) -> None:
    """
    Verify deleting conversation guide section doesn't delete associated conversation
    guide, media, parent prompt, or tag.
    """
    test_convo_guide_section = ConversationGuideSection(
        title=TEST_TITLE,
        description=TEST_DESCRIPTION,
        prompt=TEST_PROMPT,
        prompt_type=TEST_PROMPT_TYPE,
        category=TEST_CATEGORY,
        objective=TEST_OBJECTIVE,
        estimated_time_mins=TEST_ESTIMATED_TIME_MINS,
        order_index=TEST_ORDER_INDEX,
        conversation_guide=conversation_guide,
        media=[image],
        structural_tag=structural_tag,
        parent_prompt=parent_prompt,
        child_prompts=[child_prompt],
    )
    db_session.add(test_convo_guide_section)
    db_session.flush()

    # Delete convo guide section
    db_session.delete(test_convo_guide_section)
    db_session.commit()

    # Should not delete conversation guide, media, parent prompt, or tag
    assert db_session.get(ConversationGuide, conversation_guide.id) is not None
    assert db_session.get(Media, image.id) is not None
    assert db_session.get(ConversationGuideSection, parent_prompt.id) is not None
    assert db_session.get(ConversationGuideSection, child_prompt.id) is not None
    assert db_session.get(Tag, structural_tag.id) is not None


def test_conversation_guide_section_repr(
    db_session: Session, conversation_guide: ConversationGuide
) -> None:
    """Test conversation guide section string representation."""
    test_convo_guide_section = ConversationGuideSection(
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
    db_session.add(test_convo_guide_section)
    db_session.commit()

    expected_repr = (
        f"<ConversationGuideSection(id={test_convo_guide_section.id},"
        f"guide_id={test_convo_guide_section.conversation_guide_id},"
        f"title='{test_convo_guide_section.title}',"
        f"objective='{test_convo_guide_section.objective}',"
        f"type=<{test_convo_guide_section.prompt_type}: "
        f"'{test_convo_guide_section.prompt_type.value}'>,"
        f"category=<{test_convo_guide_section.category}: "
        f"'{test_convo_guide_section.category.value}'>,"
        f"estimated_mins={test_convo_guide_section.estimated_time_mins})>"
    )
    assert repr(test_convo_guide_section) == expected_repr
