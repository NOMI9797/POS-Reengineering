"""Data access for categories and products (refactoring B1).

Replaces the file handling inside legacy CategoryManager and ProductManager
(``load()``, ``store()``, ``categoryMap``, ``productMap``, ``barcodeMap``,
``maxSubIdMap``, ``understockProductList``). Those five in-memory indexes are
now questions the database answers.
"""
from __future__ import annotations

from django.db.models import F

from core.repository import Repository
from inventory.models import Category, Product


class CategoryRepository(Repository[Category]):
    model = Category
    key = "code"

    def _normalise(self, key):
        # lookups are case-insensitive, as in legacy CategoryManager.getCategory
        return (key or "").strip().upper()


class ProductRepository(Repository[Product]):
    model = Product
    key = "code"

    def _normalise(self, key):
        return (key or "").strip().upper()

    def get_by_barcode(self, barcode: int) -> Product | None:
        """Legacy ``barcodeMap`` (the checkout scans a barcode)."""
        return Product.objects.filter(barcode=barcode).first()

    def barcode_exists(self, barcode: int) -> bool:
        return Product.objects.filter(barcode=barcode).exists()

    def for_category(self, category_code: str) -> list[Product]:
        return list(Product.objects.filter(category_id=self._normalise(category_code)))

    def understock(self) -> list[Product]:
        """Legacy ``understockProductList``: quantity <= threshold (BR-05)."""
        return list(Product.objects.filter(quantity__lte=F("threshold")))

    def next_code(self, category: Category) -> str:
        """BR-04: ``<category>/<highest number in that category + 1>``.

        Legacy kept the highest number per category in ``maxSubIdMap``
        (ProductManager.java:101-103); here it is read from the rows.
        """
        highest = max((p.sequence for p in Product.objects.filter(category=category)), default=0)
        return f"{category.code}/{highest + 1}"
