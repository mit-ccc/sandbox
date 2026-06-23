"""Pydantic schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.enums import (
    ConvoEventType,
    ConvoGuideSectionCategory,
    ConvoGuideSectionPromptType,
    ConvoGuideStatus,
    ConvoGuideType,
    MediaType,
    PermissionOperation,
    TagType,
    Visibility,
)


class Account(BaseModel):
    active: bool
    confirmed_at: datetime
    cortico_id: int | None
    current_login_at: datetime
    current_login_ip: str
    demographics: dict[str, Any]
    email: str
    first_name: str | None
    fs_uniquifier: str
    id: int
    last_login_at: datetime
    last_login_ip: str
    last_name: str | None
    login_count: int
    password: str | None
    settings: dict[str, Any]

    default_persona_id: int | None
    default_persona: "Persona" | None
    projects: list["Project"]
    roles: list["Role"]

    class Config:
        from_attributes: bool = True


class Board(BaseModel):
    description: str | None
    id: int
    title: str
    visibility: Visibility

    excerpts: list["Excerpt"]
    project: "Project"
    project_id: int

    class Config:
        from_attributes: bool = True


class ConversationEvent(BaseModel):
    id: int
    ms_from_convo_start: int
    name: str
    type: ConvoEventType

    actor_persona: "Persona"
    actor_persona_id: int
    conversation: "Conversation"
    conversation_id: int

    class Config:
        from_attributes: bool = True


class ConversationGuideSection(BaseModel):
    category: ConvoGuideSectionCategory
    description: str
    estimated_time_mins: int
    id: int
    instructions: str | None
    objective: str
    order_index: int
    prompt: str
    prompt_type: ConvoGuideSectionPromptType
    title: str

    conversation_guide: "ConversationGuide"
    conversation_guide_id: int
    media: list["Media"] | None
    parent_prompt: "ConversationGuideSection" | None
    parent_prompt_id: int | None
    structural_tag: "Tag" | None
    structural_tag_id: int | None

    class Config:
        from_attributes: bool = True


class ConversationGuide(BaseModel):
    ai_assisted_generation: bool
    description: str
    facilitated: bool
    id: int
    status: ConvoGuideStatus
    title: str
    type: ConvoGuideType
    visibility: Visibility

    creator_account: "Account"
    creator_account_id: int
    media: list["Media"] | None
    project: "Project"
    project_id: int

    class Config:
        from_attributes: bool = True


class ConversationMetric(BaseModel):
    calculation: str
    description: str
    id: int
    name: str
    notes: str | None
    value: str

    conversation: "Conversation"
    conversation_id: int
    creator_account: "Account"
    creator_account_id: int

    class Config:
        from_attributes: bool = True


class ConversationParticipantPersona(BaseModel):
    demographics: dict[str, Any]
    facilitator: bool

    conversation: "Conversation"
    conversation_id: int
    participant_persona: "Persona"
    participant_persona_id: int

    class Config:
        from_attributes: bool = True


class Conversation(BaseModel):
    cortico_id: int | None
    id: int
    last_updated: datetime
    recording_platform: str
    title: str

    conversation_guide: "ConversationGuide" | None
    conversation_guide_id: int | None
    participants: list["ConversationParticipantPersona"]
    project: "Project"
    project_id: int

    class Config:
        from_attributes: bool = True


class ConversionVoice(BaseModel):
    color: str
    conversion_model: str
    conversion_model_identifier: str
    id: int
    name: str

    meronymity_tags: list["Tag"]

    class Config:
        from_attributes: bool = True


class ExcerptTag(BaseModel):
    added_at_timestamp: datetime
    display_order_index: int

    added_by_account: "Account"
    added_by_account_id: int
    excerpt_id: int
    tag: "Tag"
    tag_id: int

    class Config:
        from_attributes: bool = True


class Excerpt(BaseModel):
    automatically_generated: bool
    cortico_highlight_id: int | None
    cortico_snippet_ids: list[int]
    end_ms_from_convo_start: int
    id: int
    last_updated: datetime
    notes: str | None
    share_location: str | None
    share_text: str | None
    start_ms_from_convo_start: int
    transcript: dict[str, Any]
    transformed: bool
    visibility: Visibility

    additional_speaker_personas: list["Persona"]
    audio: "Media"
    audio_id: int
    conversation_record: "Conversation"
    conversation_record_id: int
    creator_account: "Account"
    creator_account_id: int
    original_excerpt: "Excerpt" | None
    original_excerpt_id: int | None
    primary_speaker_persona: "Persona"
    primary_speaker_persona_id: int
    tags: list["ExcerptTag"]

    class Config:
        from_attributes: bool = True


class Media(BaseModel):
    description: str | None
    id: int
    name: str
    s3_link: str
    type: MediaType

    class Config:
        from_attributes: bool = True


class MedleyExcerpt(BaseModel):
    end_ms_from_convo_start: int
    start_ms_from_convo_start: int
    track_order_index: int

    added_by_account: "Account"
    added_by_account_id: int
    excerpt: "Excerpt"
    excerpt_id: int
    medley: "Medley"
    medley_id: int

    class Config:
        from_attributes: bool = True


class Medley(BaseModel):
    captioning: bool
    description: str | None
    id: int
    notes: str | None
    title: str

    additional_media: list["Media"]
    audio: "Media"
    audio_id: int
    cover_image: "Media" | None
    cover_image_id: int | None
    creator_account: "Account"
    creator_account_id: int
    excerpts: list["MedleyExcerpt"]

    class Config:
        from_attributes: bool = True


class Organization(BaseModel):
    cortico_id: int | None
    description: str | None
    id: int
    name: str

    tools: list["Tool"]

    class Config:
        from_attributes: bool = True


class Permission(BaseModel):
    id: int
    operation: PermissionOperation
    resource: str
    resource_cortico_id: int

    class Config:
        from_attributes: bool = True


class Persona(BaseModel):
    id: int
    name: str
    voice_color: str

    account: "Account"
    account_id: int
    avatar_image: "Media" | None
    avatar_image_id: int | None
    conversion_voice: "ConversionVoice" | None
    conversion_voice_id: int | None
    meronymity_tags: list["Tag"]
    parent_persona: "Persona" | None
    parent_persona_id: int | None

    class Config:
        from_attributes: bool = True


class Project(BaseModel):
    cortico_id: int | None
    cortico_resource_type: str | None
    description: str | None
    id: int
    name: str

    accounts: list["Account"]
    organization: "Organization"
    organization_id: int
    parent_project: "Project" | None
    parent_project_id: int | None

    class Config:
        from_attributes: bool = True


class Role(BaseModel):
    cortico_id: int
    id: int
    name: str
    resource: str
    resource_cortico_id: int

    accounts: list["Account"]
    organization: "Organization" | None
    organization_id: int | None
    permissions: list["Permission"]
    project: "Project" | None
    project_id: int | None

    class Config:
        from_attributes: bool = True


class Tag(BaseModel):
    color: str
    description: str
    display_order_index: int
    id: int
    name: str
    type: TagType

    creator_account: "Account"
    creator_account_id: int
    parent_tag: "Tag" | None
    parent_tag_id: int | None
    project: "Project"
    project_id: int

    class Config:
        from_attributes: bool = True


class Tool(BaseModel):
    description: str | None
    id: int
    name: str
    status: str

    class Config:
        from_attributes: bool = True
