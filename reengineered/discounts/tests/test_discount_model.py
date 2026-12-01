"""Phase 5: the discount table (data smell DS-5: ALWAYS, -1 and M/A)."""
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from discounts.models import Discount
from discounts.repositories import DiscountRepository


class DiscountRulesTests(TestCase):

    def test_open_ended_member_discount_uses_null_not_the_word_always(self):
        Discount(code="MEMBER_FIRST", description="First purchase by member",
                 percent=Decimal("20"), applies_to=Discount.AppliesTo.MEMBER).save()
        discount = Discount.objects.get(code="MEMBER_FIRST")
        self.assertIsNone(discount.start_date)
        self.assertIsNone(discount.period_days)
        self.assertTrue(discount.is_member_only)

    def test_dated_discount_for_all_customers(self):
        Discount(code="CENTENARY", start_date=date(2014, 1, 1), period_days=365,
                 percent=Decimal("15"), applies_to=Discount.AppliesTo.ALL).save()
        discount = Discount.objects.get(code="CENTENARY")
        self.assertEqual((discount.start_date, discount.period_days), (date(2014, 1, 1), 365))
        self.assertFalse(discount.is_member_only)

    def test_code_is_upper_cased_like_legacy(self):
        # Discount.java:22
        Discount(code=" summer ", percent=Decimal("5")).save()
        self.assertTrue(Discount.objects.filter(code="SUMMER").exists())

    def test_blank_code_is_rejected(self):
        with self.assertRaisesMessage(ValidationError, "Discount code is blank"):
            Discount(code="  ", percent=Decimal("5")).save()

    def test_percent_outside_0_to_100_is_rejected(self):
        # deviation D-B2: legacy accepted any number, which could make a total negative
        for bad in [Decimal("-1"), Decimal("100.01")]:
            with self.assertRaisesMessage(ValidationError, "between 0 and 100"):
                Discount(code="BAD", percent=bad).save()

    def test_the_database_itself_refuses_a_bad_percent(self):
        Discount(code="OK", percent=Decimal("10")).save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Discount.objects.filter(code="OK").update(percent=Decimal("150"))

    def test_applies_to_must_be_member_or_all(self):
        with self.assertRaisesMessage(ValidationError, "MEMBER or ALL"):
            Discount(code="BAD", percent=Decimal("5"), applies_to="M").save()


class DiscountRepositoryTests(TestCase):

    def test_save_find_exists(self):
        repository = DiscountRepository()
        repository.save(Discount(code="CENTENARY", percent=Decimal("15")))
        self.assertEqual(repository.get("centenary").percent, Decimal("15.00"))
        self.assertTrue(repository.exists("Centenary"))
        self.assertFalse(repository.exists("NOPE"))
        self.assertEqual(repository.count(), 1)
