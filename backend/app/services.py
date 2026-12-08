import calendar
from collections import Counter, defaultdict
from datetime import date, timedelta, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from statistics import median
from fastapi import HTTPException
from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session
from . import models as m, schemas as s
from .category_visuals import ICONS, normalize_logo

def fail(message):
    raise HTTPException(422, message)

def get(db, model, id):
    obj = db.get(model, id)
    if obj is None:
        raise HTTPException(404, f'{model.__name__} not found')
    return obj

def rows(db, model):
    return list(db.scalars(select(model)))

def fields(obj):
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns}

def cents(value):
    return int(Decimal(value).quantize(Decimal('1'), rounding=ROUND_HALF_UP))

def split_amount(total: int, split: s.Split, odd_cent_user_id=1):
    if split.mode == 'equal':
        ajla = total // 2 + (total % 2 if odd_cent_user_id == 1 else 0)
    elif split.mode == 'ajla':
        ajla = total
    elif split.mode == 'faris':
        ajla = 0
    elif split.mode == 'percent':
        if split.ajla > 100:
            fail('Percentage must be between 0 and 100')
        ajla = cents(Decimal(total) * split.ajla / 100)
    else:
        exact = split.ajla * 100
        if exact != exact.to_integral_value():
            fail('Fixed amounts must have at most two decimal places')
        ajla = int(exact)
        if ajla > total:
            fail('Allocation exceeds the transaction total')
    return ajla, total - ajla

def odd_cent_recipient(transaction):
    """Infer the rounding side from an existing near-equal, odd-cent split."""
    if transaction.total_cents % 2 == 0:
        return None
    shares = {a.user_id: a.amount_cents for a in transaction.allocations}
    if set(shares) != {1, 2} or abs(shares[1] - shares[2]) != 1:
        return None
    return 1 if shares[1] > shares[2] else 2


def next_odd_cent_user(db):
    # Creation order, including archived receipts, keeps dates and filters irrelevant.
    for transaction in db.scalars(select(m.Transaction).where(
            m.Transaction.total_cents % 2 == 1).order_by(m.Transaction.id.desc())):
        recipient = odd_cent_recipient(transaction)
        if recipient is not None:
            return 3 - recipient
    return 1


def validate_refs(db, merchant_id, category_id):
    get(db, m.Merchant, merchant_id)
    if category_id is not None: get(db, m.Category, category_id)

def save_transaction(db: Session, payload: s.TransactionInput, id=None):
    validate_refs(db, payload.merchant_id, payload.category_id)
    obj = get(db, m.Transaction, id) if id else m.Transaction()
    recipient = (odd_cent_recipient(obj) if id else None) or next_odd_cent_user(db)
    ajla, faris = split_amount(payload.total_cents, payload.split, recipient)
    for key, val in payload.model_dump(exclude={'items', 'split'}).items():
        setattr(obj, key, val)
    obj.allocations = [m.Allocation(user_id=1, amount_cents=ajla), m.Allocation(user_id=2, amount_cents=faris)]
    existing_items = {i.id: i for i in obj.items}
    updated_items = []
    seen = set()
    for item in payload.items:
        if item.category_id:
            get(db, m.Category, item.category_id)
        if item.id is not None and (item.id not in existing_items or item.id in seen):
            fail("Invalid or duplicate purchase item ID")
        seen.add(item.id)
        data = item.model_dump(exclude={"id"})
        data['product_key'] = (data['product_key'] or data['name']).strip().casefold()
        row = existing_items[item.id] if item.id else m.TransactionItem()
        for key, val in data.items(): setattr(row, key, val)
        updated_items.append(row)
    obj.items = updated_items
    db.add(obj)
    db.commit()
    return transaction_dict(db, obj)

