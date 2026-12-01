from django.core.exceptions import ValidationError
from django.db import models

from core.money import Money
from discounts.models import Discount
from inventory.models import Product
from members.models import Member


class Sale(models.Model):
    """One completed checkout: the facts that are true for the whole sale.

    Data restructuring:

    * DS-1: ``Transactions.dat`` had one line per product sold and repeated
      the member id and the date on every line of the same sale. Those two
      facts depend on the sale, not on the product, so they live here once
      and the products move to ``SaleLine``.
    * DS-6: a walk-in customer was written as the fake member id ``PUBLIC``.
      Now ``member`` is simply NULL, and a real foreign key otherwise.
    * DS-2: the discount, the points and the payment were never written to
      the file. They have columns now. For the sales migrated from the legacy
      file they stay NULL, because that information does not exist.

    ``id`` keeps the legacy transaction number; new sales get max + 1 (BR-15).
    """

    date = models.DateField()
    member = models.ForeignKey(
        Member, null=True, blank=True, on_delete=models.PROTECT, related_name="sales")
    discount = models.ForeignKey(
        Discount, null=True, blank=True, on_delete=models.PROTECT,
        related_name="sales", db_column="discount_code")
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    points_redeemed = models.PositiveIntegerField(null=True, blank=True)
    points_earned = models.PositiveIntegerField(null=True, blank=True)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(discount_amount__isnull=True) | models.Q(discount_amount__gte=0),
                name="sale_discount_amount_not_negative"),
            models.CheckConstraint(
                condition=models.Q(amount_paid__isnull=True) | models.Q(amount_paid__gte=0),
                name="sale_amount_paid_not_negative"),
        ]

    def __str__(self) -> str:
        return f"Sale {self.pk} on {self.date}"

    @property
    def is_public(self) -> bool:
        """True for a walk-in customer (legacy ``PUBLIC``)."""
        return self.member_id is None

    @property
    def subtotal(self) -> Money:
        """BR-11: sum of quantity x unit price over the lines."""
        return sum((line.line_total for line in self.lines.all()), Money.ZERO)


class SaleLine(models.Model):
    """One product inside a sale.

    ``unit_price`` is the price charged at the time of the sale (DS-2). The
    legacy file did not store it, so a later price change silently rewrote
    the value of every past sale. A product appears at most once per sale,
    because checkout merges repeated scans into one line (BR-10).
    """

    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="sale_lines")
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ["sale_id", "id"]
        constraints = [
            models.UniqueConstraint(fields=["sale", "product"], name="sale_line_one_row_per_product"),
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="sale_line_quantity_positive"),
            models.CheckConstraint(condition=models.Q(unit_price__gte=0), name="sale_line_unit_price_not_negative"),
        ]

    def __str__(self) -> str:
        return f"{self.quantity} x {self.product.code}"

    def clean(self):
        if not self.quantity or self.quantity < 1:
            raise ValidationError("Quantity must be at least 1")
        if self.unit_price is None or self.unit_price < 0:
            raise ValidationError("Unit price cannot be negative")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    @property
    def line_total(self) -> Money:
        return Money(self.unit_price).times(self.quantity)
