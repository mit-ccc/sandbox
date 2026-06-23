"""Conversation related database utilities."""

from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm.attributes import flag_modified

from app.dbutils.utils import managed_commit
from app.models import (
    Account,
    Conversation,
    ConversationParticipantPersona,
    Project,
    db,
    project_conversation,
)
from app.models.persona import Persona
from app.models.speaker_turn import SpeakerTurn


def add_user_to_conversation(
    conversation: Conversation,
    user: Account,
    commit: bool = True,
    is_facilitator: bool = False,
) -> ConversationParticipantPersona:
    """
    Add a user to a conversation using their default persona.

    Args:
        conversation: The conversation to add the user to
        user: The user to add to the conversation
        commit: Whether to commit the transaction (default: True)
        is_facilitator: Whether the user is a facilitator (default: False)

    Returns:
        The created conversation participant persona object

    Raises:
        ValueError: If required parameters are missing or invalid
        SQLAlchemyError: If database operation fails
    """
    if not user.default_persona:
        raise ValueError("User must have a default persona")

    with managed_commit(commit):
        existing_participant = get_conversation_participant(conversation, user)
        if existing_participant:
            if existing_participant.facilitator != is_facilitator:
                existing_participant.facilitator = is_facilitator
            return existing_participant

        participant = ConversationParticipantPersona(
            conversation=conversation,
            facilitator=is_facilitator,
            participant_persona=user.default_persona,
        )
        db.session.add(participant)

    return participant


def create_conversation(
    cortico_id: int,
    projects: list[Project],
    recording_platform: str,
    title: str,
    commit: bool = True,
    start_time: datetime | None = None,
    conversation_metadata: str | None = None,
) -> Conversation:
    """
    Create a new conversation object.

    Args:
        cortico_id: The Cortico ID of the conversation
        projects: The projects to associate with the conversation
        recording_platform: The platform the conversation was recorded on
        title: The title of the conversation
        commit: Whether to commit the transaction (default: True)
        start_time: The recording start time of the conversation

    Returns:
        The created conversation object

    Raises:
        SQLAlchemyError: If database operation fails
    """
    conversation_data = {
        "cortico_id": cortico_id,
        "last_updated": datetime.now(timezone.utc).replace(tzinfo=None),
        "projects": list({p.id: p for p in projects}.values()),
        "recording_platform": recording_platform,
        "start_time": start_time,
        "title": title,
        "conversation_metadata": conversation_metadata,
    }
    with managed_commit(commit):
        conversation = Conversation(**conversation_data)
        db.session.add(conversation)
    return conversation


def create_speaker_turn(
    conversation: Conversation,
    cortico_id: int,
    index_in_conversation: int,
    speaker_name: str,
    words_dict: list[dict[str, Any]],
    commit: bool = True,
    highlights: list[int] | None = None,
) -> SpeakerTurn:
    """
    Create a new speaker turn object.

    Args:
        conversation: The conversation to associate with the speaker turn
        cortico_id: The Cortico ID of the speaker turn
        index_in_conversation: The index of the speaker turn in the conversation
        speaker_name: The name of the speaker
        words_dict: The words in the speaker turn with their start and end times
        commit: Whether to commit the transaction (default: True)
        highlights: Highlight IDs that this speaker turn is a part of

    Returns:
        The created speaker turn object

    Raises:
        SQLAlchemyError: If database operation fails
    """
    words = [word["word"] for word in words_dict]
    word_timestamps = [(word["start"], word["end"]) for word in words_dict]
    speaker_turn_data = {
        "conversation": conversation,
        "cortico_id": cortico_id,
        "index_in_conversation": index_in_conversation,
        "last_updated": datetime.now(timezone.utc).replace(tzinfo=None),
        "speaker_name": speaker_name,
        "words": words,
        "word_timestamps": word_timestamps,
        "highlights": highlights or [],
    }

    with managed_commit(commit):
        speaker_turn = SpeakerTurn(**speaker_turn_data)
        db.session.add(speaker_turn)
    return speaker_turn


