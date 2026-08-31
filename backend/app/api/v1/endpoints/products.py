"""Product master data and per-product quality roll-ups."""

from __future__ import annotations

from sqlalchemy import select

from fastapi import APIRouter, status

from app.api.deps import DbSession, WindowHours
from app.core.exceptions import NotFoundError, ValidationError
from app.models import Product
from app.schemas.common import Message
from app.schemas.product import ProductCreate, ProductOut, ProductQuality, ProductUpdate
from app.services.registry_service import get_registry
from app.services import analytics_service
from app.utils.stats import sigma_level

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=list[ProductOut], summary="List products")
def list_products(db: DbSession) -> list:
    return list(db.scalars(select(Product).order_by(Product.product_code)))


@router.get("/quality", response_model=list[ProductQuality],
            summary="Defect rate and process sigma by product")
def product_quality(db: DbSession, hours: WindowHours) -> list[dict]:
    names = {p.product_code: p.name for p in db.scalars(select(Product))}
    out = []
    for row in analytics_service.by_product(db, hours):
        out.append({
            "product_code": row["key"],
            "name": names.get(row["key"], row["key"]),
            "inspected": row["inspected"],
            "defects": row["defects"],
            "defect_rate": row["defect_rate"],
            "mean_risk": 0.0,
            "sigma_level": sigma_level(row["defect_rate"]),
        })
    return out


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED,
             summary="Register a product")
def create_product(payload: ProductCreate, db: DbSession):
    if db.scalar(select(Product).where(Product.product_code == payload.product_code)):
        raise ValidationError(f"Product '{payload.product_code}' already exists.")
    product = Product(**payload.model_dump())
    db.add(product)
    db.flush()
    get_registry().refresh(db)
    return product


@router.put("/{product_code}", response_model=ProductOut, summary="Update a product")
def update_product(product_code: str, payload: ProductUpdate, db: DbSession):
    product = db.scalar(select(Product).where(Product.product_code == product_code))
    if product is None:
        raise NotFoundError(f"Product '{product_code}' not found.")
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(product, key, value)
    db.flush()
    get_registry().refresh(db)
    return product


@router.delete("/{product_code}", response_model=Message, summary="Remove a product")
def delete_product(product_code: str, db: DbSession) -> dict:
    product = db.scalar(select(Product).where(Product.product_code == product_code))
    if product is None:
        raise NotFoundError(f"Product '{product_code}' not found.")
    db.delete(product)
    db.flush()
    get_registry().refresh(db)
    return {"message": f"Product '{product_code}' removed."}
