"""Phase 5 validation: import the untouched legacy sample data and check
that everything arrived, with every documented inconsistency resolved."""
from datetime import date
from decimal import Decimal
from io import StringIO

from django.contrib.auth import authenticate, get_user_model
from django.core.management import call_command
from django.db import connection
from django.test import TestCase

from core.money import Money
from discounts.models import Discount
from inventory.models import Category, Product
from legacy_import.importer import LegacyImporter
from legacy_import.tests.support import SAMPLE
from members.models import Member
from sales.models import Sale, SaleLine
from vendors.models import Vendor, VendorCategory


class SampleImportTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.report = LegacyImporter(SAMPLE).run()

    # --- validation report ------------------------------------------------

    def test_row_counts_in_the_database(self):
        self.assertEqual(Category.objects.count(), 5)
        self.assertEqual(Product.objects.count(), 10)
        self.assertEqual(Member.objects.count(), 11)
        self.assertEqual(Discount.objects.count(), 5)
        self.assertEqual(get_user_model().objects.count(), 2)
        self.assertEqual(Vendor.objects.count(), 4)
        self.assertEqual(VendorCategory.objects.count(), 20)
        self.assertEqual(Sale.objects.count(), 3)
        self.assertEqual(SaleLine.objects.count(), 4)

    def test_report_counts_agree_with_the_database(self):
        self.assertEqual(self.report.table_counts, {
            "category": 5, "product": 10, "member": 11, "discount": 5,
            "storekeeper (auth_user)": 2, "vendor": 4, "vendor_category": 20,
            "sale": 3, "sale_line": 4,
        })

    def test_no_row_is_rejected_and_none_is_lost(self):
        self.assertEqual(self.report.rejected, [])
        self.assertEqual((self.report.read, self.report.imported), (57, 57))
        self.assertTrue(self.report.balanced)

    def test_foreign_keys_all_point_at_existing_rows(self):
        self.assertTrue(self.report.foreign_keys_ok)
        connection.check_constraints()     # raises if any foreign key is broken

    # --- products (DS-3) ----------------------------------------------------

    def test_product_values_survive_unchanged(self):
        mug = Product.objects.get(code="MUG/1")
        self.assertEqual(mug.name, "Centenary Mug")
        self.assertEqual(mug.description, "A really nice mug this time")
        self.assertEqual((mug.quantity, mug.barcode, mug.threshold, mug.order_quantity), (525, 9876, 25, 150))
        self.assertEqual(mug.unit_price, Money("10.25"))

    def test_every_product_is_linked_to_the_category_in_its_code(self):
        for product in Product.objects.all():
            self.assertEqual(product.category_id, product.code.split("/")[0])
        self.assertEqual(Product.objects.filter(category_id="MUG").count(), 2)

    def test_stock_value_is_the_same_as_in_the_file(self):
        total = sum((p.unit_price.times(p.quantity) for p in Product.objects.all()), Money.ZERO)
        # control totals taken from Products.dat with awk, independently of the importer:
        #   awk -F, '{s+=$4*$5; q+=$4} END {print s, q}' Products.dat  ->  30244 3912
        self.assertEqual(total, Money("30244.00"))
        self.assertEqual(sum(p.quantity for p in Product.objects.all()), 3912)

    def test_sample_data_has_no_understock_product(self):
        self.assertEqual([p.code for p in Product.objects.all() if p.is_understock], [])

    # --- members (DS-5) and deviation D-B1 ------------------------------------

    def test_member_points_survive(self):
        self.assertEqual(Member.objects.get(member_id="F42563743156").loyalty_points, 150)
        self.assertEqual(Member.objects.get(member_id="ISSAS").loyalty_points, 9999)
        # control total from Members.dat (the single -1 counted as 0): 20698
        self.assertEqual(sum(m.loyalty_points for m in Member.objects.all()), 20698)

    def test_no_negative_points_reach_the_database(self):
        self.assertFalse(Member.objects.filter(loyalty_points__lt=0).exists())

    def test_deviation_d_b1_ang_lee_has_a_sale_so_he_is_not_a_first_time_buyer(self):
        """Members.dat says -1 (never purchased) but Transactions.dat holds
        sale 3 for him. The sales history wins."""
        ang_lee = Member.objects.get(member_id="R64565FG4")
        self.assertTrue(Sale.objects.filter(member=ang_lee).exists())
        self.assertEqual(ang_lee.loyalty_points, 0)
        self.assertTrue(ang_lee.has_purchased)
        self.assertFalse(ang_lee.is_first_purchase)

    def test_d_b1_is_listed_among_the_fixes(self):
        fix = next(f for f in self.report.fixes if f.finding == "D-B1")
        self.assertEqual(fix.rows, 1)

    # --- discounts (DS-5) -----------------------------------------------------

    def test_always_is_stored_as_null(self):
        first = Discount.objects.get(code="MEMBER_FIRST")
        self.assertIsNone(first.start_date)
        self.assertIsNone(first.period_days)
        self.assertEqual(Discount.objects.filter(start_date__isnull=True).count(), 2)

    def test_dated_discount_and_flag(self):
        birthday = Discount.objects.get(code="PRESIDENT_BDAY")
        self.assertEqual((birthday.start_date, birthday.period_days), (date(2014, 2, 1), 7))
        self.assertEqual(birthday.percent, Decimal("20.00"))
        self.assertEqual(birthday.applies_to, "ALL")
        self.assertEqual(Discount.objects.filter(applies_to="MEMBER").count(), 2)

    # --- vendors (DS-4) ---------------------------------------------------------

    def test_four_vendors_each_supplying_five_categories(self):
        for vendor in Vendor.objects.all():
            self.assertEqual(vendor.categories.count(), 5)

    def test_vendor_order_inside_a_category_is_kept(self):
        names = [link.vendor.name for link in VendorCategory.objects.filter(category_id="CLO")]
        self.assertEqual(names, ["Nancy’s Gifts", "Office Sovenirs", "Pen’s and Such",
                                 "ArtWorks Stationary Store"])

    def test_text_is_kept_exactly_including_curly_apostrophes_and_legacy_spelling(self):
        # risk R-13 (encoding) and DS-9 (spelling kept for data fidelity)
        self.assertTrue(Vendor.objects.filter(name="Nancy’s Gifts").exists())
        self.assertEqual(Discount.objects.get(code="PRESIDENT_BDAY").description,
                         "University President’s birthday")
        self.assertEqual(Category.objects.get(code="STA").name, "Stationary")
        self.assertEqual(Product.objects.get(code="CLO/1").description, "A really nice momento")

    # --- storekeepers (DS-7) ------------------------------------------------------

    def test_passwords_are_hashed_and_login_still_works(self):
        stacy = get_user_model().objects.get(username="Stacy")
        self.assertNotIn("Dean56s", stacy.password)
        self.assertTrue(stacy.password.startswith("pbkdf2_sha256$"))
        self.assertIsNotNone(authenticate(username="Stacy", password="Dean56s"))      # BR-01
        self.assertIsNone(authenticate(username="Stacy", password="dean56s"))
        self.assertIsNone(authenticate(username="stacy", password="Dean56s"))          # name is case-sensitive

    # --- sales (DS-1, DS-2, DS-6) -----------------------------------------------------

    def test_sale_1_keeps_its_id_member_date_and_two_lines(self):
        sale = Sale.objects.get(pk=1)
        self.assertEqual(sale.member.member_id, "F42563743156")
        self.assertEqual(sale.date, date(2013, 9, 28))
        self.assertEqual([(l.product.code, l.quantity) for l in sale.lines.all()],
                         [("CLO/1", 2), ("MUG/1", 3)])
        self.assertEqual(sale.subtotal, Money("73.65"))

    def test_public_sale_has_no_member(self):
        self.assertIsNone(Sale.objects.get(pk=2).member)
        self.assertFalse(Member.objects.filter(member_id="PUBLIC").exists())

    def test_unit_price_is_filled_from_the_product_price(self):
        line = SaleLine.objects.get(sale_id=3)
        self.assertEqual(line.unit_price, Decimal("3.15"))       # STA/2 in Products.dat

    def test_missing_legacy_facts_stay_null(self):
        for sale in Sale.objects.all():
            self.assertIsNone(sale.discount)
            self.assertIsNone(sale.discount_amount)
            self.assertIsNone(sale.points_redeemed)
            self.assertIsNone(sale.points_earned)
            self.assertIsNone(sale.amount_paid)

    def test_next_sale_continues_the_legacy_numbering(self):
        from sales.repositories import SaleRepository
        self.assertEqual(SaleRepository().next_id(), 4)


class ImportCommandTests(TestCase):

    def test_command_prints_the_validation_report(self):
        out = StringIO()
        call_command("import_legacy", str(SAMPLE), stdout=out)
        text = out.getvalue()
        self.assertIn("Products.dat          10        10         0   OK", text)
        self.assertIn("Total                 57        57         0   OK", text)
        self.assertIn("sale_line                     4", text)
        self.assertIn("foreign-key check                       : OK", text)
        self.assertNotIn("Dean56s", text)
