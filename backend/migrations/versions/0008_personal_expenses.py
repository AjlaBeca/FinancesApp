"""Store additional personal expenses separately from household transactions."""
from alembic import op
import sqlalchemy as sa

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'personal_expenses',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('amount_cents', sa.Integer(), nullable=False),
    )
    op.create_index('ix_personal_expenses_date', 'personal_expenses', ['date'])


def downgrade():
    op.drop_index('ix_personal_expenses_date', table_name='personal_expenses')
    op.drop_table('personal_expenses')
