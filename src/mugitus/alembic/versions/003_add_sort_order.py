"""Add sort_order to repositories.

Revision ID: 003
Revises: 002
Create Date: 2026-11-27
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "003"
down_revision: str | None = "002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "repositories",
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
    )
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT id FROM repositories ORDER BY name, id")).fetchall()
    for index, row in enumerate(rows):
        conn.execute(
            sa.text("UPDATE repositories SET sort_order = :sort_order WHERE id = :id"),
            {"sort_order": index, "id": row[0]},
        )


def downgrade() -> None:
    op.drop_column("repositories", "sort_order")
