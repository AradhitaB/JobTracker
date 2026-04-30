"""add source_message_id to jobs

Revision ID: a1b2c3d4e5f6
Revises: 625f0da3ba82
Create Date: 2026-04-16 00:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "625f0da3ba82"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("source_message_id", sa.String(length=500), nullable=True))
    op.create_index("ix_jobs_source_message_id", "jobs", ["source_message_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_jobs_source_message_id", table_name="jobs")
    op.drop_column("jobs", "source_message_id")
