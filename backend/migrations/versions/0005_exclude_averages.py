"""Allow real purchases to be excluded from typical spending statistics."""
from alembic import op
import sqlalchemy as sa
revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('transactions', sa.Column('exclude_from_averages', sa.Boolean(), nullable=False, server_default=sa.false()))

def downgrade():
    with op.batch_alter_table('transactions') as batch:
        batch.drop_column('exclude_from_averages')
