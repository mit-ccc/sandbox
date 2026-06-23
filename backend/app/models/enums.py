"""Enumeration fields for data models."""

import enum


class ConvoEventType(enum.Enum):
    """Types of conversation events."""

    facilitation = "facilitation_activity"
    structural = "structural"
    user = "user_activity"


class ConvoGuideSectionCategory(enum.Enum):
    """Category of section."""

    main_prompt = "main_prompt"
    modified_template = "modified_template"
    sub_prompt = "sub_prompt"
    template = "template"


class ConvoGuideSectionPromptType(enum.Enum):
    """Type of prompt in section."""

    audio = "audio"
    image = "image"
    multi_choice = "multi_choice"
    poll = "poll"
    question = "question"
    rating = "rating"
    video = "video"


class ConvoGuideStatus(enum.Enum):
    """Conversation guide status."""

    draft = "draft"
    final = "final"
    v1 = "v1"


class ConvoGuideType(enum.Enum):
    """Type of conversation guide."""

    braver_angels = "braver_angels"
    cortico = "cortico"


class ForageQueryType(enum.Enum):
    """Type of Forage query."""

    search = "search"
    analysis = "analysis"


class MediaType(enum.Enum):
    """Type of media."""

    audio = "audio"
    image = "image"
    video = "video"


class PermissionOperation(enum.Enum):
    """Operation of permission."""

    create = "create"
    read = "read"
    update = "update"
    delete = "delete"


class TagType(enum.Enum):
    """Type of tag."""

    identity = "identity"
    internal = "internal"
    other = "other"
    structural = "structural"
    thematic = "thematic"


class Visibility(enum.Enum):
    """Visibility on scale from public to private."""

    conversation_only = "conversation_only"
    project_only = "project_only"
    organization_only = "organization_only"
    public = "public"
