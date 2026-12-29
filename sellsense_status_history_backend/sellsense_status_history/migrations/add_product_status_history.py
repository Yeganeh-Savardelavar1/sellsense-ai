"""
Run from the backend directory:
    python migrations/add_product_status_history.py

This migration is designed for the project's SQLite database. It preserves
existing product rows and is safe to rerun.
"""
from sqlalchemy import inspect, text

from app.database.connection import engine
from app.models.product import Product, ProductHistory  # noqa: F401


def migrate():
    inspector = inspect(engine)
    existing_tables = inspector.get_table_names()

    if "products" not in existing_tables:
        raise RuntimeError(
            "The products table does not exist. Start the backend once first, "
            "then run this migration."
        )

    columns = {column["name"] for column in inspector.get_columns("products")}

    with engine.begin() as connection:
        if "status" not in columns:
            connection.execute(text(
                "ALTER TABLE products "
                "ADD COLUMN status VARCHAR(20) NOT NULL DEFAULT 'draft'"
            ))

        # Create the new history table without altering or deleting products.
        ProductHistory.__table__.create(bind=connection, checkfirst=True)

    print("Migration completed. Existing products were preserved.")
    print("New products will default to status='draft'.")


if __name__ == "__main__":
    migrate()
