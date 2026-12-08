from pathlib import Path
from datetime import date
from decimal import Decimal
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from app import models as m, schemas as s, services as svc, backups
from app.seed import foundation
from test_core import payload

def test_renamed_category_keeps_food_classification(client):
    result = client.put('/api/categories/2',json={'name':'Our pantry','parent_id':1,'food_group':'groceries'})
    assert result.status_code == 200
    client.post('/api/transactions',json=payload(total_cents=1500))
    food = client.get('/api/analytics/food?start=2026-10-01&end=2026-10-31').json()
    assert food['groceries_cents'] == 1500
    child = client.post('/api/categories',json={'name':'Vegetables','parent_id':2}).json()
    client.post('/api/transactions',json=payload(category_id=child['id'],total_cents=500))
    assert client.get('/api/analytics/food?start=2026-10-01&end=2026-10-31').json()['groceries_cents'] == 2000

def test_legacy_recorded_payments_remain_editable_and_restorable(client, db):
    due = date(2026, 10, 1)
    plan = m.RecurringExpense(name='Rent', merchant_id=11, category_id=8, total_cents=90000,
                              payer_id=1, ajla_cents=45000, start_date=due)
    created = client.post('/api/transactions', json=payload(date=due.isoformat(), total_cents=90000))
    assert created.status_code == 201
    tx = db.get(m.Transaction, created.json()['id'])
    db.add(plan)
    db.flush()
    tx.recurring_id, tx.recurring_due_date = plan.id, due
    db.commit()
    url = f'/api/transactions/{tx.id}'
    assert client.get('/api/recurring-expenses').status_code == 404
    assert client.put(url, json=payload(date='2026-10-03', total_cents=90000)).status_code == 200
    stats = client.get('/api/analytics/summary?start=2026-10-01&end=2026-10-31').json()
    assert stats['total_cents'] == 90000
    assert 'planned_cents' not in stats
    backup = client.get('/api/export/json')
    assert client.delete(url + '?confirm=true').status_code == 200
    assert client.post('/api/restore?confirm=true', files={'file': ('backup.json', backup.content)}).status_code == 200
    restored = client.get(url).json()
    assert restored['date'] == '2026-10-03'
    assert restored['total_cents'] == 90000
    assert 'recurring_id' not in restored

def test_sqlite_migrations_and_backup_roundtrip(tmp_path):
    engine = create_engine(f'sqlite:///{tmp_path / "migration.db"}')
    config = Config(str(Path(__file__).resolve().parents[1]/'alembic.ini'))
    with engine.connect() as conn:
        config.attributes['connection'] = conn
        command.upgrade(config,'0001')
        assert conn.execute(text('SELECT version_num FROM alembic_version')).scalar() == '0001'
        command.upgrade(config,'0007')
    with Session(engine) as db:
        foundation(db)
        legacy_backup = backups.sqlite_backup(db)
    with engine.connect() as conn:
        config.attributes['connection'] = conn
        command.upgrade(config,'head')
        assert conn.execute(text('SELECT version_num FROM alembic_version')).scalar() == '0009'
    with Session(engine,expire_on_commit=False) as db:
        backups.restore(db,legacy_backup)
        svc.save_transaction(db,s.TransactionInput(**payload(exclude_from_averages=True)))
        expense = svc.save_simple(db, m.PersonalExpense, s.PersonalExpenseInput(
            user_id=1, date='2026-10-01', name='Rent', amount_cents=65000))
        data = backups.sqlite_backup(db)
        assert data.startswith(b'SQLite format 3')
        svc.save_transaction(db,s.TransactionInput(**payload(total_cents=2000)))
        db.delete(db.get(m.PersonalExpense,expense['id']))
        db.commit()
        backups.restore(db,data)
        assert svc.fields(db.get(m.PersonalExpense,expense['id'])) == expense
        assert len(svc.rows(db,m.Transaction)) == 1
        assert svc.rows(db,m.Transaction)[0].exclude_from_averages is True
        assert svc.balance(db)['amount_cents'] == 500
    engine.dispose()

def test_food_odd_cent_participants_and_missing_prices(client):
    response = client.post('/api/meals',json={'name':'Odd cent meal','date':'2026-10-05','servings':3,'ajla_servings':1,'manual_cost_cents':1001})
    meal = response.json()
    assert meal['ajla_cost_cents'] == 334
    assert meal['faris_cost_cents'] == 667
    unknown = client.post('/api/recipes',json={'name':'Unknown','ingredients':[{'name':'Unknown product','quantity':20,'unit':'g'}]}).json()
    assert unknown['unpriced_ingredients'] == 1 and unknown['cost_cents'] == 0
