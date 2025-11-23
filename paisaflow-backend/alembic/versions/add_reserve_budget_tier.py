"""Add reserve and budget_tier models

Revision ID: add_reserve_budget_tier
Revises: 
Create Date: 2025-11-22 23:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'add_reserve_budget_tier'
down_revision = None  # Update this to your last migration ID
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create reserves table
    op.create_table(
        'reserves',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('immediate_access_balance', sa.Float(), nullable=True, default=0.0),
        sa.Column('short_term_buffer_balance', sa.Float(), nullable=True, default=0.0),
        sa.Column('stability_fund_balance', sa.Float(), nullable=True, default=0.0),
        sa.Column('opportunity_fund_balance', sa.Float(), nullable=True, default=0.0),
        sa.Column('immediate_access_target', sa.Float(), nullable=True, default=0.0),
        sa.Column('short_term_buffer_target', sa.Float(), nullable=True, default=0.0),
        sa.Column('stability_fund_target', sa.Float(), nullable=True, default=0.0),
        sa.Column('opportunity_fund_target', sa.Float(), nullable=True, default=0.0),
        sa.Column('total_balance', sa.Float(), nullable=True, default=0.0),
        sa.Column('total_target', sa.Float(), nullable=True, default=0.0),
        sa.Column('completion_percentage', sa.Float(), nullable=True, default=0.0),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_allocation_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_withdrawal_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('allocation_strategy', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id')
    )
    op.create_index(op.f('ix_reserves_user_id'), 'reserves', ['user_id'], unique=False)
    
    # Create reserve_transactions table
    op.create_table(
        'reserve_transactions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('reserve_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('transaction_type', sa.String(), nullable=False),
        sa.Column('layer', sa.String(), nullable=False),
        sa.Column('amount', sa.Float(), nullable=False),
        sa.Column('reason', sa.String(), nullable=True),
        sa.Column('note', sa.String(), nullable=True),
        sa.Column('balance_after', sa.Float(), nullable=True),
        sa.Column('transaction_date', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['reserve_id'], ['reserves.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_reserve_transactions_reserve_id'), 'reserve_transactions', ['reserve_id'], unique=False)
    op.create_index(op.f('ix_reserve_transactions_user_id'), 'reserve_transactions', ['user_id'], unique=False)
    
    # Create budget_tiers table
    op.create_table(
        'budget_tiers',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('month', sa.Integer(), nullable=False),
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('survival_budget', sa.Float(), nullable=False),
        sa.Column('comfortable_budget', sa.Float(), nullable=False),
        sa.Column('surplus_budget', sa.Float(), nullable=False),
        sa.Column('current_tier', sa.String(), nullable=True, default='survival'),
        sa.Column('month_to_date_income', sa.Float(), nullable=True, default=0.0),
        sa.Column('month_to_date_expenses', sa.Float(), nullable=True, default=0.0),
        sa.Column('net_income', sa.Float(), nullable=True, default=0.0),
        sa.Column('recommended_spending_limit', sa.Float(), nullable=True),
        sa.Column('recommended_daily_limit', sa.Float(), nullable=True),
        sa.Column('days_remaining_in_month', sa.Integer(), nullable=True),
        sa.Column('tier_changed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('previous_tier', sa.String(), nullable=True),
        sa.Column('tier_change_count', sa.Integer(), nullable=True, default=0),
        sa.Column('predicted_end_of_month_tier', sa.String(), nullable=True),
        sa.Column('days_until_tier_change', sa.Integer(), nullable=True),
        sa.Column('probability_of_surplus', sa.Float(), nullable=True, default=0.0),
        sa.Column('is_at_risk', sa.Boolean(), nullable=True, default=False),
        sa.Column('risk_level', sa.String(), nullable=True),
        sa.Column('alert_message', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('category_breakdown', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('tier_history', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_budget_tiers_user_id'), 'budget_tiers', ['user_id'], unique=False)
    op.create_index('ix_budget_tiers_month_year', 'budget_tiers', ['month', 'year'], unique=False)


def downgrade() -> None:
    # Drop budget_tiers table
    op.drop_index('ix_budget_tiers_month_year', table_name='budget_tiers')
    op.drop_index(op.f('ix_budget_tiers_user_id'), table_name='budget_tiers')
    op.drop_table('budget_tiers')
    
    # Drop reserve_transactions table
    op.drop_index(op.f('ix_reserve_transactions_user_id'), table_name='reserve_transactions')
    op.drop_index(op.f('ix_reserve_transactions_reserve_id'), table_name='reserve_transactions')
    op.drop_table('reserve_transactions')
    
    # Drop reserves table
    op.drop_index(op.f('ix_reserves_user_id'), table_name='reserves')
    op.drop_table('reserves')
