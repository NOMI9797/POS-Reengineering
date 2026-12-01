"""Refactoring B3: bad rows are rejected and reported, one by one.

Legacy behaviour for the same inputs (probe P5 and code reading):
a short line threw ArrayIndexOutOfBoundsException out of the constructor and
the application could not start; other problems were skipped silently or
printed with printStackTrace().
"""
from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase

from inventory.models import Category, Product
from legacy_import.importer import LegacyImporter, LegacyImportError
from legacy_import.tests.support import LegacyDataMixin
from members.models import Member
from sales.models import Sale, SaleLine
from vendors.models import Vendor


class RejectedRowTests(LegacyDataMixin, TestCase):

    def run_import(self, **options):
        with self.assertLogs("pos.legacy_import", level="WARNING") as logs:
            report = LegacyImporter(self.folder, **options).run()
        self.logs = logs.output
        return report

    def test_malformed_row_is_rejected_and_the_rest_still_import(self):
        """Defect P5 fixed: one bad line no longer stops everything."""
        self.append("Products.dat", "this line is not a product")
        report = self.run_import()

        self.assertEqual(Product.objects.count(), 10)            # the ten good rows are all there
        products = report.result_for("Products.dat")
        self.assertEqual((products.read, products.imported, len(products.rejected)), (11, 10, 1))
        rejected = products.rejected[0]
        self.assertEqual(rejected.line, 11)
        self.assertEqual(rejected.text, "this line is not a product")
        self.assertIn("expected 8 columns", rejected.reason)
        self.assertEqual(Sale.objects.count(), 3)                # later files were still loaded

    def test_rejection_goes_to_the_log_not_to_a_stack_trace(self):
        self.append("Products.dat", "this line is not a product")
        self.run_import()
        self.assertEqual(len(self.logs), 1)
        self.assertIn("WARNING:pos.legacy_import:Rejected Products.dat line 11: expected 8 columns", self.logs[0])

    def test_every_row_is_accounted_for(self):
        self.append("Members.dat", "No Points,M1,abc")
        self.append("Discounts.dat", "BAD,Bad date,2014-99-99,7,20,A")
        report = self.run_import()
        self.assertTrue(report.balanced)
        self.assertEqual(report.read, report.imported + len(report.rejected))
        self.assertEqual([(r.file, r.line) for r in report.rejected],
                         [("Members.dat", 12), ("Discounts.dat", 6)])

    def test_duplicate_keys_are_reported(self):
        # legacy: "if id already exist, skip" with no message
        self.append("Category.dat", "CLO,Clothing again")
        self.append("Members.dat", "Second Yan,F42563743156,10")
        self.append("Products.dat", "MUG/3,Another Mug,Same barcode as MUG/1,5,1.00,9876,1,1")
        report = self.run_import()
        reasons = [r.reason for r in report.rejected]
        self.assertEqual(reasons, ["category CLO appears more than once",
                                   "barcode 9876 is already used by MUG/1",
                                   "member F42563743156 appears more than once"])
        self.assertEqual(Category.objects.get(code="CLO").name, "Clothing")     # first one kept
        self.assertEqual(Member.objects.get(member_id="F42563743156").loyalty_points, 150)

    def test_product_in_unknown_category_is_reported(self):
        self.append("Products.dat", "TOY/1,Teddy,Bear,5,9.90,5555,1,10")
        report = self.run_import()
        self.assertEqual(report.rejected[0].reason, "category 'TOY' of product 'TOY/1' does not exist")

    def test_sale_line_for_unknown_product_or_member_is_reported(self):
        self.append("Transactions.dat", "4,XXX/9,PUBLIC,1,2013-10-01")
        self.append("Transactions.dat", "5,STA/1,NOBODY,1,2013-10-01")
        report = self.run_import()
        self.assertEqual([r.reason for r in report.rejected],
                         ["product XXX/9 does not exist", "member NOBODY does not exist"])
        self.assertEqual(Sale.objects.count(), 3)        # no empty sale 4 or 5 was created

    def test_line_that_contradicts_its_sale_header_is_reported(self):
        # DS-1: member and date were repeated on every line, so they could disagree
        self.append("Transactions.dat", "1,STA/1,PUBLIC,1,2013-09-28")
        report = self.run_import()
        self.assertIn("sale 1 started with member F42563743156 on 2013-09-28", report.rejected[0].reason)
        self.assertEqual(Sale.objects.get(pk=1).lines.count(), 2)

    def test_repeated_product_in_one_sale_is_merged_like_legacy(self):
        # legacy Transaction.addTransactionItem added the quantities together
        self.append("Transactions.dat", "3,STA/2,R64565FG4,5,2013-09-30")
        report = LegacyImporter(self.folder).run()
        self.assertEqual(report.rejected, [])
        self.assertEqual(SaleLine.objects.get(sale_id=3).quantity, 7)

    def test_vendor_file_for_unknown_category_is_reported(self):
        self.write("VendorsTOY.dat", "Toy World,All the toys\n")
        report = self.run_import()
        self.assertEqual(report.rejected[0].reason, "category TOY in the file name does not exist")
        self.assertFalse(Vendor.objects.filter(name="Toy World").exists())

    def test_quoted_comma_survives_import_and_reload(self):
        """Defect P4 fixed, end to end: file -> database -> read back."""
        self.append("Products.dat", 'MUG/3,"Mug, Large","Tall, wide and blue",5,10.00,777,1,10')
        report = LegacyImporter(self.folder).run()
        self.assertEqual(report.rejected, [])
        reloaded = Product.objects.get(code="MUG/3")
        self.assertEqual(reloaded.name, "Mug, Large")
        self.assertEqual(reloaded.description, "Tall, wide and blue")
        self.assertEqual((reloaded.quantity, str(reloaded.price), reloaded.barcode), (5, "10.00", 777))

    def test_blank_lines_are_ignored(self):
        self.append("Category.dat", "")
        report = LegacyImporter(self.folder).run()
        self.assertEqual(report.result_for("Category.dat").read, 5)

    def test_password_of_a_rejected_storekeeper_is_not_copied_into_the_report(self):
        self.append("Storekeepers.dat", "Stacy,AnotherSecret1")
        report = self.run_import()
        self.assertEqual(report.rejected[0].text, "Stacy,***")
        self.assertNotIn("AnotherSecret1", " ".join(self.logs))


