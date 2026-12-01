from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from discounts.models import Discount
from discounts.repositories import DiscountRepository
from discounts.rules import AllCustomersRule, FirstPurchaseRule, SubsequentPurchaseRule

RULES = (AllCustomersRule(), FirstPurchaseRule(), SubsequentPurchaseRule())


def eligible_discounts(member, on, repository=None):
    repository = repository or DiscountRepository()
    return [d for d in repository.all() if any(rule.eligible(d, member, on) for rule in RULES)]


def best_discount(member, on, repository=None):
    choices = eligible_discounts(member, on, repository)
    return max(choices, key=lambda d: d.percent, default=None)


def add_discount(code, description, start_date, period_days, percent, applies_to="ALL", repository=None):
    repository = repository or DiscountRepository()
    try:
        percent = Decimal(str(percent))
    except InvalidOperation as exc:
        raise ValidationError("Discount percent must be a valid number") from exc
    discount = Discount(code=code, description=description, start_date=start_date,
                        period_days=period_days, percent=percent, applies_to=applies_to)
    discount.clean()
    if repository.exists(discount.code):
        raise ValidationError(f"Discount {discount.code} already existed")
    return repository.save(discount)
