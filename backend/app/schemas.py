from datetime import date
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

class Split(Input):
    mode: Literal['equal', 'ajla', 'faris', 'percent', 'fixed'] = 'equal'
    ajla: Decimal = Field(default=50, ge=0)

class ItemInput(Input):
    id: int | None = Field(default=None, gt=0)
    name: str = Field(min_length=1, max_length=120)
    product_key: str = Field(default='', max_length=120)
    quantity: Decimal = Field(gt=0, max_digits=14, decimal_places=4)
    unit: str = Field(default='pcs', min_length=1, max_length=30)
    total_cents: int = Field(ge=0, le=100_000_000, strict=True)
    category_id: int
    notes: str | None = Field(default=None, max_length=2000)

class TransactionInput(Input):
    date: date
    time: str | None = Field(default=None, pattern=r'^([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?$')
    merchant_id: int
    category_id: int | None = None
    total_cents: int | None = Field(default=None, gt=0, le=100_000_000, strict=True)
    discount_cents: int = Field(default=0, ge=0, le=100_000_000, strict=True)
    payer_id: Literal[1, 2]
    location: str | None = Field(default=None, max_length=200)
    split: Split = Field(default_factory=Split)
    items: list[ItemInput] = Field(default_factory=list, max_length=200)
    exclude_from_averages: bool = False
    archived: bool = False

    notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode='after')
    def receipt(self):
        if self.items:
            self.total_cents = sum(i.total_cents for i in self.items) - self.discount_cents
            if self.discount_cents and self.total_cents <= 0:
                raise ValueError('Discount must be less than the receipt subtotal')
            self.category_id = None
        elif self.category_id is None:
            raise ValueError('Choose a category for a purchase without items')
        if self.total_cents is None or not 0 < self.total_cents <= 100_000_000:
            raise ValueError('Purchase total must be greater than zero and at most 1000000 EUR')
        return self

class PersonalExpenseInput(Input):
    user_id: Literal[1, 2]
    date: date
    name: str = Field(min_length=1, max_length=120)
    amount_cents: int = Field(gt=0, le=100_000_000, strict=True)

class CategoryInput(Input):
    name: str = Field(min_length=1, max_length=100)
    parent_id: int | None = None
    color: str = Field(default='#10b981', pattern=r'^#[0-9a-fA-F]{6}$')
    active: bool = True
    food_group: Literal['groceries', 'eating-out', 'coffee-snacks'] | None = None
    icon: str = Field(default='tag', pattern=r'^[a-z-]{1,30}$')
    image_data: str | None = Field(default=None, max_length=2_800_000)

class MerchantInput(Input):
    name: str = Field(min_length=1, max_length=120)
    category_id: int | None = None
    location: str | None = Field(default=None, max_length=200)
    active: bool = True

class LegacyRecurringInput(Input):
    name: str = Field(min_length=1, max_length=120)
    merchant_id: int
    category_id: int
    total_cents: int = Field(gt=0, le=100_000_000, strict=True)
    payer_id: Literal[1, 2]
    split: Split = Field(default_factory=Split)
    frequency: Literal['weekly', 'monthly', 'yearly'] = 'monthly'
    start_date: date
    end_date: date | None = None
    archived: bool = False

    @model_validator(mode='after')
    def dates(self):
        if self.end_date and self.end_date < self.start_date:
            raise ValueError('End date must be on or after start date')
        return self

class SettlementInput(Input):
    date: date
    from_user_id: Literal[1, 2]
    to_user_id: Literal[1, 2]
    amount_cents: int = Field(gt=0, le=100_000_000, strict=True)
    archived: bool = False

    @model_validator(mode='after')
    def distinct(self):
        if self.from_user_id == self.to_user_id:
            raise ValueError('Choose two different people')
        return self

class IngredientInput(Input):
    name: str = Field(min_length=1, max_length=120)
    product_key: str = Field(default='', max_length=120)
    quantity: Decimal = Field(gt=0, max_digits=14, decimal_places=4)
    unit: str = Field(default='g', min_length=1, max_length=30)
    fallback_cents: int = Field(default=0, ge=0, le=100_000_000, strict=True)

class RecipeInput(Input):
    name: str = Field(min_length=1, max_length=120)
    servings: int = Field(default=2, ge=1, le=100)
    ingredients: list[IngredientInput] = Field(default_factory=list, max_length=200)
    archived: bool = False

class MealIngredientInput(IngredientInput):
    purchase_item_id: int | None = Field(default=None, gt=0)

class MealInput(RecipeInput):
    ingredients: list[MealIngredientInput] = Field(default_factory=list, max_length=200)
    date: date
    meal_type: Literal['Breakfast', 'Lunch', 'Dinner', 'Snack', 'Other'] = 'Dinner'
    ajla_servings: int = Field(default=1, ge=0)
    source: Literal['home-cooked', 'restaurant', 'takeaway', 'other'] = 'home-cooked'
    recipe_id: int | None = None
    transaction_id: int | None = None
    manual_cost_cents: int | None = Field(default=None, ge=0, le=100_000_000, strict=True)

    @model_validator(mode='after')
    def participants(self):
        if self.ajla_servings > self.servings:
            raise ValueError('Ajla servings cannot exceed total servings')
        return self

class InventoryTrackingInput(Input):
    product_key: str = Field(min_length=1, max_length=120)
    unit: str = Field(min_length=1, max_length=30)
    mode: Literal['quantity', 'until_finished', 'stopped']
    action: Literal['finish', 'undo'] | None = None

class InventoryInput(Input):
    tracking_mode: Literal['quantity', 'until_finished', 'stopped'] = 'quantity'
    name: str = Field(min_length=1, max_length=120)
    product_key: str = Field(default='', max_length=120)
    opening_quantity: Decimal = Field(default=0, ge=0, max_digits=14, decimal_places=4)
    unit: str = Field(default='g', min_length=1, max_length=30)
    start_date: date
    archived: bool = False

