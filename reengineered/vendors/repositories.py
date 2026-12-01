"""Data access for vendors (refactoring B1). Replaces legacy VendorManager,
which listed the ``data`` folder and read the category from each file name."""
from __future__ import annotations

from core.repository import Repository
from inventory.models import Category
from vendors.models import Vendor, VendorCategory


class VendorRepository(Repository[Vendor]):
    model = Vendor
    key = "name"

    def for_category(self, category_code: str) -> list[Vendor]:
        """Legacy ``getVendorListByCategoryId``: the vendors of a category in file order."""
        code = (category_code or "").strip().upper()
        links = VendorCategory.objects.filter(category_id=code).select_related("vendor")
        return [link.vendor for link in links]

    def is_linked(self, vendor: Vendor, category: Category) -> bool:
        return VendorCategory.objects.filter(vendor=vendor, category=category).exists()

    def link(self, vendor: Vendor, category: Category, position: int = 0) -> VendorCategory:
        """Record that this vendor supplies this category."""
        return VendorCategory.objects.create(vendor=vendor, category=category, position=position)

    def link_count(self) -> int:
        return VendorCategory.objects.count()
