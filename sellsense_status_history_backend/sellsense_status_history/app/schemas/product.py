import re
from typing import Optional, Any, Literal
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


SUPPORTED_MARKETPLACES = {
    "US", "CA", "MX", "BR", "UK", "DE", "FR", "IT", "ES",
    "NL", "SE", "PL", "BE", "IE", "TR", "AE", "SA", "IN",
    "JP", "AU", "SG", "EG"
}

ProductStatus = Literal["draft", "active", "inactive"]


def validate_asin(value):
    if value is None:
        return None

    value = value.strip().upper()

    if value == "":
        return None

    if not re.fullmatch(r"[A-Z0-9]{10}", value):
        raise ValueError("ASIN must contain exactly 10 letters or numbers.")

    return value


def validate_marketplace(value):
    if value is None:
        return None

    value = value.strip().upper()

    if value not in SUPPORTED_MARKETPLACES:
        raise ValueError(
            "Unsupported marketplace. Supported values: "
            f"{', '.join(sorted(SUPPORTED_MARKETPLACES))}"
        )

    return value


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    asin: Optional[str] = Field(default=None, max_length=20)
    marketplace: str = Field(..., min_length=2, max_length=10)
    title: Optional[str] = None
    description: Optional[str] = None
    bullet_points: Optional[str] = None
    target_keywords: Optional[str] = None
    source_type: str = "manual"
    status: ProductStatus = "draft"

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Product name cannot be empty.")
        return value

    @field_validator("asin", mode="before")
    @classmethod
    def validate_product_asin(cls, value):
        return validate_asin(value)

    @field_validator("marketplace", mode="before")
    @classmethod
    def validate_product_marketplace(cls, value):
        return validate_marketplace(value)


class ProductResponse(BaseModel):
    id: int
    name: str
    asin: Optional[str]
    marketplace: str
    title: Optional[str]
    description: Optional[str]
    bullet_points: Optional[str]
    target_keywords: Optional[str]
    source_type: str
    status: ProductStatus
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    asin: Optional[str] = Field(default=None, max_length=20)
    marketplace: Optional[str] = Field(default=None, min_length=2, max_length=10)
    title: Optional[str] = None
    description: Optional[str] = None
    bullet_points: Optional[str] = None
    target_keywords: Optional[str] = None
    source_type: Optional[str] = None
    status: Optional[ProductStatus] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Product name cannot be empty.")
        return value

    @field_validator("asin", mode="before")
    @classmethod
    def validate_product_asin(cls, value):
        return validate_asin(value)

    @field_validator("marketplace", mode="before")
    @classmethod
    def validate_product_marketplace(cls, value):
        return validate_marketplace(value)


class ProductStatusUpdate(BaseModel):
    status: ProductStatus


class ProductHistoryResponse(BaseModel):
    id: int
    product_id: int
    product_name: str
    action: str
    changes: Optional[dict[str, Any]]
    created_at: Optional[datetime]

    class Config:
        from_attributes = True


class ProductBulkImportRequest(BaseModel):
    products: list[dict[str, Any]] = Field(..., min_length=1, max_length=1000)


class ProductBulkImportError(BaseModel):
    row: int
    reason: str


class ProductBulkImportResponse(BaseModel):
    total: int
    created: int
    duplicates: int
    invalid: int
    errors: list[ProductBulkImportError]
