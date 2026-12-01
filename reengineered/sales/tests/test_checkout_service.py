from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from discounts.models import Discount
from inventory.models import Category, Product
from members.models import Member
from sales.services import CheckoutService


class CheckoutServiceTests(TestCase):
    def setUp(self):
        clothing = Category.objects.create(code="CLO", name="Clothing")
        mugs = Category.objects.create(code="MUG", name="Mugs")
        self.clo = Product.objects.create(code="CLO/1", category=clothing, name="Jumper", price=Decimal("21.45"), barcode=101, quantity=10, threshold=2)
        self.mug = Product.objects.create(code="MUG/1", category=mugs, name="Mug", price=Decimal("10.25"), barcode=102, quantity=10)
        self.member = Member.objects.create(member_id="M1", name="Member", loyalty_points=150, has_purchased=True)
        self.service = CheckoutService()

    def discount(self, code, percent, applies=Discount.AppliesTo.MEMBER, start=None, days=None):
        return Discount.objects.create(code=code, percent=Decimal(percent), applies_to=applies, start_date=start, period_days=days)

    def test_subtotal_discount_payment_earned_and_stock_are_orchestrated(self):
        self.discount("MEMBER_SUBSEQ", "10")
        result = self.service.complete({"CLO/1": 2, "MUG/1": 3}, "M1", "66.28", 0, date(2026, 12, 1))
        self.assertEqual((result["subtotal"], result["discount_amount"], result["total"]),
                         (Decimal("73.65"), Decimal("7.37"), Decimal("66.28")))
        self.assertEqual(result["earned"], 7)
        self.assertEqual(result["sale"].lines.count(), 2)
        self.assertEqual((Product.objects.get(pk=self.clo.pk).quantity, Product.objects.get(pk=self.mug.pk).quantity), (8, 7))

    def test_first_purchase_gets_member_first_discount(self):
        first = Member.objects.create(member_id="M2", name="New")
        self.discount("MEMBER_FIRST", "20")
        result = self.service.complete({"MUG/1": 1}, "M2", "8.20", 0, date(2026, 12, 1))
        self.assertEqual(result["total"], Decimal("8.20"))
        first.refresh_from_db()
        self.assertTrue(first.has_purchased)

    def test_public_customer_does_not_get_member_discount(self):
        self.discount("MEMBER_SUBSEQ", "10")
        result = self.service.complete({"MUG/1": 1}, None, "10.25", 0, date(2026, 12, 1))
        self.assertIsNone(result["discount"])

    def test_discount_period_includes_last_day(self):
        self.discount("PROMO", "15", Discount.AppliesTo.ALL, date(2014, 2, 1), 7)
        self.assertEqual(self.service.complete({"MUG/1": 1}, None, "8.72", 0, date(2014, 2, 8))["total"], Decimal("8.71"))
        with self.assertRaises(ValidationError):
            self.service.complete({"MUG/1": 1}, None, "8.72", 0, date(2014, 2, 9))

    def test_stock_limit_is_checked_before_sale(self):
        with self.assertRaisesMessage(ValidationError, "Exceeded inventory quantity."):
            self.service.complete({"CLO/1": 11}, "M1", "300", 0)

    def test_repeated_scans_merge_into_one_sale_line_and_check_cumulative_stock(self):
        result = self.service.complete([("MUG/1", 2), ("MUG/1", 3)], None, "51.25", 0)
        self.assertEqual(result["sale"].lines.count(), 1)
        self.assertEqual(result["sale"].lines.get().quantity, 5)
        with self.assertRaisesMessage(ValidationError, "Exceeded inventory quantity."):
            self.service.complete([("MUG/1", 6), ("MUG/1", 5)], None, "200", 0)

    def test_payment_plus_redemption_must_cover_total_and_points_are_capped(self):
        with self.assertRaisesMessage(ValidationError, "Insufficient Amount"):
            self.service.complete({"MUG/1": 1}, "M1", "0", 0)
        with self.assertRaises(ValidationError):
            self.service.complete({"MUG/1": 1}, "M1", "10.25", 3)

    def test_new_member_earns_points_and_redeems_balance(self):
        new = Member.objects.create(member_id="M3", name="New")
        result = self.service.complete({"MUG/1": 1}, "M3", "10.25", 0)
        new.refresh_from_db()
        self.assertEqual((result["earned"], new.loyalty_points, new.has_purchased), (1, 1, True))

    def test_payment_rejects_fractional_cent_and_negative_values(self):
        for amount in ("-1", "1.001", "1.000"):
            with self.assertRaises(ValidationError):
                self.service.complete({"MUG/1": 1}, None, amount, 0)

    def test_after_sale_understock_alert_observes_product_stock(self):
        result = self.service.complete({"CLO/1": 8}, None, "171.60", 0)
        self.assertEqual(Product.objects.get(pk=self.clo.pk).quantity, 2)
        self.assertEqual([product.code for product in result["understock"]], ["CLO/1"])
