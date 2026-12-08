import json

from test_core import payload


def test_personal_totals_use_allocations_and_keep_expenses_separate(client):
    month = '/api/personal-totals?month=2026-10-01'
    analytics = '/api/analytics/summary?start=2026-10-01&end=2026-10-31'
    shared = client.post('/api/transactions', json=payload(exclude_from_averages=True)).json()
    client.post('/api/transactions', json=payload(date='2026-10-31', total_cents=700,
                                                  split={'mode': 'faris'}))
    client.post('/api/transactions', json=payload(date='2026-10-01', archived=True))
    client.post('/api/transactions', json=payload(date='2026-11-01'))
    client.post('/api/transactions', json=payload(date='2026-09-01'))
    before = {path: client.get(path).json() for path in (analytics, '/api/transactions', '/api/settlements')}

    expense = {'user_id': 1, 'name': 'Rent', 'date': '2026-10-01', 'amount_cents': 60000}
    response = client.post('/api/personal-expenses', json=expense)
    assert response.status_code == 201
    entry = response.json()
    assert client.post('/api/personal-expenses', json={**expense, 'amount_cents': 0}).status_code == 422
    ajla, faris = client.get(month).json()['people']
    shares = {row['user_id']: row['amount_cents'] for row in shared['allocations']}
    assert ajla['entries'] == [entry]
    assert ajla['app_cents'] == shares[1]
    assert ajla['extra_cents'] == 60000
    assert ajla['total_cents'] == shares[1] + 60000
    assert faris['entries'] == []
    assert faris['total_cents'] == shares[2] + 700
    assert ajla['monthly'] == [{'date': '2026-10', 'total_cents': ajla['total_cents']}]
    september = client.get('/api/personal-totals?month=2026-09-01').json()['people'][0]
    assert september['total_cents'] > 0
    assert september['monthly'] == []
    assert faris['monthly'][-1] == {'date': '2026-10', 'total_cents': faris['total_cents']}
    assert {path: client.get(path).json() for path in before} == before

    url = f"/api/personal-expenses/{entry['id']}"
    assert client.put(url, json={**expense, 'date': '2026-11-03', 'amount_cents': 65000}).status_code == 200
    assert client.get(month).json()['people'][0]['extra_cents'] == 0
    next_month = '/api/personal-totals?month=2026-11-01'
    november = client.get(next_month).json()['people'][0]
    assert november['extra_cents'] == 65000
    assert november['monthly'][-2:] == [
        {'date': '2026-10', 'total_cents': shares[1]},
        {'date': '2026-11', 'total_cents': november['total_cents']},
    ]
    january = client.get('/api/personal-totals?month=2027-01-01').json()['people'][0]
    assert january['monthly'] == november['monthly']
    backup = client.get('/api/export/json').json()
    assert client.delete(url).status_code == 400
    assert client.delete(url + '?confirm=true').status_code == 200
    assert client.get(next_month).json()['people'][0]['extra_cents'] == 0
    assert client.post('/api/restore?confirm=true', files={'file': ('backup.json', json.dumps(backup))}).status_code == 200
    assert client.get(next_month).json()['people'][0]['extra_cents'] == 65000
