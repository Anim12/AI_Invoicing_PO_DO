from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.llm_connection import create_llm_client
from app.models.entities import Cart, Document
from app.schemas.common import InventoryItemCreate, CartItemInput, DocumentOut
from app.services.inventory_service import InventoryService
from app.services.cart_service import CartService
from app.services.reservation_service import ReservationService
from app.services.document_service import DocumentService
from app.services.ai_service import AIService
from app.services.pdf_service import PDFService

router = APIRouter(prefix="/api/v1")


def organization_id(x_organization_id: int = Header(1)) -> int:
    return x_organization_id


@router.get("/inventory-items")
def list_inventory(db: Session = Depends(get_db), org_id: int = Depends(organization_id)):
    return InventoryService(db, org_id).list()


@router.post("/inventory-items")
def create_inventory(payload: InventoryItemCreate, db: Session = Depends(get_db), org_id: int = Depends(organization_id)):
    return InventoryService(db, org_id).create(payload)


@router.post("/carts")
def create_cart(db: Session = Depends(get_db), org_id: int = Depends(organization_id)):
    return CartService(db, org_id).get_or_create()


@router.post("/carts/{cart_id}/items")
def add_cart_item(cart_id: int, payload: CartItemInput, db: Session = Depends(get_db), org_id: int = Depends(organization_id)):
    try:
        cart = CartService(db, org_id).get_or_create(cart_id)
        return CartService(db, org_id).add_item(cart, payload.inventory_item_id, payload.quantity)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/carts/{cart_id}/reserve")
def reserve_cart(cart_id: int, db: Session = Depends(get_db), org_id: int = Depends(organization_id)):
    try:
        return ReservationService(db, org_id).reserve_cart(cart_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/carts/{cart_id}/draft/{document_type}", response_model=DocumentOut)
def create_draft(cart_id: int, document_type: str, notes: str | None = None, db: Session = Depends(get_db), org_id: int = Depends(organization_id)):
    if document_type not in {"po", "do", "invoice"}:
        raise HTTPException(status_code=400, detail="document_type must be po, do, or invoice")
    try:
        return DocumentService(db, org_id).create_draft(cart_id, document_type, notes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/documents/{document_id}/review-draft", response_model=DocumentOut)
def review(document_id: int, db: Session = Depends(get_db), org_id: int = Depends(organization_id)):
    try:
        return DocumentService(db, org_id).transition(document_id, "reviewed")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/documents/{document_id}/approve", response_model=DocumentOut)
def approve(document_id: int, db: Session = Depends(get_db), org_id: int = Depends(organization_id)):
    try:
        return DocumentService(db, org_id).transition(document_id, "approved")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/documents/{document_id}/issue", response_model=DocumentOut)
def issue(document_id: int, idempotency_key: str | None = None, db: Session = Depends(get_db), org_id: int = Depends(organization_id)):
    try:
        return DocumentService(db, org_id).transition(document_id, "issued", idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(document_id: int, db: Session = Depends(get_db), org_id: int = Depends(organization_id)):
    document = db.query(Document).filter_by(id=document_id, organization_id=org_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.post("/documents/{document_id}/pdf")
def generate_pdf(document_id: int, db: Session = Depends(get_db), org_id: int = Depends(organization_id)):
    document = db.query(Document).filter_by(id=document_id, organization_id=org_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"preview_path": PDFService().create_preview(document.id)}


@router.post("/ai/document-draft")
async def ai_document_draft(document_type: str, notes: str | None = None):
    return await AIService(create_llm_client()).draft_language(document_type, notes)