def get_conversation_by_cortico_id(cortico_id: int) -> Conversation | None:
    """
    Get a conversation by Cortico ID.

    Args:
        cortico_id: The Cortico ID of the conversation

    Returns:
        The conversation object or None if not found
    """
    if not cortico_id:
        return None
    query = select(Conversation).where(Conversation.cortico_id == cortico_id)
    return db.session.execute(query).scalar_one_or_none()


def get_conversation_by_id(conversation_id: int) -> Conversation | None:
    """
    Get a conversation by ID.

    Args:
        conversation_id: The ID of the conversation

    Returns:
        The conversation object or None if not found
    """
    if not conversation_id:
        return None

    query = select(Conversation).where(Conversation.id == conversation_id)
    return db.session.execute(query).scalar_one_or_none()


def get_conversations_by_project(project: Project) -> Sequence[Conversation]:
    """
    Get conversations by project.

    Args:
        project: The project to get conversations for

    Returns:
        The list of conversations
    """
    query = (
        select(Conversation)
        .join(Project.conversations)
        .where(Project.id == project.id)
        .distinct()
    )
    return db.session.execute(query).scalars().all()


def get_conversation_by_title(title: str) -> Conversation | None:
    """
    Get a conversation by title.

    Args:
        title: The title of the conversation

    Returns:
        The conversation object or None if not found
    """
    if not title or not title.strip():
        return None
    query = select(Conversation).where(Conversation.title == title.strip())
    return db.session.execute(query).scalar_one_or_none()


def get_conversation_participant(
    conversation: Conversation, user: Account
) -> ConversationParticipantPersona | None:
    """
    Get a conversation participant by user and conversation.

    Args:
        conversation: The conversation to get the participant for
        user: The user to get the conversation participant for

    Returns:
        The conversation participant object or None if not found
    """
    if not user.default_persona:
        return None

    query = select(ConversationParticipantPersona).where(
        ConversationParticipantPersona.conversation_id == conversation.id,
        ConversationParticipantPersona.participant_persona_id
        == user.default_persona.id,
    )
    return db.session.execute(query).scalar_one_or_none()


def get_or_create_conversation(
    cortico_id: int,
    projects: list[Project],
    recording_platform: str,
    title: str,
    conversation_metadata: str | None = None,
    start_time: datetime | None = None,
) -> Conversation:
    """
    Get a conversation by Cortico ID or create it if it doesn't exist.

    Args:
        cortico_id: The Cortico ID of the conversation
        projects: The projects to associate with the conversation
        recording_platform: The platform the conversation was recorded on
        title: The title of the conversation
        start_time: The recording start time of the conversation

    Returns:
        The conversation object

    Raises:
        ValueError: If required parameters are missing
        SQLAlchemyError: If database operation fails
    """
    if not title or not title.strip():
        raise ValueError("Title is required")
    if not recording_platform or not recording_platform.strip():
        raise ValueError("Recording platform is required")
    if not cortico_id:
        raise ValueError("Cortico ID is required")

    try:
        # Query conversation by Cortico ID with project preloaded
        conversation = get_conversation_by_cortico_id(cortico_id)

        if not conversation:
            # Create new conversation
            conversation = create_conversation(
                cortico_id=cortico_id,
                projects=projects,
                recording_platform=recording_platform.strip(),
                title=title.strip(),
                conversation_metadata=conversation_metadata,
                commit=True,
                start_time=start_time,
            )

        else:
            update_conversation(
                conversation,
                commit=True,
                projects=projects,
                recording_platform=recording_platform.strip(),
                start_time=start_time,
                title=title.strip(),
                conversation_metadata=conversation_metadata,
            )

        return conversation

    except SQLAlchemyError:
        raise


