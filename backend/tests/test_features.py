import json
from decimal import Decimal
from test_core import payload

def test_food_prices_inventory_recalculation(client):
    ingredients = [{'name':'Chicken','quantity':'300','unit':'g'}]
    purchase = client.post('/api/transactions',json=payload(total_cents=1000,items=[{'category_id':2,'name':'Chicken','quantity':'1','unit':'kg','total_cents':1000}])).json()
    recipe = client.post('/api/recipes',json={'name':'Chicken bowl','servings':2,'ingredients':ingredients}).json()
    assert recipe['cost_cents'] == 300
    assert recipe['per_serving_cents'] == 150
    meal = client.post('/api/meals',json={'name':'Dinner','date':'2026-10-06','servings':2,'ajla_servings':1,'ingredients':ingredients}).json()
    assert meal['cost_cents'] == 300 and meal['ajla_cost_cents'] == meal['faris_cost_cents'] == 150
    assert len(client.get('/api/transactions').json()) == 1
    assert client.get('/api/inventory').json()[0]['automatic'] is True
    assert Decimal(client.get('/api/inventory').json()[0]['quantity']) == Decimal('.7')
    client.post('/api/inventory',json={'name':'Chicken','opening_quantity':0,'unit':'kg','start_date':'2026-10-01'})
    assert Decimal(client.get('/api/inventory').json()[0]['quantity']) == Decimal('.7')
    client.put(f"/api/transactions/{purchase['id']}",json=payload(total_cents=1200,items=[{'category_id':2,'name':'Chicken','quantity':'1','unit':'kg','total_cents':1200}]))
    assert client.get('/api/meals').json()[0]['cost_cents'] == 360
    assert client.get('/api/recipes').json()[0]['cost_cents'] == 360
    client.patch(f"/api/meals/{meal['id']}/archive")
    assert Decimal(client.get('/api/inventory').json()[0]['quantity']) == 1
    client.patch(f"/api/transactions/{purchase['id']}/archive")
    assert Decimal(client.get('/api/inventory').json()[0]['quantity']) == 0

def test_linked_restaurant_and_recipe_independence(client):
    purchase = client.post('/api/transactions',json=payload(total_cents=3500)).json()
    meal = client.post('/api/meals',json={'name':'Dinner out','date':'2026-10-05','source':'restaurant','transaction_id':purchase['id']}).json()
    assert meal['cost_cents'] == 3500 and meal['ajla_cost_cents'] == 1750
    client.put(f"/api/transactions/{purchase['id']}",json=payload(total_cents=4000))
    assert client.get('/api/meals').json()[0]['cost_cents'] == 4000
    assert len(client.get('/api/transactions').json()) == 1

def test_analytics_totals_and_filters(client):
    client.post('/api/transactions',json=payload(total_cents=1000))
    client.post('/api/transactions',json=payload(date='2026-10-06',total_cents=3000,payer_id=2,merchant_id=2))
    result = client.get('/api/analytics/summary?start=2026-10-01&end=2026-10-31').json()
    assert result['total_cents'] == 4000 and result['count'] == 2
    assert result['categories'][0]['total_cents'] == 4000
    assert result['merchants'][0]['total_cents'] == 3000
    assert result['daily'][4]['total_cents'] == 1000
    assert result['monthly'][0]['total_cents'] == 4000
    assert result['weekdays'][0]['total_cents'] == 1000
    assert result['people'][0]['paid_cents'] == 1000 and result['people'][0]['allocated_cents'] == 2000
    assert result['median_cents'] == 2000 and result['stddev_cents'] == 1000
    assert client.get('/api/analytics/summary?start=2026-10-01&end=2026-10-31&payer_id=1').json()['total_cents'] == 1000
    assert client.get('/api/transactions?day_type=weekend').json() == []

def test_backup_roundtrip_and_atomic_rejection(client,db):
    client.post('/api/transactions',json=payload())
    backup = client.get('/api/export/json').json()
    client.post('/api/transactions',json=payload(total_cents=2000))
    assert client.post('/api/restore',files={'file':('backup.json',json.dumps(backup))}).status_code == 400
    response = client.post('/api/restore?confirm=true',files={'file':('backup.json',json.dumps(backup))})
    assert response.status_code == 200, response.text
    assert len(client.get('/api/transactions').json()) == 1
    backup['tables']['allocations'][0]['amount_cents'] = 999999
    assert client.post('/api/restore?confirm=true',files={'file':('bad.json',json.dumps(backup))}).status_code == 422
    assert client.get('/api/transactions').json()[0]['total_cents'] == 1001
    assert client.get('/api/settlements').json()['balance']['amount_cents'] == 500
    csv = client.get('/api/export/csv').text
    assert '10.01' in csv and 'Monday' in csv
