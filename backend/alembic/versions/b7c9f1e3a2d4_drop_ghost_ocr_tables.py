"""drop ghost ocr tables and orphan event_id columns

the `financial_events` table was designed as a central join node for
sentiment, predictions, rebalancing recommendations, and document
extractions, but nothing in the backend ever inserted rows into it; the
related `event_id` columns were left nullable with ``ON DELETE SET NULL``
and stayed empty in practice.

`document_extractions` belonged to the OCR pipeline that was abandoned in
favor of the visual volatility (CWT) path. both tables are removed here.

this migration also drops the dangling ``event_id`` column on sentiment
scores, predictions, and rebalancing recommendations so the schema stops
advertising a relationship that never materialized.

Revision ID: b7c9f1e3a2d4
Revises: a1b2c3d4e5f6
Create Date: 2026-04-14 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "b7c9f1e3a2d4"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_EVENT_FK_TABLES = (
    "sentiment_scores",
    "predictions",
    "rebalancing_recommendations",
)


def _drop_event_fk_if_exists(table_name: str) -> None:
    """postgres autogenerates fk names; use information_schema to drop them."""
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect == "postgresql":
        bind.execute(
            sa.text(
                """
                DO $$
                DECLARE
                    constraint_record RECORD;
                BEGIN
                    FOR constraint_record IN
                        SELECT tc.constraint_name
                        FROM information_schema.table_constraints tc
                        JOIN information_schema.constraint_column_usage ccu
                          ON tc.constraint_name = ccu.constraint_name
                         AND tc.table_schema = ccu.table_schema
                        WHERE tc.constraint_type = 'FOREIGN KEY'
                          AND tc.table_name = :tbl
                          AND ccu.table_name = 'financial_events'
                    LOOP
                        EXECUTE format(
                            'ALTER TABLE %I DROP CONSTRAINT %I',
                            :tbl,
                            constraint_record.constraint_name
                        );
                    END LOOP;
                END $$;
                """
            ),
            {"tbl": table_name},
        )
    else:
        # other dialects (sqlite during local tests) recreate tables via
        # batch_alter_table below, so no-op here.
        pass


def upgrade() -> None:
    # 1) drop document_extractions entirely (depends on financial_events + users)
    op.drop_table("document_extractions")

    # 2) drop the fk + event_id column from each dependent table
    for table_name in _EVENT_FK_TABLES:
        _drop_event_fk_if_exists(table_name)
        with op.batch_alter_table(table_name) as batch_op:
            batch_op.drop_column("event_id")

    # 3) drop financial_events itself
    op.drop_index("ix_financial_events_type_created", table_name="financial_events")
    op.drop_index("ix_financial_events_entity", table_name="financial_events")
    op.drop_table("financial_events")


def downgrade() -> None:
    # recreate financial_events and its indexes
    op.create_table(
        "financial_events",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("event_type", sa.String(50), nullable=False),
        sa.Column("entity_type", sa.String(30), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(500), nullable=True),
        sa.Column("payload", postgresql.JSONB, nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_financial_events_entity",
        "financial_events",
        ["entity_type", "entity_id"],
    )
    op.create_index(
        "ix_financial_events_type_created",
        "financial_events",
        ["event_type", "created_at"],
    )

    # restore event_id columns + fks
    for table_name in _EVENT_FK_TABLES:
        with op.batch_alter_table(table_name) as batch_op:
            batch_op.add_column(
                sa.Column(
                    "event_id",
                    postgresql.UUID(as_uuid=True),
                    nullable=True,
                )
            )
            batch_op.create_foreign_key(
                f"{table_name}_event_id_fkey",
                "financial_events",
                ["event_id"],
                ["id"],
                ondelete="SET NULL",
            )

    # recreate document_extractions
    op.create_table(
        "document_extractions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("document_type", sa.String(50), nullable=True),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column(
            "processing_status",
            sa.String(20),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("extracted_data", postgresql.JSONB, nullable=True),
        sa.Column("extraction_metrics", postgresql.JSONB, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["event_id"], ["financial_events.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
