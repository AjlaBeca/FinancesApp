import json
from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from app import models as m, services as svc, backups
from app.seed import foundation
from test_core import payload
from test_receipts import item


def purchase(client):
    response = client.post('/api/transactions', json=payload(items=[
        item('Eggs',300,quantity='10'), item('Bread rolls',200,quantity='4'),
        item('Milk',200),item('Sponge',400,10),item('Chicken',1000),item('Other',600)]))
    assert response.status_code == 201, response.text
    return response.json()


def used(row, quantity=None, unit=None):
    return dict(purchase_item_id=row['id'],name=row['name'],quantity=quantity or row['quantity'],unit=unit or row['unit'])


def meal(tx, ingredients):
    return dict(name='Breakfast', date='2026-10-06', transaction_id=tx['id'],ingredients=ingredients)


@pytest.mark.parametrize('selection,expected', [([(0,None)],300), ([(0,None),(1,None)],500), ([(0,'2')],60)])
def test_selected_items_only_and_purchase_unchanged(client, selection, expected):
    tx = purchase(client)
    tx = client.get(f"/api/transactions/{tx['id']}").json()
    response = client.post('/api/meals', json=meal(tx,[used(tx['items'][index],qty) for index,qty in selection]))
    assert response.status_code == 201, response.text
    result = response.json()
    assert result['cost_cents'] == expected
    assert sum(i['cost_cents'] for i in result['ingredients']) == expected
    assert result['ajla_cost_cents'] + result['faris_cost_cents'] == expected
    assert client.get(f"/api/transactions/{tx['id']}").json() == tx
    assert client.get('/api/settlements').json()['balance']['amount_cents'] == 1350


def test_specific_receipt_wins_over_other_prices_and_manual_total(client):
    tx = purchase(client)
    client.post('/api/transactions',json=payload(items=[item('Eggs',9999,quantity='10')]))
    response = client.post('/api/meals',json={**meal(tx,[used(tx['items'][0],'2')]),'manual_cost_cents':2700})
    assert response.json()['cost_cents'] == 60
    legacy = used(tx['items'][0],'2'); legacy.pop('purchase_item_id')
    response = client.post('/api/meals',json=meal(tx,[legacy]))
    assert response.json()['cost_cents'] == 60
    assert response.json()['ingredients'][0]['purchase_item_id'] == tx['items'][0]['id']


def test_incompatible_unit_uses_full_price_and_units_convert(client):
    tx = purchase(client)
    assert client.post('/api/meals',json=meal(tx,[used(tx['items'][0],'2','g')])).json()['cost_cents'] == 300
    weight = client.post('/api/transactions',json=payload(items=[{**item('Chicken',1000),'unit':'kg'}])).json()
    assert client.post('/api/meals',json=meal(weight,[used(weight['items'][0],'250','g')])).json()['cost_cents'] == 250


def test_edit_purchase_keeps_item_reference_and_meal_recalculates(client):
    tx = purchase(client)
    created = client.post('/api/meals',json=meal(tx,[used(tx['items'][0],'2')])).json()
    items = [{k:v for k,v in i.items() if k != 'transaction_id'} for i in tx['items']]
    items[0]['total_cents'] = 400
    response = client.put(f"/api/transactions/{tx['id']}",json=payload(items=items))
    assert response.status_code == 200, response.text
    assert response.json()['items'][0]['id'] == tx['items'][0]['id']
    assert client.get('/api/meals').json()[0]['cost_cents'] == 80
    changed = client.put(f"/api/meals/{created['id']}",json=meal(tx,[used(tx['items'][1],'2')])).json()
    assert changed['cost_cents'] == 100
    assert client.get(f"/api/transactions/{tx['id']}").json()['total_cents'] == 2800


def test_invalid_selection_is_rejected(client):
    tx, other = purchase(client), purchase(client)
    for ingredients in [[],[used(tx['items'][0],'11')],[used(other['items'][0])],[used(tx['items'][0]),used(tx['items'][0])]]:
        assert client.post('/api/meals',json=meal(tx,ingredients)).status_code == 422


def test_backup_and_deleted_item_preserve_saved_cost(client,db):
    tx = purchase(client)
    client.post('/api/meals',json=meal(tx,[used(tx['items'][0],'2')]))
    backup = client.get('/api/export/json').json()
    assert backup['version'] == 9
    backups.restore(db,json.dumps(backup).encode())
    assert client.get('/api/meals').json()[0]['cost_cents'] == 60
    client.delete(f"/api/transactions/{tx['id']}?confirm=true")
    assert client.get('/api/meals').json()[0]['cost_cents'] == 60


def test_legacy_meal_migration(tmp_path):
    engine = create_engine(f'sqlite:///{tmp_path / "legacy.db"}')
    config = Config(str(Path(__file__).resolve().parents[1]/'alembic.ini'))
    with engine.connect() as conn:
        config.attributes['connection'] = conn
        command.upgrade(config,'0005')
    with Session(engine,expire_on_commit=False) as db:
        foundation(db)
        db.execute(text("INSERT INTO transactions (id,household_id,date,merchant_id,total_cents,payer_id,archived,created_at,updated_at) VALUES (1,1,'2026-10-05',1,700,1,0,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"))
        db.execute(text("INSERT INTO transaction_items (transaction_id,name,product_key,quantity,unit,total_cents,category_id) VALUES (1,'Eggs','eggs',10,'pcs',300,2),(1,'Soap','soap',1,'pcs',400,10)"))
        db.execute(text("INSERT INTO allocations (transaction_id,user_id,amount_cents) VALUES (1,1,350),(1,2,350)"))
        for id in [1,2]:
            db.execute(text("INSERT INTO meals (id,date,name,meal_type,servings,ajla_servings,source,transaction_id,archived) VALUES (:id,'2026-10-06','Legacy','Breakfast',2,1,'home-cooked',1,0)"),dict(id=id))
        db.execute(text("INSERT INTO meal_ingredients (meal_id,name,product_key,quantity,unit,fallback_cents) VALUES (1,'Eggs','eggs',2,'pcs',0)"))
        db.commit()
    with engine.connect() as conn:
        config.attributes['connection'] = conn
        command.upgrade(config,'head')
        assert not conn.execute(text('PRAGMA foreign_key_check')).all()
    with Session(engine) as db:
        assert svc.food_dict(db,db.get(m.Meal,1))['cost_cents'] == 60
        assert svc.food_dict(db,db.get(m.Meal,2))['cost_cents'] == 700
        assert db.get(m.Transaction,1).total_cents == 700
    engine.dispose()
