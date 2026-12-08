"""Inventory quantity, finish manually, and hidden modes."""
from alembic import op
import sqlalchemy as sa
revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('inventory_items', sa.Column('tracking_mode',sa.String(20),nullable=False,server_default='quantity'))
    op.add_column('inventory_items', sa.Column('finished_at',sa.DateTime(),nullable=True))
    op.add_column('inventory_items', sa.Column('auto_sync',sa.Boolean(),nullable=False,server_default=sa.false()))

def downgrade():
    with op.batch_alter_table('inventory_items') as batch:
        batch.drop_column('auto_sync')
        batch.drop_column('finished_at')
        batch.drop_column('tracking_mode')
