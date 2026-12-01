from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class LoyaltyPolicy:
    redemption_value: Decimal = Decimal("5.00")
    dollars_per_point: Decimal = Decimal("10.00")


_policy = None


def loyalty_policy():
    """Return the one shared settings policy (Singleton)."""
    global _policy
    if _policy is None:
        from django.conf import settings
        _policy = LoyaltyPolicy(
            Decimal(str(getattr(settings, "LOYALTY_REDEMPTION_VALUE", "5.00"))),
            Decimal(str(getattr(settings, "LOYALTY_DOLLARS_PER_POINT", "10.00"))),
        )
    return _policy
