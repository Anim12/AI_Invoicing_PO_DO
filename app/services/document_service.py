from datetime import datetime
from zoneinfo import ZoneInfo
from sqlalchemy.orm import Session
from app.models.entities import Cart, CartItem, Document, DocumentLine, DocumentSequence, InventoryItem
from app.services.pricing_service import calculate_totals

VALID_TRANSITIONS = {"draft": {"reviewed"}, "reviewed": {"approved"}, "approved": {"issued"}}


class DocumentService:
    def __init__(self, db: Session, organization_id: int):
        self.db = db
        self.organization_id = organization_id

    def create_draft(self, cart_id: int, document_type: str, notes: str | None = None):
        cart = self.db.query(Cart).filter_by(id=cart_id, organization_id=self.organization_id, active=True).first()
        if not cart:
            raise ValueError("Cart not found")
        cart_items = self.db.query(CartItem).filter_by(cart_id=cart.id, organization_id=self.organization_id).all()
        if not cart_items:
            raise ValueError("Cart is empty")
        lines = []
        document = Document(organization_id=self.organization_id, cart_id=cart.id, document_type=document_type, state="draft", notes=notes)
        self.db.add(document)
        self.db.flush()
        for cart_item in cart_items:
            item = self.db.query(InventoryItem).filter_by(id=cart_item.inventory_item_id, organization_id=self.organization_id).one()
            quantity = cart_item.quantity
            price = cart_item.price_snapshot
            subtotal, tax, total = calculate_totals([(quantity, price, item.tax_code)])
            document_line = DocumentLine(organization_id=self.organization_id, document_id=document.id, sku=item.sku, name=item.name, quantity=quantity, unit_price=price, tax_amount=tax, line_total=total)
            self.db.add(document_line)
            lines.append((quantity, price, item.tax_code))
        subtotal, tax, grand = calculate_totals(lines)
        document.subtotal, document.tax_total, document.grand_total = subtotal, tax, grand
        self.db.commit()
        self.db.refresh(document)
        return document

    def transition(self, document_id: int, next_state: str, idempotency_key: str | None = None):
        document = self.db.query(Document).filter_by(id=document_id, organization_id=self.organization_id).with_for_update().first()
        if not document:
            raise ValueError("Document not found")
        if next_state == "reviewed" and document.state != "draft":
            raise ValueError("Only draft documents can be reviewed")
        if next_state == "approved" and document.state != "reviewed":
            raise ValueError("Only reviewed documents can be approved")
        if next_state == "issued":
            if document.state != "approved":
                raise ValueError("Only approved documents can be issued")
            if document.document_number:
                return document
            now = datetime.now(ZoneInfo("Asia/Kolkata"))
            issue_date = now.strftime("%d%m%Y")
            sequence = self.db.query(DocumentSequence).filter_by(organization_id=self.organization_id, document_type=document.document_type, issue_date=issue_date).with_for_update().first()
            if not sequence:
                sequence = DocumentSequence(organization_id=self.organization_id, document_type=document.document_type, issue_date=issue_date, running_number=0)
                self.db.add(sequence)
                self.db.flush()
            sequence.running_number += 1
            prefix = {"po": "PO", "do": "DO", "invoice": "INV"}.get(document.document_type, document.document_type.upper())
            document.document_number = f"{prefix}-{issue_date}-{sequence.running_number:04d}"
            document.running_number = sequence.running_number
            document.issue_date = issue_date
            document.issued_at = now
            document.state = "issued"
        else:
            allowed = VALID_TRANSITIONS.get(document.state, set())
            if next_state not in allowed:
                raise ValueError(f"Invalid transition from {document.state} to {next_state}")
            document.state = next_state
        self.db.commit()
        self.db.refresh(document)
        return document
