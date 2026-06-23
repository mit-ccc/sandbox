"""fix analysis_results column type from json to text

Revision ID: c1d2e3f4a5b6
Revises: b3f1c2d4e5a6
Create Date: 2026-03-24

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "c1d2e3f4a5b6"
down_revision = "b3f1c2d4e5a6"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("forage_query", schema=None) as batch_op:
        batch_op.alter_column(
            "analysis_results",
            existing_type=sa.JSON(),
            type_=sa.String(),
            existing_nullable=True,
            postgresql_using="analysis_results::text",
        )


def downgrade():
    with op.batch_alter_table("forage_query", schema=None) as batch_op:
        batch_op.alter_column(
            "analysis_results",
            existing_type=sa.String(),
            type_=sa.JSON(),
            existing_nullable=True,
            postgresql_using="analysis_results::json",
        )
