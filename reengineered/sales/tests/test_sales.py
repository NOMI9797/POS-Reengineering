"""Phase 5: sale and sale_line (data smells DS-1, DS-2, DS-6) and the
SaleRepository (refactoring B1), including the fix for legacy defect P1."""
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from core.money import Money
from inventory.models import Category, Product
from members.models import Member
from sales.models import Sale, SaleLine
from sales.repositories import SaleRepository


class SalesTestCase(TestCase):

    def setUp(self):
        self.repository = SaleRepository()
        clo = Category.objects.create(code="CLO", name="Clothing")
        mug = Category.objects.create(code="MUG", name="Mugs")
        sta = Category.objects.create(code="STA", name="Stationary")
        self.jumper = Product.objects.create(code="CLO/1", category=clo, name="Centenary Jumper",
                                             price=Decimal("21.45"), barcode=1234, quantity=315)
        self.mug = Product.objects.create(code="MUG/1", category=mug, name="Centenary Mug",
                                          price=Decimal("10.25"), barcode=9876, quantity=525)
        self.pen = Product.objects.create(code="STA/1", category=sta, name="NUS Pen",
                                          price=Decimal("5.75"), barcode=123459876, quantity=768)
        self.yan = Member.objects.create(member_id="F42563743156", name="Yan Martel",
                                         loyalty_points=150, has_purchased=True)

    def line(self, product, quantity):
        return SaleLine(product=product, quantity=quantity, unit_price=product.price)

    def add_legacy_sale_1(self):
        return self.repository.add(Sale(id=1, date=date(2013, 9, 28), member=self.yan),
                                   [self.line(self.jumper, 2), self.line(self.mug, 3)])


class SaleStructureTests(SalesTestCase):

    def test_member_and_date_are_stored_once_per_sale(self):
        # DS-1: legacy repeated both on every line of Transactions.dat
        self.add_legacy_sale_1()
        self.assertEqual(Sale.objects.count(), 1)
        self.assertEqual(SaleLine.objects.count(), 2)
        sale = self.repository.get(1)
        self.assertEqual((sale.member, sale.date), (self.yan, date(2013, 9, 28)))

    def test_subtotal_is_quantity_times_unit_price(self):
        # BR-11, sample sale 1: 2 x 21.45 + 3 x 10.25 = 73.65
        self.add_legacy_sale_1()
        self.assertEqual(self.repository.get(1).subtotal, Money("73.65"))

    def test_public_customer_is_null_not_a_fake_member(self):
        # DS-6
        sale = self.repository.add(Sale(date=date(2013, 9, 29)), [self.line(self.pen, 1)])
        self.assertIsNone(sale.member)
        self.assertTrue(sale.is_public)
        self.assertFalse(Member.objects.filter(member_id="PUBLIC").exists())

    def test_unit_price_is_frozen_on_the_sale_line(self):
        # DS-2: a later price change must not rewrite history
        self.add_legacy_sale_1()
        self.mug.price = Decimal("99.00")
        self.mug.save()
        self.assertEqual(self.repository.get(1).subtotal, Money("73.65"))

    def test_migrated_sale_has_no_discount_points_or_payment(self):
        sale = self.add_legacy_sale_1()
        self.assertIsNone(sale.discount)
        self.assertIsNone(sale.points_redeemed)
        self.assertIsNone(sale.points_earned)
        self.assertIsNone(sale.amount_paid)

    def test_a_product_appears_once_per_sale(self):
        # BR-10 merges repeated scans; the table enforces it
        sale = self.add_legacy_sale_1()
        with self.assertRaises(IntegrityError), transaction.atomic():
            SaleLine.objects.create(sale=sale, product=self.mug, quantity=1, unit_price=Decimal("10.25"))

    def test_quantity_must_be_at_least_one(self):
        sale = self.add_legacy_sale_1()
        with self.assertRaisesMessage(ValidationError, "Quantity must be at least 1"):
            SaleLine(sale=sale, product=self.pen, quantity=0, unit_price=Decimal("5.75")).save()

    def test_sale_lines_are_saved_together_with_the_sale_or_not_at_all(self):
        bad_line = SaleLine(product=self.pen, quantity=0, unit_price=Decimal("5.75"))
        with self.assertRaises(ValidationError):
            self.repository.add(Sale(date=date(2026, 12, 1)), [self.line(self.mug, 1), bad_line])
        self.assertEqual(Sale.objects.count(), 0)
        self.assertEqual(SaleLine.objects.count(), 0)


class SaleRepositoryTests(SalesTestCase):

    def test_new_sale_gets_highest_id_plus_one(self):
        # BR-15 (TransactionManager.java:194)
        self.assertEqual(self.repository.next_id(), 1)
        self.repository.add(Sale(id=3, date=date(2013, 9, 30)), [self.line(self.pen, 2)])
        self.assertEqual(self.repository.next_id(), 4)
        new = self.repository.add(Sale(date=date(2026, 12, 1)), [self.line(self.pen, 1)])
        self.assertEqual(new.pk, 4)

    def test_earlier_member_sales_keep_their_member_after_a_new_sale(self):
        """Defect P1 fixed.

        Legacy: after any new sale the whole Transactions.dat was rewritten
        and line ``1,CLO/1,F42563743156,...`` became ``1,CLO/1,PUBLIC,...``.
        """
        self.add_legacy_sale_1()
        self.repository.add(Sale(date=date(2026, 12, 1)), [self.line(self.pen, 1)])   # a new public sale
        reloaded = SaleRepository().get(1)
        self.assertEqual(reloaded.member.member_id, "F42563743156")
        self.assertEqual(self.repository.for_member(self.yan), [reloaded])

    def test_sales_between_two_dates_inclusive(self):
        # BR-17
        self.add_legacy_sale_1()
        self.repository.add(Sale(id=2, date=date(2013, 9, 29)), [self.line(self.pen, 1)])
        self.repository.add(Sale(id=3, date=date(2013, 9, 30)), [self.line(self.pen, 2)])
        found = self.repository.between(date(2013, 9, 28), date(2013, 9, 29))
        self.assertEqual([sale.pk for sale in found], [1, 2])

    def test_report_default_range_is_first_and_last_sale_date(self):
        self.assertEqual(self.repository.first_and_last_dates(), (None, None))
        self.add_legacy_sale_1()
        self.repository.add(Sale(id=3, date=date(2013, 9, 30)), [self.line(self.pen, 2)])
        self.assertEqual(self.repository.first_and_last_dates(), (date(2013, 9, 28), date(2013, 9, 30)))

    def test_member_has_sales(self):
        self.assertFalse(self.repository.member_has_sales(self.yan))
        self.add_legacy_sale_1()
        self.assertTrue(self.repository.member_has_sales(self.yan))

    def test_all_lines_for_the_report(self):
        self.add_legacy_sale_1()
        self.assertEqual([(l.sale_id, l.product.code, l.quantity) for l in self.repository.lines()],
                         [(1, "CLO/1", 2), (1, "MUG/1", 3)])
        self.assertEqual(self.repository.line_count(), 2)
