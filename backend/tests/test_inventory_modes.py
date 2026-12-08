import json
from decimal import Decimal
from app import backups
from test_core import payload
from test_receipts import item


def buy(client, quantity='1'):
    return client.post('/api/transactions',json=payload(items=[item('Coffee',500,quantity=quantity)])).json()


def control(client, mode, action=None):
    response = client.post('/api/inventory/tracking',json={'product_key':'coffee','unit':'pcs','mode':mode,'action':action})
    assert response.status_code == 200, response.text
    return response.json()


def test_finish_restock_undo_and_purchase_unchanged(client):
    tx = buy(client,'2')
    before = client.get(f"/api/transactions/{tx['id']}").json()
    control(client,'until_finished')
    finished = control(client,'until_finished','finish')
    assert Decimal(finished['quantity']) == 0
    assert finished['finished_at'] is not None
    buy(client)
    assert Decimal(client.get('/api/inventory').json()[0]['quantity']) == 1
    restored = control(client,'until_finished','undo')
    assert Decimal(restored['quantity']) == 3 and restored['finished_at'] is None
    assert client.get(f"/api/transactions/{tx['id']}").json() == before
    assert client.get('/api/settlements').json()['balance']['amount_cents'] == 500


def test_unmeasured_product_does_not_decrement_from_meals(client):
    buy(client,'10')
    control(client,'until_finished')
    client.post('/api/meals',json={'name':'Coffee break','date':'2026-10-06','ingredients':[{'name':'Coffee','quantity':'2','unit':'pcs'}]})
    assert Decimal(client.get('/api/inventory').json()[0]['quantity']) == 10
    assert client.get('/api/meals').json()[0]['cost_cents'] == 100
    measured = control(client,'quantity')
    assert Decimal(measured['quantity']) == 8


def test_stopped_product_stays_stopped_after_new_purchase(client):
    buy(client)
    control(client,'stopped')
    buy(client)
    rows = client.get('/api/inventory').json()
    assert len(rows) == 1 and rows[0]['tracking_mode'] == 'stopped'
    restored = control(client,'quantity')
    assert Decimal(restored['quantity']) == 2
    assert len(client.get('/api/transactions').json()) == 2


def test_modes_backup_roundtrip(client,db):
    buy(client)
    control(client,'until_finished','finish')
    data = client.get('/api/export/json').json()
    assert data['version'] == 9
    backups.restore(db,json.dumps(data).encode())
    stock = client.get('/api/inventory').json()[0]
    assert stock['tracking_mode'] == 'until_finished'
    assert stock['automatic'] is True and Decimal(stock['quantity']) == 0
    data['version'] = 6
    data['tables'].pop('personal_expenses')
    for row in data['tables']['inventory_items']:
        for field in ['tracking_mode','finished_at','auto_sync']: row.pop(field)
    backups.restore(db,json.dumps(data).encode())
    stock = client.get('/api/inventory').json()[0]
    assert stock['tracking_mode'] == 'quantity' and stock['finished_at'] is None


def test_finish_rejected_for_quantity_mode(client):
    buy(client)
    response = client.post('/api/inventory/tracking',json={'product_key':'coffee','unit':'pcs','mode':'quantity','action':'finish'})
    assert response.status_code == 422
