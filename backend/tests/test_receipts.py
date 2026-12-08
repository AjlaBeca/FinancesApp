import json
from pathlib import Path
from alembic import command
from alembic.config import Config
from fastapi.encoders import jsonable_encoder
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from app import backups, models as m, services as svc
from test_core import payload


def item(name, price, category=2, quantity='1'):
    return dict(name=name, quantity=quantity, unit='pcs', total_cents=price, category_id=category)


def receipt(**changes):
    return payload(category_id=None, items=[item('Milk',200), item('Eggs',400),
        item('Chicken',800), item('Sponge',200,10), item('Dish soap',300,10)], **changes)


def stats(client, category=None):
    return client.get('/api/analytics/summary', params=dict(start='2026-10-01',end='2026-10-31',
        **({'category_id':category} if category else {}))).json()


def test_mixed_receipt_is_counted_once_everywhere(client):
    response = client.post('/api/transactions', json=receipt(notes='Weekly shop'))
    assert response.status_code == 201, response.text
    tx = response.json()
    assert tx['category_id'] is None and tx['total_cents'] == 1900
    assert {b['category_id']:b['total_cents'] for b in tx['category_breakdown']} == {2:1400,10:500}
    report = stats(client)
    assert report['total_cents'] == report['mean_cents'] == report['merchants'][0]['total_cents'] == 1900
    assert report['count'] == report['merchants'][0]['count'] == 1
    for key in ['categories','subcategories','daily','weekly','monthly','weekdays']:
        assert sum(r['total_cents'] for r in report[key]) == 1900
    assert report['food']['groceries_cents'] == 1400
    assert sum(p['allocated_cents'] for p in report['people']) == 1900
    for category, expected in [(1,1400),(2,1400),(7,500),(10,500)]:
        filtered = stats(client,category)
        assert filtered['total_cents'] == expected and filtered['count'] == 1
        assert sum(p['allocated_cents'] for p in filtered['people']) == expected
        rows = client.get('/api/transactions',params={'category_id':category}).json()
        assert len(rows) == 1 and rows[0]['matching_total_cents'] == expected
        assert rows[0]['total_cents'] == 1900
    assert client.get('/api/export/csv').status_code == 200
    assert client.get('/api/settlements').json()['balance']['amount_cents'] == 950


def test_quick_entry_and_category_required_only_without_items(client):
    quick = client.post('/api/transactions',json=payload(total_cents=2450)).json()
    assert quick['category_id'] == 2 and quick['items'] == []
    assert stats(client)['total_cents'] == stats(client,2)['total_cents'] == 2450
    assert client.post('/api/transactions',json=payload(category_id=None)).status_code == 422
    data = receipt(); data.pop('total_cents'); data.pop('category_id')
    assert client.post('/api/transactions',json=data).json()['total_cents'] == 1900


def test_discount_reconciles_categories_shares_and_backups(client, db):
    response = client.post('/api/transactions', json=receipt(discount_cents=345))
    assert response.status_code == 201, response.text
    tx = response.json()
    assert tx['total_cents'] == 1555 and tx['discount_cents'] == 345
    assert sum(i['total_cents'] for i in tx['items']) == 1900
    assert sum(a['amount_cents'] for a in tx['allocations']) == 1555
    assert stats(client)['total_cents'] == 1555
    for category, expected in [(2, 1146), (10, 409)]:
        report = stats(client, category)
        assert report['total_cents'] == expected
        assert sum(person['allocated_cents'] for person in report['people']) == expected
    for discount in (-1, 1900, 1901):
        assert client.post('/api/transactions', json=receipt(discount_cents=discount)).status_code == 422

    backup = jsonable_encoder(backups.export_data(db))
    backups.restore(db, json.dumps(backup).encode())
    url = f"/api/transactions/{tx['id']}"
    assert client.get(url).json()['discount_cents'] == 345
    assert client.put(url, json=receipt(discount_cents=0)).json()['total_cents'] == 1900


