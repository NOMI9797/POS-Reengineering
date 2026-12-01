from django.core.exceptions import ValidationError
from django.db import models

from inventory.models import Category


class Vendor(models.Model):
    """A supplier.

    Data restructuring (DS-4): the legacy system had one ``Vendors<CAT>.dat``
    file per category and read the category out of the *file name*
    (VendorManager.java:40). The same four vendors were typed into all five
    files, so every vendor name and description was stored five times. Here a
    vendor is stored once and the categories it supplies are rows in
    ``VendorCategory``.
    """

    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True)
    categories = models.ManyToManyField(Category, through="VendorCategory", related_name="vendors")

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def clean(self):
        self.name = (self.name or "").strip()
        self.description = (self.description or "").strip()
        if not self.name:
            raise ValidationError("Vendor name is blank")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class VendorCategory(models.Model):
    """Link table: this vendor supplies this category (many-to-many).

    ``position`` keeps the order of the lines inside the legacy file. The
    legacy code handed out the vendors of a category as a list in file order
    (VendorManager.java:47-62), so the order is data and must not be lost.
    """

    vendor = models.ForeignKey(Vendor, on_delete=models.CASCADE, related_name="links")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="vendor_links")
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["category_id", "position", "id"]
        verbose_name_plural = "vendor categories"
        constraints = [
            models.UniqueConstraint(fields=["vendor", "category"], name="vendor_category_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.vendor} -> {self.category_id}"
