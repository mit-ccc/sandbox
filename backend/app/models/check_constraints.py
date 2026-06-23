"""Check constraints for data models."""

from typing import Any

from sqlalchemy import event

from app.models.conversation_guide_section import ConversationGuideSection
from app.models.conversion_voice import ConversionVoice
from app.models.excerpt import Excerpt
from app.models.medley import Medley
from app.models.persona import Persona
from app.models.project import Project


@event.listens_for(Medley, "before_insert")
@event.listens_for(Medley, "before_update")
def check_cover_image(mapper: Any, connection: Any, target: Any) -> None:
    """Makes sure media format is image if adding as medley cover image."""
    cover_image = target.cover_image
    if cover_image and cover_image.type.value != "image":
        raise ValueError("Media.type must be 'Image' if setting as medley.cover_image.")


@event.listens_for(Persona, "before_insert")
@event.listens_for(Persona, "before_update")
def check_persona_meronymity_tags(mapper: Any, connection: Any, target: Any) -> None:
    """Makes sure tag type is identity if adding as persona meronymity tag."""
    meronymity_tags = target.meronymity_tags
    if meronymity_tags:
        for tag in meronymity_tags:
            if tag.type.value != "identity":
                raise ValueError(
                    "Tag.type must be 'Identity' if setting as persona.meronymity_tag."
                )


@event.listens_for(ConversationGuideSection, "before_insert")
@event.listens_for(ConversationGuideSection, "before_update")
def check_structural_tag(mapper: Any, connection: Any, target: Any) -> None:
    """Makes sure tag is structural if adding as conversation guide's structural tag."""
    structural_tag = target.structural_tag
    if structural_tag and structural_tag.type.value != "structural":
        raise ValueError(
            "Tag.type must be 'Structural' if setting as "
            "conversation_guide.structural_tag."
        )


@event.listens_for(Excerpt, "before_insert")
@event.listens_for(Excerpt, "before_update")
def check_transformed_excerpt_original_excerpt(
    mapper: Any, connection: Any, target: Any
) -> None:
    """Makes sure transformed excerpts have an original excerpt."""
    transformed = target.transformed
    original_excerpt = target.original_excerpt
    if transformed and original_excerpt is None:
        raise ValueError("Transformed excerpts must have an original excerpt.")


@event.listens_for(ConversionVoice, "before_insert")
@event.listens_for(ConversionVoice, "before_update")
def check_voice_meronymity_tags(mapper: Any, connection: Any, target: Any) -> None:
    """Makes sure tag type is identity if adding as conversion voice meronymity tag."""
    meronymity_tags = target.meronymity_tags
    if meronymity_tags:
        for tag in meronymity_tags:
            if tag.type.value != "identity":
                raise ValueError(
                    "Tag.type must be 'Identity' if setting as "
                    "conversion_voice.meronymity_tag."
                )


@event.listens_for(Project, "before_insert")
@event.listens_for(Project, "before_update")
def validate_project_accounts(mapper: Any, connection: Any, target: Any) -> None:
    """Makes sure projects have at least one account."""
    accounts = target.accounts
    if len(accounts) == 0:
        raise ValueError("Project must have at least one account.")
