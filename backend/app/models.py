from datetime import date as DateValue, datetime, timezone
from decimal import Decimal
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base

def now():
    return datetime.now(timezone.utc)

class Household(Base):
    __tablename__ = 'households'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)

class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey('households.id'), default=1)
    name: Mapped[str] = mapped_column(String(80))

class Category(Base):
    __tablename__ = 'categories'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey('categories.id'))
    color: Mapped[str] = mapped_column(String(20), default='#10b981')
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    food_group: Mapped[str | None] = mapped_column(String(30))
    icon: Mapped[str] = mapped_column(String(30), default='tag')
    image_data: Mapped[str | None] = mapped_column(Text)

class Merchant(Base):
    __tablename__ = 'merchants'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey('categories.id'))
    location: Mapped[str | None] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class Transaction(Base):
    __tablename__ = 'transactions'
    __table_args__ = (UniqueConstraint('recurring_id', 'recurring_due_date', name='uq_recurring_due'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey('households.id'), default=1)
    date: Mapped[DateValue] = mapped_column(Date, index=True)
    time: Mapped[str | None] = mapped_column(String(8))
    merchant_id: Mapped[int] = mapped_column(ForeignKey('merchants.id'))
    category_id: Mapped[int | None] = mapped_column(ForeignKey('categories.id'))
    notes: Mapped[str | None] = mapped_column(Text)
    total_cents: Mapped[int] = mapped_column(Integer)
    discount_cents: Mapped[int] = mapped_column(Integer, default=0, server_default='0')
    payer_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    location: Mapped[str | None] = mapped_column(String(200))
    recurring_id: Mapped[int | None] = mapped_column(ForeignKey('recurring_expenses.id'))
    recurring_due_date: Mapped[DateValue | None] = mapped_column(Date)
    exclude_from_averages: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)
    items: Mapped[list['TransactionItem']] = relationship(cascade='all, delete-orphan', lazy='selectin')
    allocations: Mapped[list['Allocation']] = relationship(cascade='all, delete-orphan', lazy='selectin')

class TransactionItem(Base):
    __tablename__ = 'transaction_items'
    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey('transactions.id', ondelete='CASCADE'))
    name: Mapped[str] = mapped_column(String(120))
    product_key: Mapped[str] = mapped_column(String(120), index=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    unit: Mapped[str] = mapped_column(String(30))
    notes: Mapped[str | None] = mapped_column(Text)
    total_cents: Mapped[int] = mapped_column(Integer)
    category_id: Mapped[int] = mapped_column(ForeignKey('categories.id'))

class Allocation(Base):
    __tablename__ = 'allocations'
    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey('transactions.id', ondelete='CASCADE'))
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    amount_cents: Mapped[int] = mapped_column(Integer)

class PersonalExpense(Base):
    __tablename__ = 'personal_expenses'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    date: Mapped[DateValue] = mapped_column(Date, index=True)
    name: Mapped[str] = mapped_column(String(120))
    amount_cents: Mapped[int] = mapped_column(Integer)

class RecurringExpense(Base):
    # Keep historical links intact when restoring backups from earlier versions.
    __tablename__ = 'recurring_expenses'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    merchant_id: Mapped[int] = mapped_column(ForeignKey('merchants.id'))
    category_id: Mapped[int] = mapped_column(ForeignKey('categories.id'))
    total_cents: Mapped[int] = mapped_column(Integer)
    payer_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    ajla_cents: Mapped[int] = mapped_column(Integer)
    frequency: Mapped[str] = mapped_column(String(20), default='monthly')
    start_date: Mapped[DateValue] = mapped_column(Date)
    end_date: Mapped[DateValue | None] = mapped_column(Date)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)

class Settlement(Base):
    __tablename__ = 'settlements'
    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[DateValue] = mapped_column(Date)
    from_user_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    to_user_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    amount_cents: Mapped[int] = mapped_column(Integer)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)

class Recipe(Base):
    __tablename__ = 'recipes'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    servings: Mapped[int] = mapped_column(Integer, default=2)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    ingredients: Mapped[list['RecipeIngredient']] = relationship(cascade='all, delete-orphan', lazy='selectin')

class RecipeIngredient(Base):
    __tablename__ = 'recipe_ingredients'
    id: Mapped[int] = mapped_column(primary_key=True)
    recipe_id: Mapped[int] = mapped_column(ForeignKey('recipes.id', ondelete='CASCADE'))
    name: Mapped[str] = mapped_column(String(120))
    product_key: Mapped[str] = mapped_column(String(120))
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    unit: Mapped[str] = mapped_column(String(30))
    fallback_cents: Mapped[int] = mapped_column(Integer, default=0)

class Meal(Base):
    __tablename__ = 'meals'
    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[DateValue] = mapped_column(Date)
    name: Mapped[str] = mapped_column(String(120))
    meal_type: Mapped[str] = mapped_column(String(20))
    servings: Mapped[int] = mapped_column(Integer, default=2)
    ajla_servings: Mapped[int] = mapped_column(Integer, default=1)
    source: Mapped[str] = mapped_column(String(20), default='home-cooked')
    recipe_id: Mapped[int | None] = mapped_column(ForeignKey('recipes.id', ondelete='SET NULL'))
    transaction_id: Mapped[int | None] = mapped_column(ForeignKey('transactions.id', ondelete='SET NULL'))
    manual_cost_cents: Mapped[int | None] = mapped_column(Integer)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    ingredients: Mapped[list['MealIngredient']] = relationship(cascade='all, delete-orphan', lazy='selectin')

class MealIngredient(Base):
    __tablename__ = 'meal_ingredients'
    id: Mapped[int] = mapped_column(primary_key=True)
    meal_id: Mapped[int] = mapped_column(ForeignKey('meals.id', ondelete='CASCADE'))
    purchase_item_id: Mapped[int | None] = mapped_column(ForeignKey('transaction_items.id', ondelete='SET NULL'))
    name: Mapped[str] = mapped_column(String(120))
    product_key: Mapped[str] = mapped_column(String(120))
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    unit: Mapped[str] = mapped_column(String(30))
    fallback_cents: Mapped[int] = mapped_column(Integer, default=0)

class InventoryItem(Base):
    __tablename__ = 'inventory_items'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    product_key: Mapped[str] = mapped_column(String(120), unique=True)
    opening_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=0)
    unit: Mapped[str] = mapped_column(String(30))
    start_date: Mapped[DateValue] = mapped_column(Date)
    tracking_mode: Mapped[str] = mapped_column(String(20), default='quantity', server_default='quantity')
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    auto_sync: Mapped[bool] = mapped_column(Boolean, default=False, server_default='0')
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
