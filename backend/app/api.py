from datetime import date, datetime
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, Path, Query, UploadFile, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .database import get_db
from . import models as m, schemas as s, services as svc, backups

router = APIRouter(prefix='/api')
DB = Annotated[Session, Depends(get_db)]

def filters(start: date | None = None, end: date | None = None, category_id: int | None = None,
            merchant_id: int | None = None, payer_id: int | None = None, person_id: int | None = None,
            day_type: Literal['weekday','weekend'] | None = None,
            allocation: Literal['shared','personal'] | None = None, archived: bool = False, search: str | None = None, meal_type: str | None = None):
    return dict(start=start,end=end,category_id=category_id,merchant_id=merchant_id,payer_id=payer_id,
                person_id=person_id,day_type=day_type,allocation=allocation,archived=archived,search=search,meal_type=meal_type)

FILTERS = Annotated[dict, Depends(filters)]

@router.get('/health')
def health(): return {'ok': True}

@router.get('/bootstrap')
def bootstrap(db: DB):
    first_purchase, last_purchase = db.execute(select(
        func.min(m.Transaction.date), func.max(m.Transaction.date)
    ).where(m.Transaction.archived.is_(False))).one()
    return {'next_odd_cent_user_id': svc.next_odd_cent_user(db), 'household': svc.fields(svc.get(db,m.Household,1)), 'users': [svc.fields(u) for u in svc.rows(db,m.User)],
            'categories': [svc.fields(c) for c in svc.rows(db,m.Category)], 'merchants': svc.merchants(db),
            'first_purchase_date': first_purchase, 'last_purchase_date': last_purchase}

@router.get('/transactions')
def transactions(db: DB, f: FILTERS): return [svc.transaction_dict(db,t,f.get('category_id')) for t in svc.filter_transactions(db,**f)]

@router.get('/transactions/{id}')
def transaction(id: int, db: DB): return svc.transaction_dict(db,svc.get(db,m.Transaction,id))

@router.post('/transactions', status_code=201)
def create_transaction(payload: s.TransactionInput, db: DB): return svc.save_transaction(db,payload)

@router.put('/transactions/{id}')
def update_transaction(id: int, payload: s.TransactionInput, db: DB): return svc.save_transaction(db,payload,id)

@router.get('/personal-totals')
def personal_totals(month: date, db: DB):
    return {'people': svc.personal_totals(db, month), 'is_demo': svc.get(db,m.Household,1).is_demo}

@router.post('/personal-expenses', status_code=201)
def create_personal_expense(payload: s.PersonalExpenseInput, db: DB):
    return svc.save_simple(db, m.PersonalExpense, payload)

@router.put('/personal-expenses/{id}')
def update_personal_expense(id: Annotated[int, Path(gt=0)], payload: s.PersonalExpenseInput, db: DB):
    return svc.save_simple(db, m.PersonalExpense, payload, id)

@router.get('/categories')
def categories(db: DB): return [svc.fields(c) for c in svc.rows(db,m.Category)]

@router.post('/categories', status_code=201)
def create_category(payload: s.CategoryInput, db: DB): return svc.save_category(db,payload)

@router.put('/categories/{id}')
def update_category(id: int, payload: s.CategoryInput, db: DB): return svc.save_category(db,payload,id)

@router.get('/merchants')
def merchants(db: DB): return svc.merchants(db)

@router.post('/merchants', status_code=201)
def create_merchant(payload: s.MerchantInput, db: DB): return svc.save_simple(db,m.Merchant,payload)

@router.put('/merchants/{id}')
def update_merchant(id: int, payload: s.MerchantInput, db: DB): return svc.save_simple(db,m.Merchant,payload,id)

@router.get('/settlements')
def settlements(db: DB): return {'balance':svc.balance(db),'history': [svc.fields(x) for x in svc.rows(db,m.Settlement)]}

@router.post('/settlements', status_code=201)
def create_settlement(payload: s.SettlementInput, db: DB): return svc.save_simple(db,m.Settlement,payload)

@router.put('/settlements/{id}')
def update_settlement(id: int, payload: s.SettlementInput, db: DB): return svc.save_simple(db,m.Settlement,payload,id)

