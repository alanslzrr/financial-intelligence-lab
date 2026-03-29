"""add ai module tables

Revision ID: a1b2c3d4e5f6
Revises: 520f848c19c9
Create Date: 2026-03-28 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, Sequence[str], None] = '520f848c19c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # core table: financial events
    op.create_table(
        'financial_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text('gen_random_uuid()')),
        sa.Column('event_type', sa.String(50), nullable=False),
        sa.Column('entity_type', sa.String(30), nullable=False),
        sa.Column('entity_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('title', sa.String(500), nullable=True),
        sa.Column('payload', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_financial_events_entity',
                    'financial_events', ['entity_type', 'entity_id'])
    op.create_index('ix_financial_events_type_created',
                    'financial_events', ['event_type', 'created_at'])

    # sentiment scores
    op.create_table(
        'sentiment_scores',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text('gen_random_uuid()')),
        sa.Column('asset_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('event_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('score', sa.Numeric(6, 4), nullable=False),
        sa.Column('label', sa.String(20), nullable=False),
        sa.Column('confidence', sa.Numeric(5, 4), nullable=True),
        sa.Column('model_version', sa.String(50), nullable=False),
        sa.Column('source', sa.String(100), nullable=True),
        sa.Column('source_text', sa.Text, nullable=True),
        sa.Column('scored_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['asset_id'], ['assets.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['event_id'], ['financial_events.id'],
                                ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_sentiment_asset_date',
                    'sentiment_scores', ['asset_id', 'scored_at'])

    # price predictions
    op.create_table(
        'predictions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text('gen_random_uuid()')),
        sa.Column('asset_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('event_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('model_name', sa.String(50), nullable=False),
        sa.Column('horizon_days', sa.Integer, nullable=False),
        sa.Column('predicted_price', sa.Numeric(12, 4), nullable=False),
        sa.Column('predicted_direction', sa.String(10), nullable=True),
        sa.Column('confidence', sa.Numeric(5, 4), nullable=True),
        sa.Column('features_used', postgresql.JSONB, nullable=True),
        sa.Column('predicted_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['asset_id'], ['assets.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['event_id'], ['financial_events.id'],
                                ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_predictions_asset_date',
                    'predictions', ['asset_id', 'predicted_at'])

    # rebalancing recommendations
    op.create_table(
        'rebalancing_recommendations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text('gen_random_uuid()')),
        sa.Column('portfolio_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('event_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('current_weights', postgresql.JSONB, nullable=False),
        sa.Column('recommended_weights', postgresql.JSONB, nullable=False),
        sa.Column('trades', postgresql.JSONB, nullable=False),
        sa.Column('signals_used', postgresql.JSONB, nullable=True),
        sa.Column('constraints_config', postgresql.JSONB, nullable=False),
        sa.Column('all_constraints_satisfied', sa.Boolean, nullable=False,
                  server_default='true'),
        sa.Column('solver_time_ms', sa.Integer, nullable=True),
        sa.Column('sharpe_before', sa.Numeric(8, 4), nullable=True),
        sa.Column('sharpe_after', sa.Numeric(8, 4), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='pending'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['portfolio_id'], ['portfolios.id'],
                                ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['event_id'], ['financial_events.id'],
                                ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_rebalancing_portfolio_date',
                    'rebalancing_recommendations', ['portfolio_id', 'created_at'])

    # document extractions
    op.create_table(
        'document_extractions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text('gen_random_uuid()')),
        sa.Column('event_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('filename', sa.String(255), nullable=False),
        sa.Column('document_type', sa.String(50), nullable=True),
        sa.Column('file_path', sa.String(500), nullable=False),
        sa.Column('processing_status', sa.String(20), nullable=False,
                  server_default='pending'),
        sa.Column('extracted_data', postgresql.JSONB, nullable=True),
        sa.Column('extraction_metrics', postgresql.JSONB, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()')),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['event_id'], ['financial_events.id'],
                                ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )

    # async task tracking (celery)
    op.create_table(
        'task_tracking',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text('gen_random_uuid()')),
        sa.Column('celery_task_id', sa.String(255), unique=True, nullable=False),
        sa.Column('task_type', sa.String(50), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default='pending'),
        sa.Column('input_params', postgresql.JSONB, nullable=True),
        sa.Column('result', postgresql.JSONB, nullable=True),
        sa.Column('error_message', sa.Text, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()')),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_task_tracking_celery_id',
                    'task_tracking', ['celery_task_id'])
    op.create_index('ix_task_tracking_type_status',
                    'task_tracking', ['task_type', 'status'])


def downgrade() -> None:
    op.drop_table('task_tracking')
    op.drop_table('document_extractions')
    op.drop_table('rebalancing_recommendations')
    op.drop_table('predictions')
    op.drop_table('sentiment_scores')
    op.drop_table('financial_events')
