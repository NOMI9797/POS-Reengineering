"""Data access for discounts (refactoring B1). Replaces the file handling in
legacy DiscountManager (``load()``, ``store()``, ``discountMap``)."""
from core.repository import Repository
from discounts.models import Discount


class DiscountRepository(Repository[Discount]):
    model = Discount
    key = "code"

    def _normalise(self, key):
        return (key or "").strip().upper()   # legacy upper-cased discount codes
