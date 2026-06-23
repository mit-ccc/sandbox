"""cascade delete forage_query_corpus on project delete

Revision ID: b3f1c2d4e5a6
Revises: a6eb0b1e79cf
Create Date: 2026-03-20

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "b3f1c2d4e5a6"
down_revision = "a6eb0b1e79cf"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint(
        "forage_query_corpus_project_id_fkey",
        "forage_query_corpus",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "forage_query_corpus_project_id_fkey",
        "forage_query_corpus",
        "project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade():
    op.drop_constraint(
        "forage_query_corpus_project_id_fkey",
        "forage_query_corpus",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "forage_query_corpus_project_id_fkey",
        "forage_query_corpus",
        "project",
        ["project_id"],
        ["id"],
    )