def get_or_create_speaker_turn(
    conversation: Conversation,
    cortico_id: int,
    index_in_conversation: int,
    speaker_name: str,
    words_dict: list[dict[str, Any]],
    commit: bool = True,
    highlights: list[int] | None = None,
) -> SpeakerTurn:
    """
    Get a speaker turn by Cortico ID or create it if it doesn't exist.

    Args:
        conversation: The conversation to associate with the speaker turn
        cortico_id: The Cortico ID of the speaker turn
        index_in_conversation: The index of the speaker turn in the conversation
        highlights: Highlight IDs that this speaker turn is a part of
        speaker_name: The name of the speaker
        words_dict: The words in the speaker turn with their start and end times
        commit: Whether to commit the transaction (default: True)

    Returns:
        The speaker turn object

    Raises:
        ValueError: If required parameters are missing
        SQLAlchemyError: If database operation fails
    """
    if not cortico_id:
        raise ValueError("Cortico ID is required")
    if not speaker_name:
        raise ValueError("Speaker name is required")
    if not words_dict:
        raise ValueError("Words dictionary is required")
    if index_in_conversation is None or index_in_conversation < 0:
        raise ValueError("Index in conversation is required")

    try:
        speaker_turn = get_speaker_turn_by_cortico_id(cortico_id)
        if not speaker_turn:
            speaker_turn = create_speaker_turn(
                cortico_id=cortico_id,
                conversation=conversation,
                index_in_conversation=index_in_conversation,
                speaker_name=speaker_name,
                words_dict=words_dict,
                highlights=highlights or [],
                commit=commit,
            )
        else:
            speaker_turn.highlights = highlights or []
            flag_modified(speaker_turn, "highlights")
        return speaker_turn
    except SQLAlchemyError:
        raise


def get_speaker_turn_by_cortico_id(cortico_id: int) -> SpeakerTurn | None:
    """
    Get a speaker turn by Cortico ID.

    Args:
        cortico_id: The Cortico ID of the speaker turn

    Returns:
        The speaker turn object or None if not found
    """
    query = select(SpeakerTurn).where(SpeakerTurn.cortico_id == cortico_id)
    return db.session.execute(query).scalar_one_or_none()


def get_speaker_turns_by_conversation(
    conversation: Conversation,
) -> Sequence[SpeakerTurn]:
    """
    Get speaker turns by conversation.

    Args:
        conversation: The conversation to get speaker turns for

    Returns:
        The list of speaker turns
    """
    query = select(SpeakerTurn).where(SpeakerTurn.conversation_id == conversation.id)
    return db.session.execute(query).scalars().all()


def get_speaker_turns_by_conversation_and_speaker(
    conversation: Conversation, speaker: Persona
) -> Sequence[SpeakerTurn]:
    """
    Get speaker turns by conversation and speaker.

    Args:
        conversation: The conversation to get speaker turns for
        speaker: The speaker to get speaker turns for

    Returns:
        The list of speaker turns
    """
    query = select(SpeakerTurn).where(
        SpeakerTurn.conversation_id == conversation.id,
        SpeakerTurn.speaker_id == speaker.id,
    )
    return db.session.execute(query).scalars().all()


def get_speaker_turns_by_project(project: Project) -> Sequence[SpeakerTurn]:
    """
    Get speaker turns by project.

    Args:
        project: The project to get speaker turns for

    Returns:
        The list of speaker turns
    """
    query = (
        select(SpeakerTurn)
        .join(
            project_conversation,
            project_conversation.c.conversation_id == SpeakerTurn.conversation_id,
        )
        .where(project_conversation.c.project_id == project.id)
        .order_by(SpeakerTurn.cortico_id)
    )
    return db.session.execute(query).scalars().all()


def remove_user_from_conversation(
    conversation: Conversation, user: Account, commit: bool = True
) -> None:
    """
    Remove a user from conversation. No-op if user not in conversation.

    Args:
        conversation: The conversation to remove the user from
        user: The user to remove from the conversation
        commit: Whether to commit the transaction (default: True)

    Raises:
        SQLAlchemyError: If database operation fails
    """
    with managed_commit(commit):
        participant = get_conversation_participant(conversation, user)
        if participant:
            db.session.delete(participant)


def delete_conversation(conversation: Conversation, commit: bool = True) -> None:
    """
    Delete a conversation and its speaker turns.

    Raises:
        SQLAlchemyError: If database operation fails
    """
    with managed_commit(commit):
        db.session.delete(conversation)


