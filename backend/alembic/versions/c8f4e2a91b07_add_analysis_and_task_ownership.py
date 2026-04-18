"""add analysis and task ownership

Revision ID: c8f4e2a91b07
Revises: b7c9f1e3a2d4
Create Date: 2026-04-18 10:03:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "c8f4e2a91b07"
down_revision: Union[str, Sequence[str], None] = "b7c9f1e3a2d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("analyses") as batch_op:
        batch_op.add_column(sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True))
        batch_op.create_foreign_key(
            "analyses_user_id_fkey",
            "users",
            ["user_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_index("ix_analyses_user_id", ["user_id"])

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        bind.execute(
            sa.text(
                """
                UPDATE analyses a
                   SET user_id = p.user_id
                  FROM portfolios p
                 WHERE a.portfolio_id = p.id
                   AND a.user_id IS NULL
                """
            )
        )

    with op.batch_alter_table("task_tracking") as batch_op:
        batch_op.add_column(sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True))
        batch_op.create_foreign_key(
            "task_tracking_user_id_fkey",
            "users",
            ["user_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_index("ix_task_tracking_user_id", ["user_id"])


def downgrade() -> None:
    with op.batch_alter_table("task_tracking") as batch_op:
        batch_op.drop_index("ix_task_tracking_user_id")
        batch_op.drop_constraint("task_tracking_user_id_fkey", type_="foreignkey")
        batch_op.drop_column("user_id")

    with op.batch_alter_table("analyses") as batch_op:
        batch_op.drop_index("ix_analyses_user_id")
        batch_op.drop_constraint("analyses_user_id_fkey", type_="foreignkey")
        batch_op.drop_column("user_id")
