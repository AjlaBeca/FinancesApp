from datetime import date
from decimal import Decimal
import pytest
from app import schemas as s, services as svc, models as m

@pytest.mark.parametrize('total,mode,value,expected',[(1000,'equal',50,(500,500)),(1001,'equal',50,(501,500)),(6000,'ajla',50,(6000,0)),(6000,'faris',50,(0,6000)),(1000,'percent','33.33',(333,667)),(4000,'fixed',25,(2500,1500))])
def test_splits(total,mode,value,expected):
    assert svc.split_amount(total,s.Split(mode=mode,ajla=value)) == expected

def payload(**kwargs):
    return {'date':'2026-10-05','merchant_id':1,'category_id':2,'total_cents':1001,'payer_id':1,**kwargs}

def test_transaction_lifecycle_and_settlement(client):
    created = client.post('/api/transactions',json=payload()).json()
    id = created['id']
    assert sum(a['amount_cents'] for a in created['allocations']) == 1001
    assert client.get('/api/settlements').json()['balance']['ajla_cents'] == 500
    assert client.post('/api/settlements',json={'date':'2026-10-05','from_user_id':2,'to_user_id':1,'amount_cents':500}).status_code == 201
    assert client.get('/api/settlements').json()['balance']['amount_cents'] == 0
    assert client.put(f'/api/transactions/{id}',json=payload(total_cents=2000,category_id=3)).status_code == 200
    assert client.get('/api/settlements').json()['balance']['ajla_cents'] == 500
    assert client.get(f'/api/transactions/{id}').json()['category_id'] == 3
    client.patch(f'/api/transactions/{id}/archive')
    assert client.get('/api/transactions').json() == []
    assert client.get('/api/settlements').json()['balance']['ajla_cents'] == -500
    client.patch(f'/api/transactions/{id}/archive?archived=false')
    assert len(client.get('/api/transactions').json()) == 1
    assert client.delete(f'/api/transactions/{id}').status_code == 400
    assert client.delete(f'/api/transactions/{id}?confirm=true').status_code == 200
    assert client.get(f'/api/transactions/{id}').status_code == 404

def test_invalid_money_and_items(client):
    for data in [payload(total_cents=1.5),payload(total_cents=-1),payload(split={'mode':'percent','ajla':101}),payload(split={'mode':'fixed','ajla':'10.011'}),payload(items=[{'name':'Eggs','quantity':2,'unit':'pcs','total_cents':99}])]:
        assert client.post('/api/transactions',json=data).status_code == 422

def test_category_cycle_and_merchant(client):
    assert client.put('/api/categories/1',json={'name':'Food','parent_id':2}).status_code == 422
    assert client.post('/api/merchants',json={'name':'New store'}).status_code == 201
    client.post('/api/transactions',json=payload())
    assert client.get('/api/merchants').json()[0]['suggested_category_id'] == 2
