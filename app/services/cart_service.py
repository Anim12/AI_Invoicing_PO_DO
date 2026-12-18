from sqlalchemy import and_
from sqlalchemy.orm import Session
from app.models.entities import Cart, CartItem, InventoryItem


class CartService:
    def __init__(self, db: Session, organization_id: int):
        self.db = db
        self.organization_id = organization_id

    def get_or_create(self, cart_id: int | None = None):
        cart = None
        if cart_id:
            cart = self.db.query(Cart).filter_by(id=cart_id, organization_id=self.organization_id, active=True).first()
        if not cart:
            cart = Cart(organization_id=self.organization_id)
            self.db.add(cart)
            self.db.commit()
            self.db.refresh(cart)
        return cart

    def add_item(self, cart: Cart, inventory_item_id: int, quantity: int):
        item = self.db.query(InventoryItem).filter_by(id=inventory_item_id, organization_id=self.organization_id, active=True).with_for_update().first()
        if not item:
            raise ValueError("Inventory item not found")
        if item.stock_quantity < quantity:
            raise ValueError("Insufficient stock")
        existing = self.db.query(CartItem).filter(and_(CartItem.cart_id == cart.id, CartItem.inventory_item_id == inventory_item_id)).first()
        if existing:
            existing.quantity += quantity
            existing.price_snapshot = item.unit_price
        else:
            existing = CartItem(organization_id=self.organization_id, cart_id=cart.id, inventory_item_id=item.id, quantity=quantity, price_snapshot=item.unit_price)
            self.db.add(existing)
        self.db.commit()
        self.db.refresh(existing)
        return existing
