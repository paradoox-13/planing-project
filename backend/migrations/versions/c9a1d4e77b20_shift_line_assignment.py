"""shift line assignment

Revision ID: c9a1d4e77b20
Revises: b47066eda500
Create Date: 2026-12-05 08:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c9a1d4e77b20"
down_revision: str | None = "b47066eda500"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("shift_definitions") as batch:
        batch.add_column(sa.Column("line_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_shift_definitions_line_id_production_lines",
            "production_lines",
            ["line_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index("ix_shift_definitions_line_id", ["line_id"])


def downgrade() -> None:
    with op.batch_alter_table("shift_definitions") as batch:
        batch.drop_index("ix_shift_definitions_line_id")
        batch.drop_constraint(
            "fk_shift_definitions_line_id_production_lines", type_="foreignkey"
        )
        batch.drop_column("line_id")
