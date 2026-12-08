"""Item categories are authoritative for detailed receipts."""
from alembic import op
import sqlalchemy as sa
revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None

def upgrade():
    op.execute('UPDATE transaction_items SET category_id = (SELECT category_id FROM transactions WHERE transactions.id = transaction_items.transaction_id) WHERE category_id IS NULL')
    with op.batch_alter_table('transaction_items') as batch:
        batch.alter_column('category_id', existing_type=sa.Integer(), nullable=False)
        batch.add_column(sa.Column('notes', sa.Text(), nullable=True))
    with op.batch_alter_table('transactions') as batch:
        batch.alter_column('category_id', existing_type=sa.Integer(), nullable=True)
        batch.add_column(sa.Column('notes', sa.Text(), nullable=True))
    op.execute('UPDATE transactions SET category_id = NULL WHERE EXISTS (SELECT 1 FROM transaction_items WHERE transaction_id = transactions.id)')

def downgrade():
    op.execute('UPDATE transactions SET category_id = (SELECT category_id FROM transaction_items WHERE transaction_id = transactions.id ORDER BY id LIMIT 1) WHERE category_id IS NULL')
    with op.batch_alter_table('transactions') as batch:
        batch.alter_column('category_id', existing_type=sa.Integer(), nullable=False)
        batch.drop_column('notes')
    with op.batch_alter_table('transaction_items') as batch:
        batch.alter_column('category_id', existing_type=sa.Integer(), nullable=True)
        batch.drop_column('notes')
