"""Serve the built desktop interface with a fictional, disposable household."""
from datetime import date
import os
from pathlib import Path
import random
import sys
import threading

ROOT = Path(__file__).resolve().parents[1]
AS_OF = date(2026, 9, 27)

# The parent capture script owns a new temporary directory for each run.
database = Path(sys.argv[1]).resolve() / 'showcase.db'
with database.open('xb'):
    pass
os.environ['DATABASE_URL'] = f'sqlite:///{database.as_posix()}'
sys.path[:0] = [str(ROOT), str(ROOT / 'backend')]

from alembic import command
from alembic.config import Config
from app import models as m, schemas as s, services as svc
from app.database import SessionLocal
from app.seed import foundation
from desktop import FinancesService


def populate(db):
    foundation(db)
    household = db.get(m.Household, 1)
    household.is_demo = True
    categories = {(row.parent_id, row.name): row.id for row in svc.rows(db, m.Category)}
    merchants = {}
    for name, parent, child in (
        ('Juniper Market', 'Food', 'Groceries'),
        ('Orchard Corner', 'Food', 'Groceries'),
        ('Little Ember Café', 'Food', 'Coffee'),
        ('Saffron Kitchen', 'Food', 'Restaurants'),
        ('Miso & Co.', 'Food', 'Takeaway'),
        ('Maple Court', 'Home', 'Rent'),
        ('Brightline Energy', 'Home', 'Utilities'),
        ('Oak & Loom', 'Home', 'Furniture'),
        ('CityLink', 'Transport', 'Public transport'),
        ('Northbound Rail', 'Transport', 'Train'),
        ('Harborlight Cinema', 'Entertainment', 'Cinema'),
        ('Seabird Guesthouse', 'Travel', 'Accommodation'),
        ('Paper Lantern Books', 'Education', 'Books'),
        ('Fieldwork Studio', 'Personal', 'Clothing'),
    ):
        category_id = categories[(categories[(None, parent)], child)]
        merchant = m.Merchant(name=name, category_id=category_id)
        db.add(merchant)
        merchants[name] = merchant
    db.commit()

    def spend(month, day, merchant_name, amount, payer, *, items=(), mode='equal',
              note=None, unusual=False, discount=0):
        merchant = merchants[merchant_name]
        return svc.save_transaction(db, s.TransactionInput(
            date=date(AS_OF.year, month, day), merchant_id=merchant.id,
            category_id=merchant.category_id, total_cents=amount, payer_id=payer,
            split=s.Split(mode=mode, ajla=60 if mode == 'percent' else 50),
            items=list(items), notes=note, exclude_from_averages=unusual,
            discount_cents=discount,
        ))

    rng = random.Random(608)
    products = (
        ('Sourdough', 1, 'pcs', 390),
        ('Free-range eggs', 6, 'pcs', 285),
        ('Oat milk', 2, 'L', 360),
        ('Cherry tomatoes', 500, 'g', 420),
        ('Greek yogurt', 500, 'g', 299),
        ('Baby spinach', 200, 'g', 235),
        ('Salmon fillets', 450, 'g', 875),
        ('Avocados', 3, 'pcs', 420),
        ('Basmati rice', 1, 'kg', 355),
        ('Blush apples', 1, 'kg', 275),
        ('Chickpeas', 2, 'pcs', 260),
        ('Olive oil', 500, 'ml', 720),
    )

    for month in range(3, AS_OF.month + 1):
        spend(month, 1, 'Maple Court', 76000, 2, unusual=True)
        spend(month, 3, 'Brightline Energy', rng.randint(4800, 7800), 1)
        spend(month, 5, 'CityLink', 4200, 1, mode='ajla')
        spend(month, 6, 'CityLink', 4200, 2, mode='faris')
        for index, day in enumerate((2, 7, 11, 16, 20, 26)):
            merchant = 'Juniper Market' if index % 3 != 1 else 'Orchard Corner'
            basket = [products[0], *rng.sample(products[1:], rng.randint(5, 9))]
            items = [
                s.ItemInput(name=name, quantity=quantity, unit=unit,
                            total_cents=cents + rng.randrange(-20, 56, 5),
                            category_id=merchants[merchant].category_id)
                for name, quantity, unit, cents in basket
            ]
            spend(month, day, merchant, None, 1 + index % 2, items=items,
                  note='Weekly grocery shop', discount=200 if index == 5 else 0)

        for day in rng.sample(range(3, 26), 5 + month % 4):
            merchant, low, high = rng.choice((
                ('Little Ember Café', 640, 1850), ('Saffron Kitchen', 3750, 7800),
                ('Miso & Co.', 2350, 4600), ('Harborlight Cinema', 2000, 3300),
                ('Paper Lantern Books', 1300, 4600),
            ))
            spend(month, day, merchant, rng.randint(low, high), rng.choice((1, 2)))

        svc.save_simple(db, m.Settlement, s.SettlementInput(
            date=date(AS_OF.year, month, 22), from_user_id=1, to_user_id=2,
            amount_cents=rng.randint(34000, 38000),
        ))

    for month, day, merchant, cents, payer in (
        (3, 14, 'Oak & Loom', 23700, 1),
        (4, 17, 'Northbound Rail', 6270, 1),
        (5, 19, 'Northbound Rail', 11780, 2),
        (5, 21, 'Seabird Guesthouse', 38900, 2),
        (7, 15, 'Fieldwork Studio', 8250, 1),
        (8, 8, 'Seabird Guesthouse', 26450, 1),
        (8, 10, 'Northbound Rail', 7850, 2),
        (9, 12, 'Oak & Loom', 14900, 1),
        (9, 18, 'Northbound Rail', 8740, 1),
        (9, 27, 'Saffron Kitchen', 6240, 2),
        (9, 27, 'Little Ember Café', 1270, 1),
    ):
        spend(month, day, merchant, cents, payer, mode='percent' if payer == 1 else 'equal')

    for day, name, ingredients in (
        (17, 'Tomato & chickpea toast', [('Sourdough', 1, 'pcs'), ('Cherry tomatoes', 250, 'g'), ('Chickpeas', 1, 'pcs')]),
        (21, 'Salmon rice bowls', [('Salmon fillets', 450, 'g'), ('Basmati rice', 180, 'g'), ('Baby spinach', 100, 'g')]),
        (24, 'Apple & yogurt bowls', [('Blush apples', 350, 'g'), ('Greek yogurt', 300, 'g')]),
    ):
        svc.save_food(db, m.Meal, s.MealInput(
            name=name, date=date(AS_OF.year, AS_OF.month, day),
            ingredients=[s.MealIngredientInput(name=item, quantity=qty, unit=unit)
                         for item, qty, unit in ingredients],
        ))


command.upgrade(Config(str(ROOT / 'backend/alembic.ini')), 'head')
with SessionLocal() as db:
    populate(db)
service = FinancesService(0)
try:
    print(f'{service.url} {AS_OF.isoformat()}', flush=True)
    threading.Event().wait()
finally:
    service.close()
