"""Association tables."""

from app.models.core import db

# Accounts and projects (unidirectional, account -> project)
account_project = db.Table(
    "account_project",
    db.Column("account_id", db.ForeignKey("account.id"), primary_key=True),
    db.Column("project_id", db.ForeignKey("project.id"), primary_key=True),
)

# Accounts and roles (unidirectional, account -> role)
account_role = db.Table(
    "account_role",
    db.Column("account_id", db.ForeignKey("account.id"), primary_key=True),
    db.Column("role_id", db.ForeignKey("role.id"), primary_key=True),
)

# Boards and excerpts (unidirectional, board -> excerpt)
board_excerpt = db.Table(
    "board_excerpt",
    db.Column("board_id", db.ForeignKey("board.id"), primary_key=True),
    db.Column("excerpt_id", db.ForeignKey("excerpt.id"), primary_key=True),
)

# Conversion voices and meronymity tags (unidirectional, voice -> tag)
conversion_voice_tag = db.Table(
    "conversion_voice_tag",
    db.Column("voice_id", db.ForeignKey("conversion_voice.id"), primary_key=True),
    db.Column("tag_id", db.ForeignKey("tag.id"), primary_key=True),
)

# Email captures and additional tools (unidirectional, email capture -> tool)
email_capture_additional_tool = db.Table(
    "email_capture_additional_tool",
    db.Column("email_capture_id", db.ForeignKey("email_capture.id"), primary_key=True),
    db.Column("tool_id", db.ForeignKey("tool.id"), primary_key=True),
)

# Excerpts and additional speakers (unidirectional, excerpt -> speaker)
excerpt_additional_speaker_persona = db.Table(
    "excerpt_additional_speaker_persona",
    db.Column("excerpt_id", db.ForeignKey("excerpt.id"), primary_key=True),
    db.Column("speaker_persona_id", db.ForeignKey("persona.id"), primary_key=True),
)

# Forage query corpora (unidirectional, forage query -> project)
forage_query_corpus = db.Table(
    "forage_query_corpus",
    db.Column("forage_query_id", db.ForeignKey("forage_query.id"), primary_key=True),
    db.Column(
        "project_id", db.ForeignKey("project.id", ondelete="CASCADE"), primary_key=True
    ),
)

# Conversation guides and media (unidirectional, guide -> media)
guide_media = db.Table(
    "guide_media",
    db.Column("guide_id", db.ForeignKey("conversation_guide.id"), primary_key=True),
    db.Column("media_id", db.ForeignKey("media.id"), primary_key=True),
)

# Conversation guide sections and media (unidirectional, guide section -> media)
guide_section_media = db.Table(
    "guide_section_media",
    db.Column(
        "guide_section_id",
        db.ForeignKey("conversation_guide_section.id"),
        primary_key=True,
    ),
    db.Column("media_id", db.ForeignKey("media.id"), primary_key=True),
)

# Medleys and media (unidirectional, medley -> media)
medley_media = db.Table(
    "medley_media",
    db.Column("medley_id", db.ForeignKey("medley.id"), primary_key=True),
    db.Column("media_id", db.ForeignKey("media.id"), primary_key=True),
)

# Organizations and tools (unidirectional, organization -> tool)
organization_tool = db.Table(
    "organization_tool",
    db.Column("organization_id", db.ForeignKey("organization.id"), primary_key=True),
    db.Column("tool_id", db.ForeignKey("tool.id"), primary_key=True),
)

# Personas and meronymity tags (unidirectional, persona -> tag)
persona_tag = db.Table(
    "persona_tag",
    db.Column("persona_id", db.ForeignKey("persona.id"), primary_key=True),
    db.Column("tag_id", db.ForeignKey("tag.id"), primary_key=True),
)

# Projects and conversations (bidirectional)
project_conversation = db.Table(
    "project_conversation",
    db.Column("project_id", db.ForeignKey("project.id"), primary_key=True),
    db.Column("conversation_id", db.ForeignKey("conversation.id"), primary_key=True),
)

# Roles and permissions (unidirectional, role -> permission)
role_permission = db.Table(
    "role_permission",
    db.Column("role_id", db.ForeignKey("role.id"), primary_key=True),
    db.Column("permission_id", db.ForeignKey("permission.id"), primary_key=True),
)
