from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models


class Discount(models.Model):
    """A promotion that takes a percentage off a sale.

    Data restructuring (DS-5): ``Discounts.dat`` wrote the word ``ALWAYS`` in
    the date column and again in the number-of-days column, and used the
    letters ``M`` / ``A`` as a flag. In memory the same ideas became ``null``
    and ``-1`` (Discount.java:50, DiscountManager.java:36-39). Here:

    * "no start date" and "no end" are NULL, the database's own word for
      "no value", so the date column only ever holds dates;
    * the M/A flag is a named choice.

    Whether a discount applies to a given customer today is a business rule
    (BR-07 to BR-09) and lives in the discount service, not in this table.
    """

    class AppliesTo(models.TextChoices):
        MEMBER = "MEMBER", "Members only"
        ALL = "ALL", "All customers"

    code = models.CharField(max_length=30, primary_key=True)
    description = models.CharField(max_length=255, blank=True)
    start_date = models.DateField(null=True, blank=True)             # NULL = legacy ALWAYS
    period_days = models.PositiveIntegerField(null=True, blank=True)  # NULL = legacy ALWAYS (open-ended)
    percent = models.DecimalField(max_digits=5, decimal_places=2)
    applies_to = models.CharField(max_length=6, choices=AppliesTo.choices, default=AppliesTo.ALL)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(percent__gte=0) & models.Q(percent__lte=100),
                name="discount_percent_between_0_and_100"),
            models.CheckConstraint(
                condition=models.Q(applies_to__in=["MEMBER", "ALL"]),
                name="discount_applies_to_valid"),
        ]

    def __str__(self) -> str:
        return f"{self.code} ({self.percent}%)"

    def clean(self):
        self.code = (self.code or "").strip().upper()   # legacy upper-cased the code (Discount.java:22)
        self.description = (self.description or "").strip()
        if not self.code:
            raise ValidationError("Discount code is blank")
        if self.percent is None or not (Decimal("0") <= self.percent <= Decimal("100")):
            raise ValidationError("Discount percent must be between 0 and 100")
        if self.applies_to not in self.AppliesTo.values:
            raise ValidationError("Discount must apply to MEMBER or ALL")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    @property
    def is_member_only(self) -> bool:
        return self.applies_to == self.AppliesTo.MEMBER