def proportional_amounts(weights, total, weight_total):
    amounts = {key: weight * total // weight_total for key, weight in weights.items()}
    remaining = total - sum(amounts.values())
    for key in sorted(weights, key=lambda key: (-(weights[key] * total % weight_total), key))[:remaining]:
        amounts[key] += 1
    return amounts

def category_amounts(obj):
    if not obj.items:
        return {obj.category_id: obj.total_cents}
    amounts = defaultdict(int)
    for item in obj.items:
        amounts[item.category_id] += item.total_cents
    if obj.discount_cents:
        return proportional_amounts(amounts, obj.total_cents, obj.total_cents + obj.discount_cents)
    return dict(amounts)

def selected_amounts(obj, selected=None):
    return {k: v for k, v in category_amounts(obj).items() if selected is None or k in selected}

def selected_allocations(obj, selected=None):
    amounts = category_amounts(obj)
    ajla = next(a.amount_cents for a in obj.allocations if a.user_id == 1)
    shares = proportional_amounts(amounts, ajla, obj.total_cents)
    chosen = {k: v for k, v in amounts.items() if selected is None or k in selected}
    first = sum(shares[k] for k in chosen)
    return {1: first, 2: sum(chosen.values()) - first}

def transaction_dict(db, obj, category_id=None):
    def path(id):
        category = get(db, m.Category, id)
        return (path(category.parent_id) + ' / ' if category.parent_id else '') + category.name
    breakdown = [{'category_id': k, 'name': path(k), 'total_cents': v} for k,v in category_amounts(obj).items()]
    selected = descendants(db, category_id) if category_id else None
    transaction = fields(obj)
    transaction.pop('recurring_id')
    transaction.pop('recurring_due_date')
    return {**transaction, 'merchant': get(db, m.Merchant, obj.merchant_id).name,
            'category': breakdown[0]['name'] if len(breakdown) == 1 else 'Mixed categories',
            'category_breakdown': breakdown,
            'matching_total_cents': sum(selected_amounts(obj, selected).values()),
            'items': [fields(i) for i in obj.items], 'allocations': [fields(a) for a in obj.allocations]}

def descendants(db, category_id):
    result = {category_id}
    categories = rows(db, m.Category)
    while True:
        expanded = result | {c.id for c in categories if c.parent_id in result}
        if expanded == result:
            return result
        result = expanded

def filter_transactions(db, start=None, end=None, category_id=None, merchant_id=None,
                        payer_id=None, person_id=None, day_type=None, allocation=None,
                        archived=False, search=None, **_):
    query = select(m.Transaction).where(m.Transaction.archived == archived)
    if start: query = query.where(m.Transaction.date >= start)
    if end: query = query.where(m.Transaction.date <= end)
    if category_id:
        selected = descendants(db, category_id)
        query = query.where(m.Transaction.items.any(m.TransactionItem.category_id.in_(selected)) |
                            (~m.Transaction.items.any() & m.Transaction.category_id.in_(selected)))
    if merchant_id: query = query.where(m.Transaction.merchant_id == merchant_id)
    if payer_id: query = query.where(m.Transaction.payer_id == payer_id)
    result = list(db.scalars(query.order_by(m.Transaction.date.desc(), m.Transaction.id.desc())))
    if person_id: result = [t for t in result if any(a.user_id == person_id and a.amount_cents > 0 for a in t.allocations)]
    if day_type: result = [t for t in result if (t.date.weekday() >= 5) == (day_type == 'weekend')]
    if allocation == 'shared': result = [t for t in result if all(a.amount_cents > 0 for a in t.allocations)]
    if allocation == 'personal': result = [t for t in result if any(a.amount_cents == 0 for a in t.allocations)]
    if search:
        result = [t for t in result if search.casefold() in get(db, m.Merchant, t.merchant_id).name.casefold() or any(search.casefold() in i.name.casefold() for i in t.items)]
    return result

def personal_totals(db, month):
    start = month.replace(day=1)
    end = month.replace(day=calendar.monthrange(month.year, month.month)[1])
    selected_month = month.year * 12 + month.month - 1
    first_chart_month = max(2026 * 12 + 9, selected_month - 11)  # October 2026 or the start of the 12-month range.
    first_query_month = min(selected_month, first_chart_month)
    query_start = date(first_query_month // 12, first_query_month % 12 + 1, 1)
    transaction_month = extract('year', m.Transaction.date) * 12 + extract('month', m.Transaction.date) - 1
    allocations = {(user_id, index): amount for user_id, index, amount in db.execute(
        select(m.Allocation.user_id, transaction_month, func.sum(m.Allocation.amount_cents))
        .join(m.Transaction, m.Transaction.id == m.Allocation.transaction_id)
        .where(m.Transaction.archived.is_(False), m.Transaction.date.between(query_start, end))
        .group_by(m.Allocation.user_id, transaction_month)
    )}
    expenses = defaultdict(list)
    extra_totals = defaultdict(int)
    for expense in db.scalars(
        select(m.PersonalExpense).where(m.PersonalExpense.date.between(query_start, end))
        .order_by(m.PersonalExpense.date.desc(), m.PersonalExpense.id.desc())
    ):
        expense_month = expense.date.year * 12 + expense.date.month - 1
        extra_totals[expense.user_id, expense_month] += expense.amount_cents
        if expense.date >= start:
            expenses[expense.user_id].append(fields(expense))

    people = []
    for user in db.scalars(select(m.User).order_by(m.User.id)):
        app_cents = allocations.get((user.id, selected_month), 0)
        extra_cents = extra_totals[user.id, selected_month]
        monthly = []
        for index in range(first_chart_month, selected_month + 1):
            total_cents = allocations.get((user.id, index), 0) + extra_totals[user.id, index]
            if total_cents:
                monthly.append(dict(date=f'{index // 12:04d}-{index % 12 + 1:02d}', total_cents=total_cents))
        people.append(dict(id=user.id, name=user.name, app_cents=app_cents,
                           extra_cents=extra_cents, total_cents=app_cents + extra_cents,
                           entries=expenses[user.id], monthly=monthly))
    return people

def save_category(db, payload, id=None):
    if payload.icon not in ICONS:
        fail('Choose one of the available category icons')
    try:
        payload = payload.model_copy(update={'image_data': normalize_logo(payload.image_data)})
    except ValueError as exc:
        fail(str(exc))
    if payload.parent_id:
        get(db, m.Category, payload.parent_id)
        if id and payload.parent_id in descendants(db, id):
            fail('A category cannot be moved under itself or a descendant')
    return save_simple(db, m.Category, payload, id)

def save_simple(db, model, payload, id=None):
    obj = get(db, model, id) if id else model()
    data = payload.model_dump()
    if model == m.Merchant and data['category_id']:
        get(db, m.Category, data['category_id'])
    if model == m.InventoryItem:
        data['product_key'] = (data['product_key'] or data['name']).strip().casefold()
    for key, value in data.items():
        setattr(obj, key, value)
    db.add(obj)
    db.commit()
    return fields(obj)

def merchants(db):
    result = []
    transactions = filter_transactions(db)
    for merchant in rows(db, m.Merchant):
        counts = Counter(c for t in transactions if t.merchant_id == merchant.id for c in category_amounts(t))
        suggestion = merchant.category_id or (counts.most_common(1)[0][0] if counts else None)
        result.append({**fields(merchant), 'suggested_category_id': suggestion,
                       'category_history': [{'category_id': k, 'count': v} for k, v in counts.most_common()]})
    return result

def balance(db):
    amounts = {1: 0, 2: 0}
    for t in filter_transactions(db):
        amounts[t.payer_id] += t.total_cents
        for a in t.allocations:
            amounts[a.user_id] -= a.amount_cents
    for settlement in rows(db, m.Settlement):
        if not settlement.archived:
            amounts[settlement.from_user_id] += settlement.amount_cents
            amounts[settlement.to_user_id] -= settlement.amount_cents
    return {'ajla_cents': amounts[1], 'faris_cents': amounts[2], 'amount_cents': abs(amounts[1]),
            'from_user_id': 2 if amounts[1] >= 0 else 1, 'to_user_id': 1 if amounts[1] >= 0 else 2}

UNIT_FACTORS = {'kg': ('g', Decimal(1000)), 'g': ('g', Decimal(1)), 'L': ('ml', Decimal(1000)),
                'l': ('ml', Decimal(1000)), 'ml': ('ml', Decimal(1)), 'dozen': ('pcs', Decimal(12)), 'pcs': ('pcs', Decimal(1))}

def normalize(quantity, unit):
    base, factor = UNIT_FACTORS.get(unit, (unit, Decimal(1)))
    return Decimal(quantity) * factor, base

def prices(db):
    result = []
    for transaction in filter_transactions(db):
        for item in transaction.items:
            qty, unit = normalize(item.quantity, item.unit)
            multiplier = 1000 if unit in ('g', 'ml') else 1
            result.append({**fields(item), 'date': transaction.date, 'merchant': get(db, m.Merchant, transaction.merchant_id).name,
                           'normalized_quantity': str(qty), 'base_unit': unit,
                           'price_per_unit_cents': cents(Decimal(item.total_cents) / qty * multiplier),
                           'price_unit': {'g': 'kg', 'ml': 'L'}.get(unit, unit)})
    return result

def purchase_patterns(db, start=None, end=None):
    if start and end and end < start:
        fail('End date must be on or after start date')
    query = (
        select(
            m.TransactionItem.product_key, m.TransactionItem.name, m.TransactionItem.quantity,
            m.TransactionItem.unit, m.TransactionItem.total_cents, m.TransactionItem.transaction_id,
            m.Transaction.date,
        )
        .join(m.Transaction, m.TransactionItem.transaction_id == m.Transaction.id)
        .where(m.Transaction.archived.is_(False))
        .order_by(m.Transaction.date.desc(), m.Transaction.id.desc(), m.TransactionItem.id)
    )
    if start:
        query = query.where(m.Transaction.date >= start)
    if end:
        query = query.where(m.Transaction.date <= end)

    products = {}
    for item in db.execute(query):
        day = item.date
        key = ' '.join((item.product_key or item.name).casefold().split())
        month = day.strftime('%Y-%m')
        product = products.setdefault(key, {
            'key': key, 'name': item.name, 'last_purchased': day, 'months': {},
        })
        bucket = product['months'].setdefault(month, {
            'receipt_ids': set(), 'quantities': defaultdict(Decimal), 'total_cents': 0,
        })
        quantity, unit = normalize(item.quantity, item.unit)
        bucket['receipt_ids'].add(item.transaction_id)
        bucket['quantities'][unit] += quantity
        bucket['total_cents'] += item.total_cents

    result = []
    def quantity_rows(quantities):
        return [{'unit': unit, 'quantity': str(quantity)} for unit, quantity in sorted(quantities.items())]

    for product in products.values():
        quantities = defaultdict(Decimal)
        months = []
        for month, bucket in product['months'].items():
            for unit, quantity in bucket['quantities'].items():
                quantities[unit] += quantity
            months.append({
                'month': month, 'receipt_count': len(bucket['receipt_ids']),
                'total_cents': bucket['total_cents'], 'quantities': quantity_rows(bucket['quantities']),
            })
        result.append({
            **product, 'last_purchased': product['last_purchased'].isoformat(), 'months': months,
            'quantities': quantity_rows(quantities),
            'receipt_count': sum(month['receipt_count'] for month in months),
            'total_cents': sum(month['total_cents'] for month in months),
        })
    return sorted(result, key=lambda p: (-p['receipt_count'], -p['total_cents'], p['key']))

def ingredient_cost(ingredient, history, as_of=None):
    qty, unit = normalize(ingredient.quantity, ingredient.unit)
    candidates = [p for p in history if p['product_key'] == ingredient.product_key and p['base_unit'] == unit and (as_of is None or p['date'] <= as_of)]
    if not candidates: return ingredient.fallback_cents, False
    latest = candidates[0]
    return cents(Decimal(latest['total_cents']) * qty / Decimal(latest['normalized_quantity'])), True

def purchase_item_cost(ingredient, item):
    used, used_unit = normalize(ingredient.quantity, ingredient.unit)
    purchased, purchased_unit = normalize(item.quantity, item.unit)
    if used_unit != purchased_unit or purchased <= 0:
        return item.total_cents
    return cents(used / purchased * item.total_cents)


def food_dict(db, obj, history=None):
    history = prices(db) if history is None else history
    is_meal = isinstance(obj, m.Meal)
    linked = db.get(m.Transaction, obj.transaction_id) if is_meal and obj.transaction_id else None
    ingredients, total, missing = [], 0, 0
    for ingredient in obj.ingredients:
        item_id = getattr(ingredient, 'purchase_item_id', None)
        item = db.get(m.TransactionItem, item_id) if item_id else None
        if item is not None:
            cost, known = purchase_item_cost(ingredient, item), True
        else:
            # A legacy purchase link scopes price lookup to that receipt, never its total.
            scoped_history = [p for p in history if p['transaction_id'] == linked.id] if linked else history
            cost, known = ingredient_cost(ingredient, scoped_history, obj.date if is_meal else None)
        total += cost
        missing += int(not known and not ingredient.fallback_cents)
        ingredients.append({**fields(ingredient), 'cost_cents': cost, 'price_known': known})
    if is_meal:
        has_selected_items = any(i.purchase_item_id for i in obj.ingredients)
        if linked and not linked.archived and not linked.items and not obj.ingredients:
            # Preserve whole restaurant bills entered without individual items.
            total, missing = linked.total_cents, 0
        elif not has_selected_items and obj.manual_cost_cents is not None:
            total, missing = obj.manual_cost_cents, 0
    result = {**fields(obj), 'ingredients': ingredients, 'cost_cents': total,
              'per_serving_cents': cents(Decimal(total) / obj.servings), 'unpriced_ingredients': missing}
    if is_meal:
        ajla = cents(Decimal(total) * obj.ajla_servings / obj.servings)
        result.update(ajla_cost_cents=ajla, faris_cost_cents=total - ajla)
    return result


def save_food(db, model, payload, id=None):
    obj = get(db, model, id) if id else model()
    linked = None
    if model == m.Meal:
        if payload.recipe_id: get(db, m.Recipe, payload.recipe_id)
        if payload.transaction_id: linked = get(db, m.Transaction, payload.transaction_id)
        if linked and linked.items and not payload.ingredients:
            fail('Select the purchase items used for this meal')
    ingredient_rows, selected = [], set()
    ingredient_model = m.MealIngredient if model == m.Meal else m.RecipeIngredient
    for ingredient in payload.ingredients:
        data = ingredient.model_dump()
        data['product_key'] = (data['product_key'] or data['name']).strip().casefold()
        item_id = data.get('purchase_item_id')
        if model == m.Meal:
            # Resolve older clients' ingredient names only within the selected receipt.
            if not item_id and linked:
                matches = [i for i in linked.items if i.product_key == data['product_key']]
                if len(matches) == 1: item_id = matches[0].id
            if item_id:
                item = get(db, m.TransactionItem, item_id)
                if linked and item.transaction_id != linked.id: fail('Item belongs to a different purchase')
                if item_id in selected: fail('Select each purchase item only once')
                selected.add(item_id)
                used, unit = normalize(ingredient.quantity, ingredient.unit)
                purchased, purchase_unit = normalize(item.quantity, item.unit)
                if unit == purchase_unit and used > purchased: fail('Used quantity exceeds the purchased quantity')
                data.update(purchase_item_id=item.id, product_key=item.product_key,
                            fallback_cents=purchase_item_cost(ingredient, item))
        ingredient_rows.append(ingredient_model(**data))
    for key, value in payload.model_dump(exclude={'ingredients'}).items(): setattr(obj, key, value)
    obj.ingredients = ingredient_rows
    db.add(obj)
    db.commit()
    return food_dict(db, obj)

def inventory(db):
    transactions = filter_transactions(db)
    meals = [meal for meal in rows(db, m.Meal) if not meal.archived]
    categories = {c.id: c for c in rows(db, m.Category)}
    def is_grocery(category_id):
        category = categories.get(category_id)
        while category:
            if category.food_group: return category.food_group == 'groceries'
            category = categories.get(category.parent_id)
        return False

    tracked = rows(db, m.InventoryItem)
    manual_keys = {i.product_key for i in tracked}
    automatic = {}
    for transaction in transactions:
        for item in transaction.items:
            if item.product_key in manual_keys or not is_grocery(item.category_id): continue
            _, base_unit = normalize(item.quantity, item.unit)
            key = (item.product_key, base_unit)
            if key not in automatic:
                automatic[key] = dict(id=None, name=item.name, product_key=item.product_key,
                    opening_quantity=Decimal(0), unit={'g':'kg','ml':'L'}.get(base_unit,base_unit),
                    start_date=transaction.date, archived=False, automatic=True, auto_sync=True, tracking_mode='quantity', finished_at=None)
            else:
                automatic[key]['start_date'] = min(automatic[key]['start_date'], transaction.date)

    result = []
    products = [{**fields(i), 'automatic': i.auto_sync} for i in tracked] + list(automatic.values())
    for item in products:
        qty, unit = normalize(item['opening_quantity'], item['unit'])
        purchased, consumed = Decimal(0), Decimal(0)
        cutoff = item['finished_at']
        if cutoff: qty = Decimal(0)
        for t in transactions:
            if t.date < item['start_date']: continue
            if cutoff and t.created_at.replace(tzinfo=None) <= cutoff.replace(tzinfo=None): continue
            for i in t.items:
                if item['automatic'] and not is_grocery(i.category_id): continue
                q, u = normalize(i.quantity, i.unit)
                if i.product_key == item['product_key'] and u == unit: purchased += q
        for meal in meals:
            if item['tracking_mode'] != 'quantity': continue
            if meal.date < item['start_date'] or meal.source != 'home-cooked': continue
            if cutoff and meal.date <= cutoff.date(): continue
            for i in meal.ingredients:
                q, u = normalize(i.quantity, i.unit)
                if i.product_key == item['product_key'] and u == unit: consumed += q
        factor = normalize(1, item['unit'])[0]
        result.append({**item, 'quantity': str((qty + purchased - consumed) / factor),
                       'purchased': str(purchased / factor), 'consumed': str(consumed / factor)})
    return sorted(result, key=lambda item: (item['name'].casefold(), item['unit']))


def update_inventory_tracking(db, payload):
    current = next((i for i in inventory(db) if i['product_key'] == payload.product_key and i['unit'] == payload.unit), None)
    if current is None: fail('Inventory product not found')
    if payload.action == 'finish' and payload.mode != 'until_finished':
        fail('Use Track until finished before marking stock finished')
    obj = db.get(m.InventoryItem, current['id']) if current['id'] else m.InventoryItem(
        name=current['name'], product_key=current['product_key'], unit=current['unit'],
        opening_quantity=current['opening_quantity'], start_date=current['start_date'], auto_sync=True)
    obj.tracking_mode = payload.mode
    if payload.action == 'finish': obj.finished_at = datetime.now(timezone.utc).replace(tzinfo=None)
    elif payload.action == 'undo': obj.finished_at = None
    db.add(obj)
    db.commit()
    return next(i for i in inventory(db) if i['id'] == obj.id)


def analytics(db, start, end, **filters):
    if end < start: fail('End date must be on or after start date')
    if (end - start).days > 3660: fail('Choose a date range of at most 10 years')
    transactions = filter_transactions(db, start=start, end=end, **filters)
    categories = {c.id: c for c in rows(db, m.Category)}
    def root(id):
        while categories[id].parent_id: id = categories[id].parent_id
        return categories[id]
    def food_group(id):
        category = categories[id]
        while category:
            if category.food_group: return category.food_group
            category = categories.get(category.parent_id)
        return None
    totals, subcats, merchants_total, daily, weekdays = defaultdict(int), defaultdict(int), defaultdict(list), defaultdict(int), defaultdict(list)
    typical_daily, typical_weekdays, typical_merchants = defaultdict(int), defaultdict(list), defaultdict(list)
    typical_food = 0
    people = {1: {'id': 1, 'name': 'Ajla', 'paid_cents': 0, 'allocated_cents': 0}, 2: {'id': 2, 'name': 'Faris', 'paid_cents': 0, 'allocated_cents': 0}}
    grocery = eating = coffee = 0
    category_trends = defaultdict(lambda: defaultdict(int))
    monthly_allocations = defaultdict(Counter)
    weekly_allocations = defaultdict(Counter)
    selected = descendants(db, filters['category_id']) if filters.get('category_id') else None
    def contributions(t): return selected_amounts(t, selected)
    def value(t): return sum(contributions(t).values())
    for t in transactions:
        month = t.date.strftime('%Y-%m')
        week = t.date - timedelta(days=t.date.weekday())
        for category_id, amount in contributions(t).items():
            totals[root(category_id).id] += amount
            subcats[category_id] += amount
            category_trends[month][root(category_id).name] += amount
            group = food_group(category_id)
            if not t.exclude_from_averages and group in ('groceries', 'eating-out', 'coffee-snacks'): typical_food += amount
            if group == 'groceries': grocery += amount
            elif group == 'eating-out': eating += amount
            elif group == 'coffee-snacks': coffee += amount
        receipt_total = value(t)
        merchants_total[t.merchant_id].append(receipt_total)
        daily[t.date] += receipt_total
        if not t.exclude_from_averages:
            typical_daily[t.date] += receipt_total
            typical_weekdays[t.date.weekday()].append(receipt_total)
            typical_merchants[t.merchant_id].append(receipt_total)
        weekdays[t.date.weekday()].append(receipt_total)
        people[t.payer_id]['paid_cents'] += receipt_total
        for person, amount in selected_allocations(t, selected).items():
            people[person]['allocated_cents'] += amount
            monthly_allocations[month][person] += amount
            weekly_allocations[week][person] += amount
    total = sum(value(t) for t in transactions)
    typical = [t for t in transactions if not t.exclude_from_averages]
    typical_total = sum(value(t) for t in typical)
    days = (end - start).days + 1
    observed_days = max(1, (min(end, date.today()) - start).days + 1)
    previous_end = start - timedelta(days=1)
    previous_start = previous_end.replace(day=1) if start.day == 1 and end.day == calendar.monthrange(end.year, end.month)[1] and start.month == end.month else start - timedelta(days=days)
    previous = sum(value(t) for t in filter_transactions(db, start=previous_start, end=previous_end, **filters))
    meals = select(m.Meal).where(m.Meal.archived.is_(False), m.Meal.date.between(start, end))
    if filters.get('meal_type'):
        meals = meals.where(m.Meal.meal_type == filters['meal_type'])
    selected_meals = list(db.scalars(meals))
    history = prices(db) if selected_meals else []
    food = [food_dict(db, meal, history) for meal in selected_meals]
    if filters.get('person_id'): food = [f for f in food if f['ajla_servings'] > 0] if filters['person_id'] == 1 else [f for f in food if f['servings'] > f['ajla_servings']]
    values = [value(t) for t in typical]
    actual_values = [value(t) for t in transactions]
    average = Decimal(typical_total) / len(values) if values else Decimal(0)
    deviation = (sum((Decimal(v) - average) ** 2 for v in values) / len(values)).sqrt() if values else Decimal(0)
    daily_list = [{'date': start + timedelta(days=i), 'total_cents': daily[start + timedelta(days=i)], 'typical_cents': typical_daily[start + timedelta(days=i)]} for i in range(days)]
    for i, d in enumerate(daily_list):
        d['rolling_average_cents'] = cents(Decimal(sum(x['typical_cents'] for x in daily_list[max(0, i-6):i+1])) / min(i+1, 7))
    typical_weekly, typical_monthly = defaultdict(int), defaultdict(int)
    weekly, monthly = defaultdict(int), defaultdict(int)
    for d in daily_list:
        week = d['date'] - timedelta(days=d['date'].weekday())
        weekly[week] += d['total_cents']
        monthly[d['date'].strftime('%Y-%m')] += d['total_cents']
        typical_weekly[week] += d['typical_cents']
        typical_monthly[d['date'].strftime('%Y-%m')] += d['typical_cents']
    weekday_counts = Counter((start + timedelta(days=i)).weekday() for i in range(observed_days))
    weekday_data = [{'weekday': calendar.day_name[i], 'total_cents': sum(weekdays[i]), 'average_cents': cents(Decimal(sum(typical_weekdays[i])) / max(weekday_counts[i], 1))} for i in range(7)]
    return {'total_cents': total, 'previous_cents': previous, 'change_percent': round((total-previous)*100/previous, 1) if previous else None,
        'typical_total_cents': typical_total, 'excluded_total_cents': total - typical_total, 'typical_count': len(typical),
        'daily_average_cents': cents(Decimal(typical_total) / observed_days), 'projected_cents': cents(Decimal(typical_total) / observed_days * days),
        'monthly_average_cents': cents(Decimal(typical_total) / max(1, len(monthly))),
        'count': len(transactions), 'mean_cents': cents(Decimal(typical_total) / len(values)) if values else 0,
        'median_cents': cents(median([Decimal(v) for v in values])) if values else 0, 'min_cents': min(actual_values, default=0),
        'max_cents': max(actual_values, default=0), 'stddev_cents': cents(deviation),
        'categories': sorted([{'id': k, 'name': categories[k].name, 'color': categories[k].color, 'total_cents': v} for k, v in totals.items()], key=lambda x: -x['total_cents']),
        'subcategories': [{'id': k, 'name': categories[k].name, 'total_cents': v} for k, v in subcats.items()],
        'category_trends': [{'month': k, 'categories': dict(v)} for k, v in sorted(category_trends.items())],
        'merchants': sorted([{'id': k, 'name': get(db, m.Merchant, k).name, 'total_cents': sum(v), 'count': len(v), 'typical_count': len(typical_merchants[k]), 'average_cents': cents(Decimal(sum(typical_merchants[k]))/len(typical_merchants[k])) if typical_merchants[k] else 0,
            'categories': [{'name': categories[c].name, 'total_cents': sum(contributions(t).get(c, 0) for t in transactions if t.merchant_id == k), 'category_total_cents': subcats[c]} for c in {c for t in transactions if t.merchant_id == k for c in contributions(t)}]} for k, v in merchants_total.items()], key=lambda x: -x['total_cents']),
        'daily': daily_list,
        'weekly': [{'date': week, 'start': max(week, start), 'end': min(week + timedelta(days=6), end),
                    'week': week.isocalendar().week, 'total_cents': total, 'typical_cents': typical_weekly[week],
                    'allocations': {person: weekly_allocations[week][person] for person in people}}
                   for week, total in sorted(weekly.items())],
        'monthly': [{'date': k, 'total_cents': v, 'typical_cents': typical_monthly[k],
                     'allocations': {person: monthly_allocations[k][person] for person in people}}
                    for k, v in sorted(monthly.items())], 'weekdays': weekday_data,
        'weekday_average_cents': cents(Decimal(sum(sum(typical_weekdays[i]) for i in range(5))) / max(1, sum(weekday_counts[i] for i in range(5)))),
        'weekend_average_cents': cents(Decimal(sum(sum(typical_weekdays[i]) for i in (5,6))) / max(1, sum(weekday_counts[i] for i in (5,6)))),
        'people': [{**p, 'net_cents': p['paid_cents']-p['allocated_cents']} for p in people.values()],
        'food': {'groceries_cents': grocery, 'eating_out_cents': eating, 'coffee_cents': coffee,
            'spending_cents': grocery+eating+coffee, 'daily_cents': cents(Decimal(typical_food)/observed_days),
            'consumption_cents': sum(f['cost_cents'] for f in food), 'meal_count': len(food),
            'average_meal_cents': cents(Decimal(sum(f['cost_cents'] for f in food))/len(food)) if food else 0,
            'ajla_cents': sum(f['ajla_cost_cents'] for f in food), 'faris_cents': sum(f['faris_cost_cents'] for f in food),
            'by_type': {typ: sum(f['cost_cents'] for f in food if f['meal_type'] == typ) for typ in ['Breakfast','Lunch','Dinner','Snack','Other']},
            'by_source': {src: sum(f['cost_cents'] for f in food if f['source'] == src) for src in ['home-cooked','restaurant','takeaway','other']}}}
