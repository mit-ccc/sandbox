"""Cortico login.

Revision ID: 21e314414502
Revises: 72c606ea28d0
Create Date: 2025-08-07 20:12:41.782217

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "21e314414502"
down_revision = "72c606ea28d0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create PermissionOperation enum
    op.execute(
        "CREATE TYPE permissionoperation AS ENUM ('create', 'read', 'update', 'delete')"
    )

    # Remove recording_platform enum
    op.alter_column(
        "conversation",
        "recording_platform",
        type_=sa.String(50),
        postgresql_using="recording_platform::text",
    )
    op.execute("DROP TYPE IF EXISTS recordingplatform")

    # Remove roletype enum
    op.alter_column("role", "name", type_=sa.String(50), postgresql_using="name::text")
    op.execute("DROP TYPE IF EXISTS roletype")

    with op.batch_alter_table("account", schema=None) as batch_op:
        # Rename fora_user_id to cortico_id
        batch_op.alter_column(
            "fora_user_id", new_column_name="cortico_id", nullable=True
        )
        batch_op.alter_column("password", existing_type=sa.String(), nullable=True)
        # Add first_name and last_name fields
        batch_op.add_column(sa.Column("first_name", sa.String(), nullable=True))
        batch_op.add_column(sa.Column("last_name", sa.String(), nullable=True))

    with op.batch_alter_table("conversation", schema=None) as batch_op:
        # Add title column as nullable first
        batch_op.add_column(sa.Column("title", sa.String(length=255), nullable=True))
        # Add cortico_id field
        batch_op.alter_column(
            "fora_convo_id", new_column_name="cortico_id", nullable=True
        )
        batch_op.drop_constraint(
            batch_op.f("conversation_audio_id_fkey"), type_="foreignkey"
        )
        batch_op.drop_column("audio_id")

    # Populate the title column with default values for existing rows
    op.execute("UPDATE conversation SET title = '' WHERE title IS NULL")

    # Now make the title column NOT NULL
    with op.batch_alter_table("conversation", schema=None) as batch_op:
        batch_op.alter_column(
            "title", existing_type=sa.String(length=255), nullable=False
        )

    with op.batch_alter_table("organization", schema=None) as batch_op:
        # Add the cortico_id column
        batch_op.add_column(sa.Column("cortico_id", sa.Integer(), nullable=True))

    with op.batch_alter_table("medley_excerpt", schema=None) as batch_op:
        batch_op.alter_column("track_oder_index", new_column_name="track_order_index")

    # Handle permission table changes carefully to avoid NOT NULL constraint violations
    with op.batch_alter_table("permission", schema=None) as batch_op:
        # Replace name field with operation field using PermissionOperation enum
        batch_op.add_column(
            sa.Column(
                "operation",
                sa.Enum(
                    "create", "read", "update", "delete", name="permissionoperation"
                ),
                nullable=True,
            )
        )
        # Add resource and resource_cortico_id fields
        batch_op.add_column(sa.Column("resource", sa.String(length=90), nullable=True))
        batch_op.add_column(
            sa.Column("resource_cortico_id", sa.Integer(), nullable=True)
        )

    with op.batch_alter_table("project", schema=None) as batch_op:
        batch_op.add_column(sa.Column("cortico_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column("cortico_resource_type", sa.String(length=90), nullable=True)
        )

    # Handle role table changes carefully to avoid NOT NULL constraint violations
    with op.batch_alter_table("role", schema=None) as batch_op:
        # First, add columns as nullable
        batch_op.add_column(sa.Column("resource", sa.String(length=90), nullable=True))
        batch_op.add_column(
            sa.Column("resource_cortico_id", sa.Integer(), nullable=True)
        )
        batch_op.add_column(sa.Column("cortico_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("organization_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "role_organization_id_fkey", "organization", ["organization_id"], ["id"]
        )
        batch_op.drop_column("description")

    # Backfill the new columns with default values
    op.execute("UPDATE role SET resource = '' WHERE resource IS NULL")
    op.execute(
        "UPDATE role SET resource_cortico_id = 0 WHERE resource_cortico_id IS NULL"
    )
    op.execute("UPDATE role SET cortico_id = 0 WHERE cortico_id IS NULL")
    op.execute("UPDATE permission SET operation = 'read' WHERE operation IS NULL")
    op.execute("UPDATE permission SET resource = '' WHERE resource IS NULL")
    op.execute(
        "UPDATE permission SET resource_cortico_id = 0 WHERE resource_cortico_id "
        "IS NULL"
    )

    # Now make the columns NOT NULL
    with op.batch_alter_table("role", schema=None) as batch_op:
        batch_op.alter_column(
            "resource", existing_type=sa.String(length=90), nullable=False
        )
        batch_op.alter_column(
            "resource_cortico_id", existing_type=sa.Integer(), nullable=False
        )
        batch_op.alter_column("cortico_id", existing_type=sa.Integer(), nullable=False)

    with op.batch_alter_table("permission", schema=None) as batch_op:
        batch_op.alter_column(
            "operation",
            existing_type=sa.Enum(
                "create", "read", "update", "delete", name="permissionoperation"
            ),
            nullable=False,
        )
        batch_op.alter_column(
            "resource", existing_type=sa.String(length=90), nullable=False
        )
        batch_op.alter_column(
            "resource_cortico_id", existing_type=sa.Integer(), nullable=False
        )
        # Drop the old name field and level field
        batch_op.drop_column("name")
        batch_op.drop_column("level")

    op.execute("DROP TYPE IF EXISTS permissionlevel")

    # Update Excerpt model: rename fora fields to cortico fields
    with op.batch_alter_table("excerpt", schema=None) as batch_op:
        # Rename fora_highlight_id to cortico_highlight_id
        batch_op.alter_column(
            "fora_highlight_id", new_column_name="cortico_highlight_id"
        )
        # Drop fora_snippets column and add cortico_snippet_ids as JSON
        batch_op.drop_column("fora_snippets")
        batch_op.add_column(sa.Column("cortico_snippet_ids", sa.JSON(), nullable=True))

    # Update ConversationGuideSection model: change title field length from 90 to 250
    with op.batch_alter_table("conversation_guide_section", schema=None) as batch_op:
        batch_op.alter_column(
            "title", existing_type=sa.String(length=90), type_=sa.String(length=250)
        )


def downgrade() -> None:
    # Revert ConversationGuideSection model: change title field length from 250 to 90
    with op.batch_alter_table("conversation_guide_section", schema=None) as batch_op:
        batch_op.alter_column(
            "title", existing_type=sa.String(length=250), type_=sa.String(length=90)
        )

    with op.batch_alter_table("excerpt", schema=None) as batch_op:
        batch_op.alter_column(
            "cortico_highlight_id", new_column_name="fora_highlight_id"
        )
        batch_op.drop_column("cortico_snippet_ids")
        batch_op.add_column(sa.Column("fora_snippets", sa.String(), nullable=True))

    # Add recording_platform enum and copy data from string column to enum column
    op.execute(
        "CREATE TYPE recordingplatform AS ENUM ('mobile', 'zoom', 'handheld', "
        "'computer')"
    )
    op.add_column(
        "conversation",
        sa.Column(
            "recording_platform_temp",
            sa.Enum("mobile", "zoom", "handheld", "computer", name="recordingplatform"),
            nullable=True,
        ),
    )
    op.execute(
        """
        UPDATE conversation
        SET recording_platform_temp = CASE
            WHEN recording_platform = 'mobile_phone' THEN 'mobile'::recordingplatform
            WHEN recording_platform = 'zoom' THEN 'zoom'::recordingplatform
            WHEN recording_platform = 'handheld_recorder' THEN
                'handheld'::recordingplatform
            WHEN recording_platform = 'computer' THEN 'computer'::recordingplatform
            ELSE 'computer'::recordingplatform
        END
    """
    )
    op.drop_column("conversation", "recording_platform")
    op.alter_column(
        "conversation", "recording_platform_temp", new_column_name="recording_platform"
    )
    op.alter_column("conversation", "recording_platform", nullable=False)

    # Add roletype enum and copy data from string column to enum column
    op.execute(
        "CREATE TYPE roletype AS ENUM ('admin', 'facilitator', 'participant', "
        "'sensemaker', 'super_admin')"
    )
    op.add_column(
        "role",
        sa.Column(
            "name_tmp",
            sa.Enum(
                "admin",
                "facilitator",
                "participant",
                "sensemaker",
                "super_admin",
                name="roletype",
            ),
            nullable=True,
        ),
    )
    op.execute(
        """
        UPDATE role
        SET name_tmp = CASE
            WHEN name = 'admin' THEN 'admin'::roletype
            WHEN name = 'facilitator' THEN 'facilitator'::roletype
            WHEN name = 'participant' THEN 'participant'::roletype
            WHEN name = 'sensemaker' THEN 'sensemaker'::roletype
            WHEN name = 'super_admin' THEN 'super_admin'::roletype
            ELSE 'participant'::roletype
        END
    """
    )
    op.drop_column("role", "name")
    op.alter_column("role", "name_tmp", new_column_name="name")
    op.alter_column("role", "name", nullable=False)

    # Handle role table changes carefully to avoid NOT NULL constraint violations
    with op.batch_alter_table("role", schema=None) as batch_op:
        # First add description column as nullable
        batch_op.add_column(
            sa.Column(
                "description",
                sa.VARCHAR(length=200),
                autoincrement=False,
                nullable=True,
            )
        )
        batch_op.drop_constraint("role_organization_id_fkey", type_="foreignkey")
        batch_op.drop_column("organization_id")
        batch_op.drop_column("cortico_id")
        batch_op.drop_column("resource_cortico_id")
        batch_op.drop_column("resource")

    # Backfill description with default value
    op.execute("UPDATE role SET description = '' WHERE description IS NULL")

    # Make description NOT NULL
    with op.batch_alter_table("role", schema=None) as batch_op:
        batch_op.alter_column(
            "description", existing_type=sa.VARCHAR(length=200), nullable=False
        )

    with op.batch_alter_table("project", schema=None) as batch_op:
        batch_op.drop_column("cortico_resource_type")
        batch_op.drop_column("cortico_id")

    # Handle permission table changes carefully
    op.execute(
        "CREATE TYPE permissionlevel AS ENUM ('user', 'project', 'organization', "
        "'everything')"
    )
    with op.batch_alter_table("permission", schema=None) as batch_op:
        # Add back name and level fields
        batch_op.add_column(sa.Column("name", sa.String(length=90), nullable=True))
        batch_op.add_column(
            sa.Column(
                "level",
                sa.Enum(
                    "user",
                    "project",
                    "organization",
                    "everything",
                    name="permissionlevel",
                ),
                nullable=True,
            )
        )
        # Drop the new fields
        batch_op.drop_column("operation")
        batch_op.drop_column("resource")
        batch_op.drop_column("resource_cortico_id")

    # Backfill old permission fields
    op.execute("UPDATE permission SET name = '' WHERE name IS NULL")
    op.execute("UPDATE permission SET level = 'user' WHERE level IS NULL")

    # Make old permission fields NOT NULL
    with op.batch_alter_table("permission", schema=None) as batch_op:
        batch_op.alter_column(
            "name", existing_type=sa.String(length=90), nullable=False
        )
        batch_op.alter_column(
            "level",
            existing_type=sa.Enum(
                "user", "project", "organization", "everything", name="permissionlevel"
            ),
            nullable=False,
        )

    with op.batch_alter_table("organization", schema=None) as batch_op:
        batch_op.drop_column("cortico_id")

    with op.batch_alter_table("conversation", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("audio_id", sa.INTEGER(), autoincrement=False, nullable=True)
        )
        batch_op.create_foreign_key(
            batch_op.f("conversation_audio_id_fkey"), "media", ["audio_id"], ["id"]
        )
        batch_op.alter_column(
            "cortico_id", new_column_name="fora_convo_id", nullable=True
        )
        batch_op.drop_column("title")

    # Set NULL passwords to empty string
    op.execute("UPDATE account SET password = '' WHERE password IS NULL")

    with op.batch_alter_table("account", schema=None) as batch_op:
        batch_op.alter_column(
            "cortico_id", new_column_name="fora_user_id", nullable=False
        )
        batch_op.alter_column("password", existing_type=sa.String(), nullable=False)
        batch_op.drop_column("first_name")
        batch_op.drop_column("last_name")

    # Remove new enum values from roletype
    op.execute(
        "UPDATE role SET name = 'participant' WHERE name IN "
        "('manager', 'viewer', 'highlighter', 'collaborator', 'host', 'member')"
    )
    op.execute("ALTER TYPE roletype RENAME TO roletype_old")
    op.execute(
        "CREATE TYPE roletype AS ENUM ("
        "'admin', 'facilitator', 'participant', 'sensemaker', 'super_admin')"
    )
    op.execute(
        "ALTER TABLE role ALTER COLUMN name TYPE roletype USING name::text::roletype"
    )
    op.execute("DROP TYPE roletype_old")

    op.execute("DROP TYPE permissionoperation")