def test_edit_category_price_quantity_add_remove_and_convert(client):
    data = receipt()
    tx = client.post('/api/transactions',json=data).json()
    url = f"/api/transactions/{tx['id']}"
    data['items'][0].update(category_id=10,quantity='2',total_cents=300,notes='Two cartons')
    edited = client.put(url,json=data).json()
    assert edited['total_cents'] == 2000 and edited['items'][0]['notes'] == 'Two cartons'
    assert stats(client,2)['total_cents'] == 1200 and stats(client,10)['total_cents'] == 800
    data['items'].append(item('Extra sponge',100,10))
    assert client.put(url,json=data).json()['total_cents'] == 2100
    data['items'].pop(0)
    assert client.put(url,json=data).json()['total_cents'] == 1800
    assert stats(client)['total_cents'] == 1800
    assert client.put(url,json=payload(total_cents=1800,category_id=10)).json()['items'] == []
    assert stats(client,2)['total_cents'] == 0 and stats(client,10)['total_cents'] == 1800


def test_filtered_odd_cent_allocations_reconcile(client):
    client.post('/api/transactions',json=payload(items=[item('A',1),item('B',2,10)]))
    all_people = stats(client)['people']
    groups = [stats(client,c)['people'] for c in [2,10]]
    for index,p in enumerate(all_people):
        assert sum(group[index]['allocated_cents'] for group in groups) == p['allocated_cents']


def test_receipt_backups_upgrade_and_reject_bad_totals(client,db):
    tx = client.post('/api/transactions',json=receipt()).json()
    exported = jsonable_encoder(backups.export_data(db))
    backups.restore(db,json.dumps(exported).encode())
    assert svc.transaction_dict(db,db.get(m.Transaction,tx['id']))['total_cents'] == 1900
    legacy = json.loads(json.dumps(exported)); legacy['version'] = 3
    for t in legacy['tables']['transactions']: t.pop('notes'); t['category_id'] = 2
    for i in legacy['tables']['transaction_items']:
        i.pop('notes')
        if i['category_id'] == 2: i['category_id'] = None
    backups.restore(db,json.dumps(legacy).encode())
    assert svc.category_amounts(db.get(m.Transaction,tx['id'])) == {2:1400,10:500}
    exported['tables']['transaction_items'][0]['total_cents'] += 1
    import pytest
    from fastapi import HTTPException
    with pytest.raises(HTTPException): backups.restore(db,json.dumps(exported).encode())
    assert svc.category_amounts(db.get(m.Transaction,tx['id'])) == {2:1400,10:500}


def test_populated_migration_preserves_item_overrides(tmp_path):
    engine = create_engine(f'sqlite:///{tmp_path / "old.db"}')
    config = Config(str(Path(__file__).resolve().parents[1]/'alembic.ini'))
    with engine.connect() as conn:
        config.attributes['connection'] = conn
        command.upgrade(config,'0003')
        statements = [
            "INSERT INTO households VALUES (1,'Home',0)",
            "INSERT INTO users VALUES (1,1,'Ajla'),(2,1,'Faris')",
            "INSERT INTO categories (id,name,color,active,icon) VALUES (1,'Food','#10b981',1,'tag'),(2,'Home','#10b981',1,'tag')",
            "INSERT INTO merchants (id,name,active) VALUES (1,'Hofer',1)",
            "INSERT INTO transactions (id,household_id,date,merchant_id,category_id,total_cents,payer_id,archived,created_at,updated_at) VALUES (1,1,'2026-10-05',1,1,1900,1,0,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP),(2,1,'2026-10-05',1,1,100,1,0,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)",
            "INSERT INTO transaction_items (transaction_id,name,product_key,quantity,unit,total_cents,category_id) VALUES (1,'Milk','milk',1,'pcs',1400,NULL),(1,'Soap','soap',1,'pcs',500,2)",
            "INSERT INTO allocations (transaction_id,user_id,amount_cents) VALUES (1,1,950),(1,2,950),(2,1,50),(2,2,50)"]
        for sql in statements: conn.execute(text(sql))
        conn.commit()
        command.upgrade(config,'head')
        assert not conn.execute(text('PRAGMA foreign_key_check')).all()
    with Session(engine) as db:
        detailed, quick = db.get(m.Transaction,1), db.get(m.Transaction,2)
        assert detailed.category_id is None and svc.category_amounts(detailed) == {1:1400,2:500}
        assert quick.category_id == 1 and quick.total_cents == 100
        assert detailed.exclude_from_averages is False and quick.exclude_from_averages is False
        assert detailed.discount_cents == quick.discount_cents == 0
        assert sum(a.amount_cents for a in detailed.allocations) == 1900
    engine.dispose()
