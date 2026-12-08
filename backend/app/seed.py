import random
from datetime import date, timedelta
from sqlalchemy import select
from . import models as m, schemas as s, services as svc
from .category_visuals import DEFAULT_ICONS

TREE = {
    'Food': ('#10b981', ['Groceries','Restaurants','Takeaway','Coffee','Snacks']),
    'Home': ('#f59e0b', ['Rent','Utilities','Household','Furniture']),
    'Transport': ('#3b82f6', ['Public transport','Taxi','Train','Flights']),
    'Personal': ('#ec4899', ['Clothing','Personal care','Health']),
    'Entertainment': ('#f97316', ['Games','Cinema','Activities']),
    'Travel': ('#06b6d4', ['Accommodation','Flights','Other']),
    'Education': ('#8b5cf6', ['University','Books','Courses']),
    'Other': ('#64748b', [])}

def foundation(db):
    if db.get(m.Household, 1): return
    db.add(m.Household(id=1, name='Ajla & Faris'))
    db.flush()
    db.add_all([m.User(id=1, name='Ajla'), m.User(id=2, name='Faris')])
    for name, (color, children) in TREE.items():
        parent = m.Category(name=name, color=color, icon=DEFAULT_ICONS.get(name,'tag'))
        db.add(parent)
        db.flush()
        groups = {'Groceries':'groceries', 'Restaurants':'eating-out', 'Takeaway':'eating-out', 'Coffee':'coffee-snacks', 'Snacks':'coffee-snacks'}
        db.add_all([m.Category(name=child, parent_id=parent.id, color=color, food_group=groups.get(child), icon=DEFAULT_ICONS.get(child,'tag')) for child in children])
    db.commit()
    categories = {c.name: c.id for c in svc.rows(db, m.Category)}
    for name, category in [('Hofer','Groceries'),('Billa','Groceries'),('Spar','Groceries'),('Lidl','Groceries'),('BIPA','Personal care'),('Müller','Personal care'),('Wiener Linien','Public transport'),('Café Jelinek','Coffee'),('NENI','Restaurants'),('Vapiano','Restaurants'),('Our apartment','Rent'),('IKEA','Household'),('Burg Kino','Cinema')]:
        db.add(m.Merchant(name=name, category_id=categories[category]))
    db.commit()

def demo(db):
    foundation(db)
    if db.scalar(select(m.Transaction.id).limit(1)): return
    db.get(m.Household,1).is_demo = True
    db.commit()
    rng = random.Random(72)
    today = date.today()
    merchants = svc.rows(db, m.Merchant)
    for ago in range(55, -1, -1):
        day = today - timedelta(days=ago)
        if rng.random() < .17: continue
        for _ in range(rng.choice([1,1,1,2,2,3])):
            merchant = rng.choice(merchants[:10] + [merchants[11], merchants[12]])
            amount = rng.randint(650, 5400) if merchant.id <= 6 else rng.randint(380, 3800)
            svc.save_transaction(db, s.TransactionInput(date=day, merchant_id=merchant.id, category_id=merchant.category_id,
                total_cents=amount, payer_id=rng.choice([1,2]), split=s.Split(mode=rng.choice(['equal','equal','equal','ajla','faris']))))
    hofer = merchants[0]
    for ago in (20, 10, 2):
        svc.save_transaction(db, s.TransactionInput(date=today-timedelta(days=ago), merchant_id=hofer.id, category_id=hofer.category_id,
            total_cents=1735, payer_id=1, items=[s.ItemInput(category_id=hofer.category_id,name='Chicken breast',quantity='650',unit='g',total_cents=782),
            s.ItemInput(category_id=hofer.category_id,name='Rice',quantity='1',unit='kg',total_cents=269),s.ItemInput(category_id=hofer.category_id,name='Milk',quantity='1',unit='L',total_cents=139),
            s.ItemInput(category_id=hofer.category_id,name='Eggs',quantity='10',unit='pcs',total_cents=249),s.ItemInput(category_id=hofer.category_id,name='Vegetables',quantity='500',unit='g',total_cents=296)]))
    apartment = merchants[10]
    first_of_month = today.replace(day=1)
    for day in (first_of_month, (first_of_month - timedelta(days=1)).replace(day=1)):
        svc.save_transaction(db, s.TransactionInput(date=day, merchant_id=apartment.id,
            category_id=apartment.category_id, total_cents=89000, payer_id=2))
    ingredients = [s.IngredientInput(name='Chicken breast',quantity=300,unit='g'),s.IngredientInput(name='Rice',quantity=200,unit='g'),s.IngredientInput(name='Vegetables',quantity=250,unit='g')]
    recipe = svc.save_food(db, m.Recipe, s.RecipeInput(name='Chicken & rice bowls', ingredients=ingredients))
    svc.save_food(db, m.Recipe, s.RecipeInput(name='Sunday eggs on toast',ingredients=[s.IngredientInput(name='Eggs',quantity=4,unit='pcs'),s.IngredientInput(name='Bread',quantity=4,unit='pcs',fallback_cents=110)]))
    svc.save_food(db, m.Recipe, s.RecipeInput(name='Creamy vegetable rice',ingredients=[s.IngredientInput(name='Rice',quantity=250,unit='g'),s.IngredientInput(name='Milk',quantity=150,unit='ml'),s.IngredientInput(name='Vegetables',quantity=300,unit='g')]))
    for ago in (9,7,5,3,1,0):
        svc.save_food(db, m.Meal, s.MealInput(name='Chicken & rice bowls', date=today-timedelta(days=ago), ingredients=[i.model_dump() for i in ingredients],recipe_id=recipe['id']))
    svc.save_simple(db, m.InventoryItem, s.InventoryInput(name='Rice',unit='kg',opening_quantity='0.5', start_date=today-timedelta(days=20)))
    svc.save_simple(db, m.InventoryItem, s.InventoryInput(name='Eggs',unit='pcs',opening_quantity=0,start_date=today-timedelta(days=10)))

if __name__ == '__main__':
    from .database import SessionLocal
    with SessionLocal() as db:
        demo(db)
    print('Fictional demo data created (existing spending was preserved).')
