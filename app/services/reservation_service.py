from sqlalchemy.orm import Session
from app.models.entities import Cart, CartItem, Reservation, InventoryItem


class ReservationService:
    def __init__(self, db: Session, organization_id: int):
        self.db = db
        self.organization_id = organization_id

    def reserve_cart(self, cart_id: int):
        cart = self.db.query(Cart).filter_by(id=cart_id, organization_id=self.organization_id, active=True).with_for_update().first()
        if not cart:
            raise ValueError("Cart not found")
        for cart_item in self.db.query(CartItem).filter_by(cart_id=cart.id, organization_id=self.organization_id).all():
            item = self.db.query(InventoryItem).filter_by(id=cart_item.inventory_item_id, organization_id=self.organization_id).with_for_update().one()
            reserved = sum(r.quantity for r in self.db.query(Reservation).filter_by(cart_id=cart.id, inventory_item_id=item.id, active=True).all())
            if item.stock_quantity - reserved < cart_item.quantity:
                raise ValueError("Insufficient available stock")
            self.db.add(Reservation(organization_id=self.organization_id, cart_id=cart.id, inventory_item_id=item.id, quantity=cart_item.quantity, active=True))
        self.db.commit()
        return {"reserved": True, "cart_id": cart.id}
