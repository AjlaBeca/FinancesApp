import csv
import io
import json
import sqlite3
import tempfile
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from fastapi import HTTPException
from sqlalchemy import select, delete, insert, Date, DateTime, Numeric
from .database import Base
from . import models as m, services as svc, schemas as s
from .category_visuals import DEFAULT_ICONS, ICONS, normalize_logo

def export_data(db):
    return {'application': 'together-household', 'version': 9, 'exported_at': datetime.now().isoformat(),
            'tables': {t.name: [dict(row) for row in db.execute(select(t)).mappings()] for t in Base.metadata.sorted_tables}}

def csv_data(db, filters):
    out = io.StringIO(newline='')
    writer = csv.writer(out)
    writer.writerow(['id','date','weekday','merchant','category','amount_eur','payer','ajla_eur','faris_eur','items','category_breakdown','notes','exclude_from_averages','discount_eur'])
    def safe(value):
        text = str(value)
        return "'" + text if text.startswith(('=', '+', '-', '@', '\t', '\r')) else text
    for t in svc.filter_transactions(db, **filters):
        allocations = {a.user_id: a.amount_cents for a in t.allocations}
        writer.writerow([t.id,t.date,t.date.strftime('%A'),safe(svc.get(db,m.Merchant,t.merchant_id).name),safe(svc.transaction_dict(db,t)['category']),
            f'{Decimal(t.total_cents)/100:.2f}', 'Ajla' if t.payer_id == 1 else 'Faris',f'{Decimal(allocations[1])/100:.2f}',f'{Decimal(allocations[2])/100:.2f}',
            safe(json.dumps([svc.fields(i) for i in t.items], default=str)), safe(json.dumps(svc.transaction_dict(db,t)['category_breakdown'])), safe(t.notes or ''), t.exclude_from_averages, f'{Decimal(t.discount_cents)/100:.2f}'])
    return out.getvalue()

def sqlite_backup(db):
    if db.bind.dialect.name != 'sqlite': raise HTTPException(400, 'SQLite backups are only available for SQLite databases')
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)/'backup.sqlite'
        source = db.connection().connection.driver_connection
        target = sqlite3.connect(path)
        source.backup(target)
        target.close()
        return path.read_bytes()

def read_backup(data):
    try:
        if data.startswith(b'SQLite format 3\x00'):
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp)/'uploaded.sqlite'
                path.write_bytes(data)
                conn = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)
                try:
                    conn.execute('PRAGMA trusted_schema=OFF')
                    if conn.execute('PRAGMA integrity_check').fetchone()[0] != 'ok': raise ValueError('Database integrity check failed')
                    if conn.execute('PRAGMA foreign_key_check').fetchone(): raise ValueError('Broken references in backup')
                    version = conn.execute('SELECT version_num FROM alembic_version').fetchone()
                    if not version or version[0] not in ('0002', '0003', '0004', '0005', '0006', '0007', '0008', '0009'): raise ValueError('Unsupported database version')
                    conn.row_factory = sqlite3.Row
                    tables = {t.name: [dict(r) for r in conn.execute(f'SELECT * FROM "{t.name}"')]
                              for t in Base.metadata.sorted_tables if version[0] in ('0008', '0009') or t is not m.PersonalExpense.__table__}
                finally:
                    conn.close()
            return {'application':'together-household','version':int(version[0]),'tables':tables}
        return json.loads(data)
    except (ValueError, sqlite3.DatabaseError, UnicodeDecodeError) as exc:
        raise HTTPException(422, f'Invalid application backup: {exc}')

def validate_restored(db):
    if [(u.id,u.name,u.household_id) for u in svc.rows(db,m.User)] != [(1,'Ajla',1),(2,'Faris',1)]:
        raise ValueError('Backup must contain Ajla and Faris in household 1')
    if len(svc.rows(db,m.Household)) != 1: raise ValueError('Expected exactly one household')
    for c in svc.rows(db,m.Category):
        s.CategoryInput(**{k:v for k,v in svc.fields(c).items() if k != 'id'})
        if c.icon not in ICONS: raise ValueError('Invalid category icon')
        c.image_data = normalize_logo(c.image_data)
        seen, parent = {c.id}, c.parent_id
        while parent:
            if parent in seen: raise ValueError('Category cycle')
            seen.add(parent)
            parent = svc.get(db,m.Category,parent).parent_id
    for t in svc.rows(db,m.Transaction):
        a = {a.user_id:a.amount_cents for a in t.allocations}
        if len(t.allocations) != 2 or set(a) != {1,2} or min(a.values()) < 0 or sum(a.values()) != t.total_cents: raise ValueError('Invalid transaction allocations')
        if t.household_id != 1: raise ValueError('Invalid household')
        payload = s.TransactionInput(**{k:v for k,v in svc.fields(t).items() if k not in ('id','household_id','created_at','updated_at','recurring_id','recurring_due_date')}, items=[s.ItemInput(**{k:v for k,v in svc.fields(i).items() if k not in ('id','transaction_id')}) for i in t.items])
        if t.items and t.category_id is not None: raise ValueError('Detailed receipts must use item categories')
        if bool(t.recurring_id) != bool(t.recurring_due_date): raise ValueError('Invalid recurring occurrence link')
        if payload.total_cents != t.total_cents: raise ValueError('Item totals do not reconcile')
    for model, schema, ignored in [(m.Merchant,s.MerchantInput,()),(m.Settlement,s.SettlementInput,()),(m.InventoryItem,s.InventoryInput,('finished_at','auto_sync')),(m.RecurringExpense,s.LegacyRecurringInput,('ajla_cents',)),(m.PersonalExpense,s.PersonalExpenseInput,())]:
        for obj in svc.rows(db,model):
            schema(**{k:v for k,v in svc.fields(obj).items() if k not in ('id', *ignored)})
            if model == m.RecurringExpense and not 0 <= obj.ajla_cents <= obj.total_cents: raise ValueError('Invalid recurring split')
    for model, schema, fk in [(m.Meal,s.MealInput,'meal_id'),(m.Recipe,s.RecipeInput,'recipe_id')]:
        for obj in svc.rows(db,model):
            schema(**{k:v for k,v in svc.fields(obj).items() if k != 'id'}, ingredients=[{k:v for k,v in svc.fields(i).items() if k not in ('id',fk)} for i in obj.ingredients])

