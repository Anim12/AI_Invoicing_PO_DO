from decimal import Decimal
from pydantic import BaseModel, Field


class InventoryItemCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    stock_quantity: int = Field(ge=0)
    unit_price: Decimal = Field(ge=0)
    tax_code: str = "STANDARD"


class InventoryItemOut(InventoryItemCreate):
    id: int
    active: bool


class CartItemInput(BaseModel):
    inventory_item_id: int
    quantity: int = Field(gt=0)


class DocumentOut(BaseModel):
    id: int
    document_type: str
    state: str
    document_number: str | None
    subtotal: Decimal
    tax_total: Decimal
    grand_total: Decimal
    notes: str | None
