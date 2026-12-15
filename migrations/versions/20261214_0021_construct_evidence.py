"""Add construct reports metadata and practice evidence check-ins.

Revision ID: 20261214_0021
Revises: 20261126_0020
Create Date: 2026-12-14
"""

import sqlalchemy as sa
from alembic import op

revision = "20261214_0021"
down_revision = "20261126_0020"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "content_report",
        sa.Column("construct_slug", sa.String(length=80), nullable=True),
    )
    op.add_column(
        "content_report",
        sa.Column("pair_index", sa.Integer(), nullable=True),
    )
    op.add_column(
        "content_report",
        sa.Column("attribution", sa.String(length=80), nullable=True),
    )

    op.create_table(
        "practice_evidence",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("language_id", sa.Integer(), nullable=False),
        sa.Column("surface", sa.String(length=24), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("task_id", sa.String(length=80), nullable=False),
        sa.Column("stage", sa.String(length=16), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("answer_text", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["language_id"], ["language.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "language_id",
            "surface",
            "slug",
            "task_id",
            "stage",
            name="uq_practice_evidence_attempt",
        ),
    )
    op.create_index(
        "ix_practice_evidence_user_lang_date",
        "practice_evidence",
        ["user_id", "language_id", "created_at"],
    )
    op.create_index(
        "ix_practice_evidence_lesson",
        "practice_evidence",
        ["user_id", "language_id", "surface", "slug"],
    )


def downgrade():
    op.drop_index(
        "ix_practice_evidence_lesson", table_name="practice_evidence"
    )
    op.drop_index(
        "ix_practice_evidence_user_lang_date", table_name="practice_evidence"
    )
    op.drop_table("practice_evidence")
    op.drop_column("content_report", "attribution")
    op.drop_column("content_report", "pair_index")
    op.drop_column("content_report", "construct_slug")