class AllOrNothingTests(LegacyDataMixin, TestCase):

    def assert_database_untouched(self):
        self.assertEqual(Category.objects.count(), 0)
        self.assertEqual(Product.objects.count(), 0)
        self.assertEqual(Member.objects.count(), 0)
        self.assertEqual(Sale.objects.count(), 0)

    def test_missing_file_stops_the_import_and_changes_nothing(self):
        # legacy printed a stack trace and started with an empty product list
        (self.folder / "Products.dat").unlink()
        with self.assertRaisesMessage(LegacyImportError, "Products.dat was not found"):
            LegacyImporter(self.folder).run()
        self.assert_database_untouched()      # the categories loaded before it were rolled back

    def test_missing_folder_is_reported(self):
        with self.assertRaisesMessage(LegacyImportError, "is not a folder"):
            LegacyImporter(self.folder / "nowhere").run()

    def test_strict_mode_imports_nothing_if_any_row_is_rejected(self):
        self.append("Products.dat", "this line is not a product")
        with self.assertLogs("pos.legacy_import", level="WARNING"):
            with self.assertRaisesMessage(LegacyImportError, "strict mode: 1 row(s) rejected"):
                LegacyImporter(self.folder, strict=True).run()
        self.assert_database_untouched()

    def test_import_refuses_to_run_twice(self):
        LegacyImporter(self.folder).run()
        with self.assertRaisesMessage(LegacyImportError, "the database already holds"):
            LegacyImporter(self.folder).run()
        self.assertEqual(Product.objects.count(), 10)       # nothing doubled

    def test_command_reports_errors_cleanly(self):
        with self.assertRaisesMessage(CommandError, "is not a folder"):
            call_command("import_legacy", str(self.folder / "nowhere"), stdout=StringIO())

    def test_command_lists_rejected_rows(self):
        self.append("Products.dat", "this line is not a product")
        out = StringIO()
        with self.assertLogs("pos.legacy_import", level="WARNING"):
            call_command("import_legacy", str(self.folder), stdout=out)
        self.assertIn("Products.dat line 11: expected 8 columns", out.getvalue())
        self.assertIn("Products.dat          11        10         1   OK", out.getvalue())
