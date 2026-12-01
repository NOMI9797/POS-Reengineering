import re

from django.core.exceptions import ValidationError
from django.db import models

from core.money import Money

CATEGORY_CODE = re.compile(r"^[A-Z]{3}$")


class Category(models.Model):
    """Product category identified by a three-letter code (e.g. CLO, MUG).

    Refactoring A2 (Remove Setting Method + move validation into the entity):
    legacy Category was built half-empty (id = null, requestedId = input) and
    CategoryManager validated it in two different ways before calling setId()
    (CategoryManager.java:36-47 vs 62-77). Lookups upper-cased the code but
    storage did not, so a lower-case code could never be found again (L-04).
    Here the code is normalised and validated by the entity itself, and every
    save goes through that check.
    """

    code = models.CharField(max_length=3, primary_key=True)
    name = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["code"]
        verbose_name_plural = "categories"

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"

    def clean(self):
        self.code = (self.code or "").strip().upper()
        self.name = (self.name or "").strip()
        if not self.code:
            raise ValidationError("Category ID is blank, please input again")
        if not CATEGORY_CODE.match(self.code):
            raise ValidationError("Category ID must be three letter code")

    def save(self, *args, **kwargs):
        self.clean()  # an invalid category can never reach the database
        super().save(*args, **kwargs)


PRODUCT_CODE = re.compile(r"^([A-Z]{3})/([1-9][0-9]*)$")


class Product(models.Model):
    """A sellable item with its stock level.

    Data restructuring (DS-3, DS-8): in ``Products.dat`` the only link from a
    product to its category was the text before the slash in the id
    (``CLO/1``), which ProductManager.load() split apart on every start
    (ProductManager.java:66-68). The category is now a real foreign key that
    the database enforces. ``code`` is kept as the unique business key the
    storekeeper sees, and clean() guarantees its prefix agrees with the
    foreign key, so the two can never disagree.

    Every column has a type and a constraint; the legacy file had neither
    (a non-numeric quantity silently became 0, Util.parseIntOrDefault).
    """

    code = models.CharField(max_length=12, unique=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=255, blank=True)
    quantity = models.PositiveIntegerField(default=0)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    barcode = models.PositiveBigIntegerField(unique=True)
    threshold = models.PositiveIntegerField(default=0)
    order_quantity = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["category_id", "id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gte=0), name="product_price_not_negative"),
        ]

    def __str__(self) -> str:
        # display only: the storage format is the table definition above (refactoring B2)
        return f"{self.code} {self.name}"

    def clean(self):
        self.code = (self.code or "").strip().upper()
        self.name = (self.name or "").strip()
        self.description = (self.description or "").strip()
        if self.category_id is None:
            raise ValidationError("Category is not valid")
        match = PRODUCT_CODE.match(self.code)
        if not match:
            raise ValidationError(f"Product ID '{self.code}' must look like CLO/1")
        if match.group(1) != self.category_id:
            raise ValidationError(
                f"Product ID '{self.code}' does not belong to category {self.category_id}")
        if self.price is None or self.price < 0:
            raise ValidationError("Price cannot be negative")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    # --- queries --------------------------------------------------------

    @property
    def sequence(self) -> int:
        """The number after the slash: 3 for ``MUG/3`` (used for BR-04 numbering)."""
        return int(self.code.split("/")[1])

    @property
    def unit_price(self) -> Money:
        return Money(self.price)

    @property
    def is_understock(self) -> bool:
        """BR-05: understock when quantity <= threshold (Product.java:49)."""
        return self.quantity <= self.threshold