def restore(db, data):
    payload = read_backup(data)
    if not isinstance(payload,dict) or payload.get('application') != 'together-household' or payload.get('version') not in (2,3,4,5,6,7,8,9):
        raise HTTPException(422, 'Not a supported Finances backup')
    if payload['version'] == 2:
        # Existing household backups remain restorable after adding artwork.
        for category in payload.get('tables', {}).get('categories', []):
            category['icon'] = DEFAULT_ICONS.get(category.get('name'), 'tag')
            category['image_data'] = None
        payload['version'] = 3
    if payload['version'] == 3:
        receipts = {t['id']: t for t in payload.get('tables', {}).get('transactions', [])}
        detailed = set()
        for item in payload.get('tables', {}).get('transaction_items', []):
            item['notes'] = None
            if item['category_id'] is None: item['category_id'] = receipts[item['transaction_id']]['category_id']
            detailed.add(item['transaction_id'])
        for id, receipt in receipts.items():
            receipt['notes'] = None
            if id in detailed: receipt['category_id'] = None
        payload['version'] = 4
    if payload['version'] == 4:
        for receipt in payload.get('tables', {}).get('transactions', []):
            receipt['exclude_from_averages'] = False
        payload['version'] = 5
    if payload['version'] == 5:
        tables = payload.get('tables', {})
        ingredients = tables.get('meal_ingredients', [])
        next_id = max((i['id'] for i in ingredients), default=0) + 1
        for i in ingredients: i['purchase_item_id'] = None
        for meal in tables.get('meals', []):
            items = [i for i in tables.get('transaction_items', []) if i['transaction_id'] == meal['transaction_id']]
            existing = [i for i in ingredients if i['meal_id'] == meal['id']]
            if not existing:
                for item in items:
                    ingredients.append(dict(id=next_id, meal_id=meal['id'], name=item['name'], product_key=item['product_key'], quantity=item['quantity'], unit=item['unit'], fallback_cents=item['total_cents'], purchase_item_id=item['id']))
                    next_id += 1
            else:
                for ingredient in existing:
                    matches = [i for i in items if i['product_key'] == ingredient['product_key']]
                    if len(matches) == 1: ingredient['purchase_item_id'] = matches[0]['id']
        payload['version'] = 6
    if payload['version'] == 6:
        for item in payload.get('tables', {}).get('inventory_items', []):
            item.update(tracking_mode='quantity', finished_at=None, auto_sync=False)
        payload['version'] = 7
    tables = payload.get('tables',{})
    if payload['version'] == 7:
        tables.setdefault('personal_expenses', [])
        payload['version'] = 8
    if payload['version'] == 8:
        for receipt in tables.get('transactions', []):
            receipt['discount_cents'] = 0
    if set(tables) != set(Base.metadata.tables): raise HTTPException(422, 'Backup tables do not match this application version')
    try:
        # Validation happens in this same atomic transaction. Any error rolls everything back.
        for table in reversed(Base.metadata.sorted_tables): db.execute(delete(table))
        for table in Base.metadata.sorted_tables:
            data_rows = []
            for row in tables[table.name]:
                if set(row) != set(table.columns.keys()): raise ValueError(f'Invalid columns in {table.name}')
                converted = dict(row)
                for column in table.columns:
                    value = converted[column.name]
                    if value is not None:
                        if isinstance(column.type, DateTime): converted[column.name] = datetime.fromisoformat(value) if isinstance(value,str) else value
                        elif isinstance(column.type, Date): converted[column.name] = date.fromisoformat(value) if isinstance(value,str) else value
                        elif isinstance(column.type, Numeric): converted[column.name] = Decimal(str(value))
                data_rows.append(converted)
            # Categories need parent-first insertion even after users move them.
            if table.name == 'categories':
                pending, done = data_rows[:], set()
                while pending:
                    ready = [r for r in pending if r['parent_id'] is None or r['parent_id'] in done]
                    if not ready: raise ValueError('Invalid category hierarchy')
                    db.execute(insert(table), ready)
                    done.update(r['id'] for r in ready)
                    pending = [r for r in pending if r['id'] not in done]
            elif data_rows: db.execute(insert(table), data_rows)
        db.expire_all()
        validate_restored(db)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(422, f'Backup rejected; existing data preserved. {exc}')
    return {'ok': True}