@router.get('/meals')
def meals(db: DB):
    meals = svc.rows(db, m.Meal)
    history = svc.prices(db) if meals else []
    return [svc.food_dict(db, meal, history) for meal in meals]

@router.post('/meals', status_code=201)
def create_meal(payload: s.MealInput, db: DB): return svc.save_food(db,m.Meal,payload)

@router.put('/meals/{id}')
def update_meal(id: int, payload: s.MealInput, db: DB): return svc.save_food(db,m.Meal,payload,id)

@router.get('/recipes')
def recipes(db: DB): return [svc.food_dict(db,r) for r in svc.rows(db,m.Recipe)]

@router.post('/recipes', status_code=201)
def create_recipe(payload: s.RecipeInput, db: DB): return svc.save_food(db,m.Recipe,payload)

@router.put('/recipes/{id}')
def update_recipe(id: int, payload: s.RecipeInput, db: DB): return svc.save_food(db,m.Recipe,payload,id)

@router.get('/inventory')
def inventory(db: DB): return svc.inventory(db)

@router.post('/inventory', status_code=201)
def create_inventory(payload: s.InventoryInput, db: DB): return svc.save_simple(db,m.InventoryItem,payload)

@router.post('/inventory/tracking')
def inventory_tracking(payload: s.InventoryTrackingInput, db: DB): return svc.update_inventory_tracking(db,payload)

@router.put('/inventory/{id}')
def update_inventory(id: int, payload: s.InventoryInput, db: DB): return svc.save_simple(db,m.InventoryItem,payload,id)

@router.get('/prices')
def prices(db: DB): return svc.prices(db)

@router.get('/purchase-patterns', response_class=JSONResponse)
def purchase_patterns(db: DB, start: date | None = None, end: date | None = None):
    return JSONResponse(svc.purchase_patterns(db, start, end))

@router.get('/analytics/{section}')
def analytics(section: Literal['summary','categories','merchants','daily','food','people'], db: DB, f: FILTERS):
    start, end = f.pop('start') or date.today().replace(day=1), f.pop('end') or date.today()
    result = svc.analytics(db,start,end,**f)
    return result if section == 'summary' else result[section]

@router.get('/export/{format}')
def export(format: Literal['json','csv','sqlite'], db: DB, f: FILTERS):
    stamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    headers = {'Content-Disposition': f'attachment; filename="finances-{stamp}.{format}"'}
    if format == 'json': return JSONResponse(jsonable_encoder(backups.export_data(db)),headers=headers)
    if format == 'csv': return Response(backups.csv_data(db,f),media_type='text/csv; charset=utf-8',headers=headers)
    return Response(backups.sqlite_backup(db),media_type='application/vnd.sqlite3',headers=headers)

@router.post('/restore')
async def restore(db: DB, file: UploadFile, confirm: bool = False):
    if not confirm: raise HTTPException(400,'Explicit confirmation is required before replacing household data')
    content = await file.read(20 * 1024 * 1024 + 1)
    if len(content) > 20 * 1024 * 1024: raise HTTPException(413,'Backup exceeds the 20 MB limit')
    return backups.restore(db,content)

MODELS = {'transactions': m.Transaction, 'meals': m.Meal,
          'recipes': m.Recipe,'inventory': m.InventoryItem,'settlements': m.Settlement,'categories':m.Category,'merchants':m.Merchant}

@router.patch('/{resource}/{id}/archive')
def archive(resource: str, id: int, db: DB, archived: bool = True):
    if resource not in MODELS: raise HTTPException(404)
    obj = svc.get(db,MODELS[resource],id)
    if hasattr(obj,'archived'): obj.archived = archived
    else: obj.active = not archived
    db.commit()
    return {'ok':True}

@router.delete('/{resource}/{id}')
def delete(resource: str, id: int, db: DB, confirm: bool = False):
    if not confirm: raise HTTPException(400,'Confirm permanent deletion')
    model = m.PersonalExpense if resource == 'personal-expenses' else MODELS.get(resource)
    if model is None: raise HTTPException(404)
    db.delete(svc.get(db,model,id))
    db.commit()
    return {'ok':True}
