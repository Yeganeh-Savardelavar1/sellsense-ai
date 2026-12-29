from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from pydantic import ValidationError

from app.database.connection import get_db
from app.models.product import Product, ProductHistory
from app.schemas.product import (
    ProductCreate,
    ProductResponse,
    ProductUpdate,
    ProductStatusUpdate,
    ProductHistoryResponse,
    ProductBulkImportRequest,
    ProductBulkImportResponse,
)

router = APIRouter(prefix="/api/v1/products", tags=["Products"])

TRACKED_FIELDS = (
    "name", "asin", "marketplace", "title", "description",
    "bullet_points", "target_keywords", "source_type", "status"
)


def record_history(db: Session, product: Product, action: str, changes=None):
    db.add(ProductHistory(
        product_id=product.id,
        product_name=product.name,
        action=action,
        changes=changes,
    ))


def get_product_or_404(db: Session, product_id: int) -> Product:
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found.")
    return product


@router.post("/", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(product_data: ProductCreate, db: Session = Depends(get_db)):
    if product_data.asin:
        existing = db.query(Product).filter(
            Product.asin == product_data.asin,
            Product.marketplace == product_data.marketplace
        ).first()
        if existing:
            raise HTTPException(
                status_code=400,
                detail="This ASIN already exists in this marketplace."
            )

    product = Product(**product_data.model_dump())
    db.add(product)
    db.flush()
    record_history(db, product, "created", {
        "status": {"old": None, "new": product.status}
    })
    db.commit()
    db.refresh(product)
    return product


@router.get("/", response_model=list[ProductResponse])
def get_products(db: Session = Depends(get_db)):
    return db.query(Product).order_by(Product.id.desc()).all()


@router.post("/bulk", response_model=ProductBulkImportResponse, status_code=200)
def bulk_import_products(
    import_data: ProductBulkImportRequest,
    db: Session = Depends(get_db)
):
    total = len(import_data.products)
    created = duplicates = invalid = 0
    errors = []
    seen_pairs = set()

    for index, row in enumerate(import_data.products):
        csv_row_number = index + 2
        try:
            row_data = dict(row)
            row_data["source_type"] = "csv"
            product_data = ProductCreate.model_validate(row_data)
        except ValidationError as exc:
            invalid += 1
            first_error = exc.errors()[0]
            field = ".".join(str(part) for part in first_error["loc"])
            reason = first_error["msg"]
            errors.append({
                "row": csv_row_number,
                "reason": f"{field}: {reason}" if field else reason
            })
            continue

        if product_data.asin:
            pair = (product_data.asin, product_data.marketplace)
            if pair in seen_pairs:
                duplicates += 1
                errors.append({
                    "row": csv_row_number,
                    "reason": "Duplicate ASIN and marketplace inside this CSV file."
                })
                continue
            seen_pairs.add(pair)

            existing = db.query(Product).filter(
                Product.asin == product_data.asin,
                Product.marketplace == product_data.marketplace
            ).first()
            if existing:
                duplicates += 1
                errors.append({
                    "row": csv_row_number,
                    "reason": "This ASIN already exists in this marketplace."
                })
                continue

        product = Product(**product_data.model_dump())
        try:
            with db.begin_nested():
                db.add(product)
                db.flush()
                record_history(db, product, "created", {
                    "source_type": {"old": None, "new": "csv"},
                    "status": {"old": None, "new": product.status}
                })
                db.flush()
            created += 1
        except IntegrityError:
            duplicates += 1
            errors.append({
                "row": csv_row_number,
                "reason": "Database constraint conflict. The product may already exist."
            })

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not save imported products.")

    return {
        "total": total,
        "created": created,
        "duplicates": duplicates,
        "invalid": invalid,
        "errors": errors
    }


@router.get("/history", response_model=list[ProductHistoryResponse])
def get_all_product_history(limit: int = 100, db: Session = Depends(get_db)):
    limit = max(1, min(limit, 500))
    return (
        db.query(ProductHistory)
        .order_by(ProductHistory.id.desc())
        .limit(limit)
        .all()
    )


@router.get("/{product_id}/history", response_model=list[ProductHistoryResponse])
def get_product_history(product_id: int, db: Session = Depends(get_db)):
    get_product_or_404(db, product_id)
    return (
        db.query(ProductHistory)
        .filter(ProductHistory.product_id == product_id)
        .order_by(ProductHistory.id.desc())
        .all()
    )


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(product_id: int, db: Session = Depends(get_db)):
    return get_product_or_404(db, product_id)


@router.put("/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int,
    product_data: ProductCreate,
    db: Session = Depends(get_db)
):
    product = get_product_or_404(db, product_id)

    if product_data.asin:
        existing = db.query(Product).filter(
            Product.asin == product_data.asin,
            Product.marketplace == product_data.marketplace,
            Product.id != product_id
        ).first()
        if existing:
            raise HTTPException(
                status_code=400,
                detail="This ASIN already exists in this marketplace."
            )

    updated_data = product_data.model_dump()
    changes = {}
    for field, new_value in updated_data.items():
        old_value = getattr(product, field)
        if old_value != new_value:
            changes[field] = {"old": old_value, "new": new_value}
            setattr(product, field, new_value)

    if changes:
        record_history(db, product, "updated", changes)

    db.commit()
    db.refresh(product)
    return product


@router.patch("/{product_id}", response_model=ProductResponse)
def patch_product(
    product_id: int,
    product_data: ProductUpdate,
    db: Session = Depends(get_db)
):
    product = get_product_or_404(db, product_id)
    update_data = product_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(status_code=400, detail="No fields provided for update.")

    for field in ("name", "marketplace", "source_type", "status"):
        if field in update_data and update_data[field] is None:
            raise HTTPException(status_code=400, detail=f"{field} cannot be null.")

    new_asin = update_data.get("asin", product.asin)
    new_marketplace = update_data.get("marketplace", product.marketplace)

    if new_asin:
        existing = db.query(Product).filter(
            Product.asin == new_asin,
            Product.marketplace == new_marketplace,
            Product.id != product_id
        ).first()
        if existing:
            raise HTTPException(
                status_code=400,
                detail="This ASIN already exists in this marketplace."
            )

    changes = {}
    for field, new_value in update_data.items():
        old_value = getattr(product, field)
        if old_value != new_value:
            changes[field] = {"old": old_value, "new": new_value}
            setattr(product, field, new_value)

    if changes:
        action = "status_changed" if set(changes) == {"status"} else "updated"
        record_history(db, product, action, changes)

    db.commit()
    db.refresh(product)
    return product


@router.patch("/{product_id}/status", response_model=ProductResponse)
def update_product_status(
    product_id: int,
    status_data: ProductStatusUpdate,
    db: Session = Depends(get_db)
):
    product = get_product_or_404(db, product_id)
    old_status = product.status
    if old_status != status_data.status:
        product.status = status_data.status
        record_history(db, product, "status_changed", {
            "status": {"old": old_status, "new": status_data.status}
        })
        db.commit()
        db.refresh(product)
    return product


@router.delete("/{product_id}")
def delete_product(product_id: int, db: Session = Depends(get_db)):
    product = get_product_or_404(db, product_id)
    deleted_name = product.name
    db.add(ProductHistory(
        product_id=product.id,
        product_name=deleted_name,
        action="deleted",
        changes={"deleted": {"old": False, "new": True}},
    ))
    db.delete(product)
    db.commit()
    return {"message": "Product deleted successfully.", "product_id": product_id}
