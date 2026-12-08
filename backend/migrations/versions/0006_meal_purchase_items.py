"""Link meal ingredients to the specific purchased items used."""
from alembic import op
import sqlalchemy as sa
revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table('meal_ingredients') as batch:
        batch.add_column(sa.Column('purchase_item_id', sa.Integer(), nullable=True))
        batch.create_foreign_key('fk_meal_ingredient_purchase_item', 'transaction_items', ['purchase_item_id'], ['id'], ondelete='SET NULL')
    # Preserve old whole-receipt meals by making their implicit all-items choice explicit.
    op.execute("""INSERT INTO meal_ingredients (meal_id,name,product_key,quantity,unit,fallback_cents,purchase_item_id)
        SELECT m.id,i.name,i.product_key,i.quantity,i.unit,i.total_cents,i.id FROM meals m
        JOIN transaction_items i ON i.transaction_id=m.transaction_id
        WHERE NOT EXISTS (SELECT 1 FROM meal_ingredients g WHERE g.meal_id=m.id)""")
    op.execute("""UPDATE meal_ingredients SET purchase_item_id=(
        SELECT MIN(i.id) FROM transaction_items i JOIN meals m ON m.transaction_id=i.transaction_id
        WHERE m.id=meal_ingredients.meal_id AND i.product_key=meal_ingredients.product_key)
        WHERE purchase_item_id IS NULL AND 1=(
        SELECT COUNT(*) FROM transaction_items i JOIN meals m ON m.transaction_id=i.transaction_id
        WHERE m.id=meal_ingredients.meal_id AND i.product_key=meal_ingredients.product_key)""")

def downgrade():
    with op.batch_alter_table('meal_ingredients') as batch:
        batch.drop_constraint('fk_meal_ingredient_purchase_item', type_='foreignkey')
        batch.drop_column('purchase_item_id')
