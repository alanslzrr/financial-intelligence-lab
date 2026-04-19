"""add opportunity scout tables

Revision ID: d5a1f0c2e9b3
Revises: c8f4e2a91b07
Create Date: 2026-04-19 09:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "d5a1f0c2e9b3"
down_revision: Union[str, Sequence[str], None] = "c8f4e2a91b07"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# we materialize the enum values once so both upgrade and downgrade agree
RISK_PROFILE_VALUES = ("CONSERVATIVE", "MODERATE", "AGGRESSIVE")
UNIVERSE_KIND_VALUES = ("SP52", "SECTOR", "PORTFOLIO", "MANUAL")
OPPORTUNITY_DECISION_VALUES = (
    "BUY_CANDIDATE",
    "WATCH",
    "AVOID",
    "INSUFFICIENT_CONVICTION",
)


def upgrade() -> None:
    # postgres needs the enum types created before we can use them in columns.
    # on other dialects (sqlite in dev smoke tests) sqlalchemy handles this
    # internally when we pass `create_type=True`, so we guard on dialect.
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    risk_profile_enum = postgresql.ENUM(
        *RISK_PROFILE_VALUES, name="riskprofile", create_type=False
    )
    universe_kind_enum = postgresql.ENUM(
        *UNIVERSE_KIND_VALUES, name="universekind", create_type=False
    )
    opportunity_decision_enum = postgresql.ENUM(
        *OPPORTUNITY_DECISION_VALUES,
        name="opportunitydecision",
        create_type=False,
    )

    if is_postgres:
        postgresql.ENUM(*RISK_PROFILE_VALUES, name="riskprofile").create(bind, checkfirst=True)
        postgresql.ENUM(*UNIVERSE_KIND_VALUES, name="universekind").create(bind, checkfirst=True)
        postgresql.ENUM(
            *OPPORTUNITY_DECISION_VALUES,
            name="opportunitydecision",
        ).create(bind, checkfirst=True)

    op.create_table(
        "opportunity_scout_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("universe_kind", universe_kind_enum, nullable=False),
        sa.Column("universe_label", sa.String(length=200), nullable=True),
        sa.Column("risk_profile", risk_profile_enum, nullable=False),
        sa.Column("use_sentiment", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("use_prediction", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("use_fundamentals", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("use_news", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("universe_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("evaluated_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("shortlist_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("degraded_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("excluded_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("data_as_of", sa.DateTime(), nullable=True),
        sa.Column("llm_status", sa.String(length=20), nullable=False, server_default="ok"),
        sa.Column("universe_snapshot", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("ranking_snapshot", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("summary_text", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_opportunity_scout_runs_user_id",
        "opportunity_scout_runs",
        ["user_id"],
    )
    op.create_index(
        "ix_opportunity_scout_runs_portfolio_id",
        "opportunity_scout_runs",
        ["portfolio_id"],
    )
    op.create_index(
        "ix_opportunity_scout_runs_risk_profile",
        "opportunity_scout_runs",
        ["risk_profile"],
    )

    op.create_table(
        "opportunity_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("opportunity_scout_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("sector", sa.String(length=80), nullable=True),
        sa.Column("decision", opportunity_decision_enum, nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("opportunity_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("technical_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("prediction_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("sentiment_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("fundamental_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("news_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("risk_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("freshness_penalty", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("profile_adjustment", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("expected_return_proxy", sa.Float(), nullable=True),
        sa.Column("snapshot", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("llm_reasoning", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_opportunity_items_run_id",
        "opportunity_items",
        ["run_id"],
    )
    op.create_index(
        "ix_opportunity_items_symbol",
        "opportunity_items",
        ["symbol"],
    )

    op.create_table(
        "opportunity_questions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "opportunity_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("opportunity_items.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("llm_status", sa.String(length=20), nullable=False, server_default="ok"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_opportunity_questions_opportunity_id",
        "opportunity_questions",
        ["opportunity_id"],
    )
    op.create_index(
        "ix_opportunity_questions_user_id",
        "opportunity_questions",
        ["user_id"],
    )


def downgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    op.drop_index("ix_opportunity_questions_user_id", table_name="opportunity_questions")
    op.drop_index("ix_opportunity_questions_opportunity_id", table_name="opportunity_questions")
    op.drop_table("opportunity_questions")

    op.drop_index("ix_opportunity_items_symbol", table_name="opportunity_items")
    op.drop_index("ix_opportunity_items_run_id", table_name="opportunity_items")
    op.drop_table("opportunity_items")

    op.drop_index("ix_opportunity_scout_runs_risk_profile", table_name="opportunity_scout_runs")
    op.drop_index("ix_opportunity_scout_runs_portfolio_id", table_name="opportunity_scout_runs")
    op.drop_index("ix_opportunity_scout_runs_user_id", table_name="opportunity_scout_runs")
    op.drop_table("opportunity_scout_runs")

    if is_postgres:
        postgresql.ENUM(name="opportunitydecision").drop(bind, checkfirst=True)
        postgresql.ENUM(name="universekind").drop(bind, checkfirst=True)
        postgresql.ENUM(name="riskprofile").drop(bind, checkfirst=True)
