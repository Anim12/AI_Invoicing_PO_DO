from sqlalchemy.orm import Session
from app.models.entities import InventoryItem


class InventoryService:
    def __init__(self, db: Session, organization_id: int):
        self.db = db
        self.organization_id = organization_id

    def list(self):
        return self.db.query(InventoryItem).filter_by(organization_id=self.organization_id, active=True).all()

    def create(self, data):
        item = InventoryItem(organization_id=self.organization_id, **data.model_dump())
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        return item
