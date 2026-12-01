from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from discounts.models import Discount
from discounts.services import add_discount, best_discount
from members.models import Member


class DiscountServiceTests(TestCase):
    def setUp(self):
        self.member = Member.objects.create(member_id="M-1", name="Member", has_purchased=True)

    def test_best_discount_selects_highest_eligible_percentage(self):
        Discount.objects.create(code="LOW", percent=Decimal("5"), applies_to=Discount.AppliesTo.ALL)
        Discount.objects.create(code="HIGH", percent=Decimal("15"), applies_to=Discount.AppliesTo.ALL)
        self.assertEqual(best_discount(None, date(2026, 12, 1)).code, "HIGH")

    def test_member_subsequent_rule_excludes_first_purchase_only_offer(self):
        Discount.objects.create(code="MEMBER_FIRST", percent=Decimal("20"), applies_to=Discount.AppliesTo.MEMBER)
        self.assertIsNone(best_discount(self.member, date(2026, 12, 1)))

    def test_duplicate_discount_code_is_reported(self):
        add_discount("SAVE", "Save", None, None, "5", "ALL")
        with self.assertRaisesMessage(ValidationError, "Discount SAVE already existed"):
            add_discount("save", "Duplicate", None, None, "5", "ALL")
