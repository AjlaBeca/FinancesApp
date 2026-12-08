from test_core import payload


def shares(response):
    assert response.status_code in (200, 201), response.text
    return {a['user_id']: a['amount_cents'] for a in response.json()['allocations']}


def test_equal_odd_receipts_alternate_and_preview_matches(client):
    for recipient in [1, 2, 1, 2]:
        assert client.get('/api/bootstrap').json()['next_odd_cent_user_id'] == recipient
        allocations = shares(client.post('/api/transactions', json=payload()))
        assert allocations[recipient] == 501
        assert allocations[3-recipient] == 500
        assert sum(allocations.values()) == 1001


def test_edit_and_archive_preserve_rounding_side(client):
    first = client.post('/api/transactions', json=payload()).json()
    second = client.post('/api/transactions', json=payload()).json()
    assert shares(client.put(f"/api/transactions/{second['id']}", json=payload(total_cents=2001))) == {1:1000, 2:1001}
    assert shares(client.put(f"/api/transactions/{first['id']}", json=payload(notes='Edited'))) == {1:501, 2:500}
    client.patch(f"/api/transactions/{second['id']}/archive")
    assert client.get('/api/bootstrap').json()['next_odd_cent_user_id'] == 1
    assert shares(client.post('/api/transactions', json=payload())) == {1:501, 2:500}


def test_even_and_custom_splits_remain_exact(client):
    client.post('/api/transactions', json=payload())
    assert shares(client.post('/api/transactions', json=payload(total_cents=2000))) == {1:1000,2:1000}
    assert shares(client.post('/api/transactions', json=payload(split={'mode':'fixed','ajla':'3.00'}))) == {1:300,2:701}
    assert shares(client.post('/api/transactions', json=payload(split={'mode':'ajla'}))) == {1:1001,2:0}
    assert shares(client.post('/api/transactions', json=payload())) == {1:500,2:501}
