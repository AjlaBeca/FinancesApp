import csv
import io
import json
from datetime import date
from decimal import Decimal
from app import services as svc, backups, models as m
from test_core import payload
from test_receipts import item


def summary(client, **filters):
    return client.get('/api/analytics/summary', params={'start':'2025-10-01','end':'2025-10-31',**filters}).json()


def test_actual_1400_typical_800(client):
    for day in ['2025-10-01','2025-10-02']:
        client.post('/api/transactions',json=payload(date=day,total_cents=40000))
    tuition = client.post('/api/transactions',json=payload(date='2025-10-03',total_cents=60000,exclude_from_averages=True)).json()
    assert tuition['exclude_from_averages'] is True
    report = summary(client)
    assert report['total_cents'] == 140000
    assert report['typical_total_cents'] == report['monthly_average_cents'] == 80000
    assert report['excluded_total_cents'] == 60000
    assert report['count'] == 3 and report['typical_count'] == 2
    assert report['daily_average_cents'] == svc.cents(Decimal(80000)/31)
    assert report['projected_cents'] == 80000
    assert report['mean_cents'] == report['median_cents'] == 40000
    assert report['stddev_cents'] == 0 and report['max_cents'] == 60000
    assert report['daily'][2]['total_cents'] == 60000
    assert report['daily'][2]['typical_cents'] == 0
    assert report['daily'][2]['rolling_average_cents'] == svc.cents(Decimal(80000)/3)
    for key in ['categories','subcategories','monthly','weekly','weekdays']:
        assert sum(x['total_cents'] for x in report[key]) == 140000
    for key in ['daily','weekly','monthly']:
        assert sum(x['typical_cents'] for x in report[key]) == 80000
    assert sum(p['allocated_cents'] for p in report['people']) == 140000
    assert client.get('/api/settlements').json()['balance']['amount_cents'] == 70000
    assert len(client.get('/api/transactions').json()) == 3
    assert report['merchants'][0]['count'] == 3
    assert report['merchants'][0]['average_cents'] == 40000
    assert report['food']['spending_cents'] == 140000
    assert report['food']['daily_cents'] == svc.cents(Decimal(80000)/31)
    friday = next(d for d in report['weekdays'] if d['weekday']=='Friday')
    assert friday['total_cents'] == 60000 and friday['average_cents'] == 0


def test_toggle_mixed_receipt_and_filter(client):
    data = payload(date='2025-10-03',items=[item('Food',1400),item('Soap',500,10)],exclude_from_averages=True)
    tx = client.post('/api/transactions',json=data).json()
    for category, amount in [(2,1400),(10,500)]:
        result = summary(client,category_id=category)
        assert result['total_cents'] == result['excluded_total_cents'] == amount
        assert result['typical_total_cents'] == result['daily_average_cents'] == result['projected_cents'] == 0
        assert result['mean_cents'] == result['stddev_cents'] == result['monthly_average_cents'] == 0
        assert result['merchants'][0]['average_cents'] == 0
    data['exclude_from_averages'] = False
    assert client.put(f"/api/transactions/{tx['id']}",json=data).status_code == 200
    assert summary(client)['typical_total_cents'] == 1900
    assert summary(client)['total_cents'] == 1900
    client.patch(f"/api/transactions/{tx['id']}/archive")
    assert summary(client)['total_cents'] == summary(client)['typical_total_cents'] == 0


def test_monthly_average_includes_zero_spending_months_and_preserves_actual_comparison(client):
    client.post('/api/transactions',json=payload(date='2025-09-01',total_cents=90000,exclude_from_averages=True))
    client.post('/api/transactions',json=payload(date='2025-10-01',total_cents=30000))
    assert summary(client)['previous_cents'] == 90000
    assert summary(client)['change_percent'] == -66.7
    result = summary(client,start='2025-10-01',end='2025-12-31')
    assert result['monthly_average_cents'] == 10000
    assert len(result['monthly']) == 3


def test_flag_export_restore_and_old_backups(client,db):
    tx = client.post('/api/transactions',json=payload(exclude_from_averages=True)).json()
    data = client.get('/api/export/json').json()
    assert data['version'] == 9
    backups.restore(db,json.dumps(data).encode())
    assert db.get(m.Transaction,tx['id']).exclude_from_averages is True
    exported = list(csv.DictReader(io.StringIO(client.get('/api/export/csv').text)))
    assert exported[0]['exclude_from_averages'] == 'True'
    data['version'] = 4
    data['tables'].pop('personal_expenses')
    for row in data['tables']['transactions']: row.pop('exclude_from_averages')
    backups.restore(db,json.dumps(data).encode())
    assert db.get(m.Transaction,tx['id']).exclude_from_averages is False


def test_default_included_and_current_projection(client):
    today = date.today()
    first = client.post('/api/transactions',json=payload(date=today.isoformat(),total_cents=10000)).json()
    assert first['exclude_from_averages'] is False
    before = summary(client,start=today.replace(day=1).isoformat(),end=today.isoformat())
    client.post('/api/transactions',json=payload(date=today.isoformat(),total_cents=60000,exclude_from_averages=True))
    after = summary(client,start=today.replace(day=1).isoformat(),end=today.isoformat())
    for key in ['daily_average_cents','monthly_average_cents','projected_cents','mean_cents','median_cents','stddev_cents']:
        assert before[key] == after[key]
    assert after['total_cents'] == before['total_cents'] + 60000
