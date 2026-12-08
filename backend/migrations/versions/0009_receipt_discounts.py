"""Receipt-level discounts."""
from alembic import op
import sqlalchemy as sa

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('transactions', sa.Column('discount_cents', sa.Integer(), nullable=False, server_default='0'))


def downgrade():
    with op.batch_alter_table('transactions') as batch:
        batch.drop_column('discount_cents')
