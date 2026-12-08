from decimal import Decimal
from test_core import payload
from test_receipts import item


def test_existing_groceries_sync_without_duplicate_or_nonfood_rows(client):
    client.post('/api/transactions',json=payload(items=[item('Eggs',300,quantity='10'),item('Sponge',200,10),item('Lunch out',900,3)],exclude_from_averages=True))
    client.post('/api/transactions',json=payload(items=[item('Eggs',300,quantity='6')]))
    inventory = client.get('/api/inventory').json()
    assert len(inventory) == 1 and inventory[0]['name'] == 'Eggs'
    assert inventory[0]['automatic'] is True
    assert Decimal(inventory[0]['quantity']) == 16
    assert client.get('/api/inventory').json() == inventory


def test_purchase_and_meal_changes_update_stock(client):
    tx = client.post('/api/transactions',json=payload(items=[item('Eggs',300,quantity='10')])).json()
    meal = client.post('/api/meals',json={'name':'Breakfast','date':'2026-10-06','ingredients':[{'name':'Eggs','quantity':'2','unit':'pcs','purchase_item_id':tx['items'][0]['id']}]}).json()
    assert Decimal(client.get('/api/inventory').json()[0]['quantity']) == 8
    client.patch(f"/api/meals/{meal['id']}/archive")
    assert Decimal(client.get('/api/inventory').json()[0]['quantity']) == 10
    client.put(f"/api/transactions/{tx['id']}",json=payload(items=[item('Eggs',400,quantity='12')]))
    assert Decimal(client.get('/api/inventory').json()[0]['quantity']) == 12
    client.patch(f"/api/transactions/{tx['id']}/archive")
    assert client.get('/api/inventory').json() == []
    client.patch(f"/api/transactions/{tx['id']}/archive?archived=false")
    assert Decimal(client.get('/api/inventory').json()[0]['quantity']) == 12
    client.put(f"/api/transactions/{tx['id']}",json=payload(items=[item('Eggs',400,category=10,quantity='12')]))
    assert client.get('/api/inventory').json() == []


def test_compatible_units_combine_and_incompatible_units_stay_separate(client):
    for qty, unit in [('500','g'),('1','kg'),('2','pack')]:
        client.post('/api/transactions',json=payload(items=[{**item('Rice',200,quantity=qty),'unit':unit}]))
    stock = {i['unit']:Decimal(i['quantity']) for i in client.get('/api/inventory').json()}
    assert stock == {'kg':Decimal('1.5'),'pack':Decimal(2)}


def test_manual_inventory_settings_and_archive_are_respected(client):
    client.post('/api/transactions',json=payload(items=[item('Eggs',300,quantity='10')]))
    tracked = client.post('/api/inventory',json={'name':'Eggs','unit':'pcs','opening_quantity':'3','start_date':'2026-10-01'}).json()
    stock = client.get('/api/inventory').json()
    assert len(stock) == 1 and stock[0]['automatic'] is False
    assert Decimal(stock[0]['quantity']) == 13
    client.patch(f"/api/inventory/{tracked['id']}/archive")
    stock = client.get('/api/inventory').json()
    assert len(stock) == 1 and stock[0]['archived'] is True


def test_descendant_grocery_classification_and_quick_receipts(client):
    category = client.post('/api/categories',json={'name':'Vegetables','parent_id':2}).json()
    client.put('/api/categories/2',json={'name':'Our pantry','parent_id':1,'food_group':'groceries'})
    client.post('/api/transactions',json=payload(total_cents=2450))
    assert client.get('/api/inventory').json() == []
    client.post('/api/transactions',json=payload(items=[item('Carrots',100,category['id'])]))
    assert client.get('/api/inventory').json()[0]['name'] == 'Carrots'
