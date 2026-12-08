"""Built-in category icons and portable custom logos."""
from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'

def upgrade():
    op.add_column('categories', sa.Column('icon', sa.String(30), nullable=False, server_default='tag'))
    op.add_column('categories', sa.Column('image_data', sa.Text(), nullable=True))
    icons = {
        'Food':'food','Groceries':'cart','Restaurants':'food','Takeaway':'takeaway','Coffee':'coffee','Snacks':'cookie',
        'Home':'home','Rent':'key','Utilities':'bolt','Household':'sparkles','Furniture':'sofa',
        'Transport':'train','Public transport':'train','Taxi':'car','Train':'train','Flights':'plane',
        'Personal':'person','Clothing':'shirt','Personal care':'bottle','Health':'medical',
        'Entertainment':'gamepad','Games':'gamepad','Cinema':'film','Activities':'ticket',
        'Travel':'globe','Accommodation':'bed','Education':'graduation','University':'graduation','Books':'book','Courses':'laptop',
    }
    for name, icon in icons.items():
        op.get_bind().execute(sa.text('UPDATE categories SET icon=:icon WHERE name=:name'), {'name':name,'icon':icon})

def downgrade():
    op.drop_column('categories', 'image_data')
    op.drop_column('categories', 'icon')