def delete_conversation_speaker_turns(
    conversation: Conversation, cortico_ids: set[int], commit: bool = True
) -> None:
    """
    Delete speaker turns for a conversation whose cortico_id is not in cortico_ids.

    Raises:
        SQLAlchemyError: If database operation fails
    """
    to_delete = db.session.execute(
        select(SpeakerTurn).where(
            SpeakerTurn.conversation_id == conversation.id,
            SpeakerTurn.cortico_id.not_in(cortico_ids),
        )
    )
    if not to_delete:
        return
    with managed_commit(commit):
        for turn in to_delete:
            db.session.delete(turn)


def update_conversation(
    conversation: Conversation,
    commit: bool = True,
    projects: list[Project] | None = None,
    recording_platform: str | None = None,
    start_time: datetime | None = None,
    title: str | None = None,
    conversation_metadata: str | None = None,
) -> None:
    """
    Update conversation details.

    Args:
        conversation: The conversation to update
        commit: Whether to commit the transaction (default: True)
        projects: Optional projects to associate with the conversation
        recording_platform: Optional new recording platform
        start_time: Optional new recording start time
        title: Optional new title
        conversation_metadata: Optional new metadata

    Raises:
        SQLAlchemyError: If database operation fails
    """
    updated = False

    if title is not None and title.strip() and conversation.title != title.strip():
        conversation.title = title.strip()
        updated = True

    if (
        conversation_metadata is not None
        and conversation_metadata.strip()
        and conversation.conversation_metadata != conversation_metadata.strip()
    ):
        conversation.conversation_metadata = conversation_metadata.strip()
        updated = True

    if (
        recording_platform is not None
        and recording_platform.strip()
        and conversation.recording_platform != recording_platform.strip()
    ):
        conversation.recording_platform = recording_platform.strip()
        updated = True

    if projects is not None:
        unique_projects = list({p.id: p for p in projects}.values())
        new_projects = [p for p in unique_projects if p not in conversation.projects]
        if new_projects:
            conversation.projects.extend(new_projects)
            updated = True

    if start_time is not None and start_time != conversation.start_time:
        conversation.start_time = start_time
        updated = True

    if updated:
        with managed_commit(commit):
            conversation.last_updated = datetime.now(timezone.utc).replace(tzinfo=None)


def update_speaker_turn(
    speaker_turn: SpeakerTurn,
    commit: bool = True,
    cortico_id: int | None = None,
    index_in_conversation: int | None = None,
    index_in_corpus: int | None = None,
    speaker_name: str | None = None,
    words: list[str] | None = None,
    word_timestamps: list[list[int]] | None = None,
) -> None:
    """
    Update speaker turn details.

    Args:
        speaker_turn: The speaker turn to update
        commit: Whether to commit the transaction (default: True)
        cortico_id: The Cortico ID of the speaker turn
        index_in_conversation: The index of the speaker turn in the conversation
        index_in_corpus: The index of the speaker turn in the corpus
        speaker_name: The name of the speaker
        words: The words in the speaker turn
        word_timestamps: The start and end times of the words
          as list of [start, end] pairs

    Raises:
        SQLAlchemyError: If database operation fails
    """
    updated = False

    if cortico_id is not None and speaker_turn.cortico_id != cortico_id:
        speaker_turn.cortico_id = cortico_id
        updated = True

    if words is not None and words != speaker_turn.words:
        speaker_turn.words = words
        updated = True

    if word_timestamps is not None and word_timestamps != speaker_turn.word_timestamps:
        speaker_turn.word_timestamps = word_timestamps
        updated = True

    if (
        index_in_conversation is not None
        and index_in_conversation != speaker_turn.index_in_conversation
    ):
        speaker_turn.index_in_conversation = index_in_conversation
        updated = True

    if index_in_corpus is not None and index_in_corpus != speaker_turn.index_in_corpus:
        speaker_turn.index_in_corpus = index_in_corpus
        updated = True

    if speaker_name is not None and speaker_name != speaker_turn.speaker_name:
        speaker_turn.speaker_name = speaker_name
        updated = True

    if updated:
        with managed_commit(commit):
            speaker_turn.last_updated = datetime.now(timezone.utc).replace(tzinfo=None)
