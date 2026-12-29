from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    UniqueConstraint,
    JSON,
)
from sqlalchemy.sql import func

from app.database.connection import Base


class Product(Base):
    __tablename__ = "products"

    __table_args__ = (
        UniqueConstraint(
            "asin",
            "marketplace",
            name="uq_product_asin_marketplace"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    asin = Column(String(20), nullable=True, index=True)
    marketplace = Column(String(10), nullable=False)

    title = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    bullet_points = Column(Text, nullable=True)
    target_keywords = Column(Text, nullable=True)

    source_type = Column(String(20), nullable=False, default="manual")

    # Business status: draft, active, or inactive.
    status = Column(String(20), nullable=False, default="draft", server_default="draft")

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )


class ProductHistory(Base):
    __tablename__ = "product_history"

    id = Column(Integer, primary_key=True, index=True)

    # Intentionally no foreign key: history must remain after product deletion.
    product_id = Column(Integer, nullable=False, index=True)
    product_name = Column(String(255), nullable=False)

    action = Column(String(30), nullable=False)
    changes = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
