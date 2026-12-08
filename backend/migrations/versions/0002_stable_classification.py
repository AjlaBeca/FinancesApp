"""Stable food classifications and recurring occurrence identities."""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'

def upgrade():
    op.add_column('households', sa.Column('is_demo', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('categories', sa.Column('food_group', sa.String(30), nullable=True))
    op.execute("UPDATE categories SET food_group = 'groceries' WHERE name = 'Groceries'")
    op.execute("UPDATE categories SET food_group = 'eating-out' WHERE name IN ('Restaurants', 'Takeaway')")
    op.execute("UPDATE categories SET food_group = 'coffee-snacks' WHERE name IN ('Coffee', 'Snacks')")
    # Keep actual payment date independent of its scheduled occurrence.
    with op.batch_alter_table('transactions') as batch:
        batch.add_column(sa.Column('recurring_due_date', sa.Date(), nullable=True))
        batch.drop_constraint('uq_recurring_date', type_='unique')
        batch.create_unique_constraint('uq_recurring_due', ['recurring_id', 'recurring_due_date'])
    op.execute('UPDATE transactions SET recurring_due_date = date WHERE recurring_id IS NOT NULL')

def downgrade():
    with op.batch_alter_table('transactions') as batch:
        batch.drop_constraint('uq_recurring_due', type_='unique')
        batch.drop_column('recurring_due_date')
        batch.create_unique_constraint('uq_recurring_date', ['recurring_id', 'date'])
    op.drop_column('categories', 'food_group')
    op.drop_column('households', 'is_demo')
