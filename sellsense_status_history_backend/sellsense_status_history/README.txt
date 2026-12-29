SellSense AI — Product Status & History backend update

1. BACK UP backend/sellsense.db before changing the backend.
2. Replace:
   app/models/product.py
   app/schemas/product.py
   app/api/products.py
3. Update app/models/__init__.py so ProductHistory is imported and registered:
       from app.models.product import Product, ProductHistory
   Keep any other existing imports in that file.
4. Copy migrations/add_product_status_history.py into backend/migrations/.
5. From the backend directory, with the virtual environment active, run:
       python migrations/add_product_status_history.py
6. Start/restart:
       uvicorn app.main:app --reload

Important:
- Do not delete sellsense.db.
- Existing products are assigned status "draft" by the migration.
- History is recorded for new product creation, imports, edits, status changes, and deletion.
- Deletion history is retained even after the product row is deleted.
- Frontend changes are a separate next step.
