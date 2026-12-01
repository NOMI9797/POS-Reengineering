"""Refactoring B2: explicit mapping from a legacy row to a model.

Legacy read rows by position (a[0], a[1], ...) inside each manager's load()
and wrote them with toString(). These tests show each column going to a
named field and each legacy convention (ALWAYS, -1, M/A, PUBLIC) converted.
No database is needed: a mapper only builds objects.
"""
import csv
import io
from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase

from discounts.models import Discount
from inventory.models import Category
from legacy_import import mappers
from legacy_import.mappers import RowError


def parse(line: str) -> list[str]:
    """Read one line the way the importer does (csv module)."""
    return next(csv.reader(io.StringIO(line)))


class CategoryMapperTests(SimpleTestCase):

    def test_columns_become_code_and_name(self):
        category = mappers.map_category(parse("CLO,Clothing"))
        self.assertEqual((category.code, category.name), ("CLO", "Clothing"))

    def test_entity_rules_apply_to_imported_rows(self):
        # legacy load() silently skipped a code that was not 3 characters
        with self.assertRaisesMessage(RowError, "Category ID must be three letter code"):
            mappers.map_category(parse("CLOTH,Clothing"))

    def test_wrong_number_of_columns_is_explained(self):
        with self.assertRaisesMessage(RowError, "expected 2 columns (code, name), found 1"):
            mappers.map_category(parse("CLO"))


class ProductMapperTests(SimpleTestCase):

    MUG = Category(code="MUG", name="Mugs")
    LINE = "MUG/1,Centenary Mug,A really nice mug this time,525,10.25,9876,25,150"

    def test_every_column_goes_to_a_named_field(self):
        product = mappers.map_product(parse(self.LINE), self.MUG)
        self.assertEqual(product.code, "MUG/1")
        self.assertEqual(product.category, self.MUG)
        self.assertEqual(product.name, "Centenary Mug")
        self.assertEqual(product.description, "A really nice mug this time")
        self.assertEqual(product.quantity, 525)
        self.assertEqual(product.price, Decimal("10.25"))
        self.assertEqual(product.barcode, 9876)
        self.assertEqual(product.threshold, 25)
        self.assertEqual(product.order_quantity, 150)

    def test_price_always_has_two_decimals(self):
        # Products.dat holds 12.5 and 2; legacy double printed them back as 12.5 and 2.0
        row = parse("MUG/1,x,y,1,12.5,1,1,1")
        self.assertEqual(str(mappers.map_product(row, self.MUG).price), "12.50")
        row = parse("MUG/1,x,y,1,2,1,1,1")
        self.assertEqual(str(mappers.map_product(row, self.MUG).price), "2.00")

    def test_comma_inside_a_quoted_name_stays_in_the_name(self):
        """Defect P4 fixed: legacy split 'Mug, Large' into name 'Mug' and
        description 'Large', and every later column moved one place."""
        row = parse('MUG/1,"Mug, Large",Big mug,5,10.00,777,1,10')
        product = mappers.map_product(row, self.MUG)
        self.assertEqual(product.name, "Mug, Large")
        self.assertEqual(product.description, "Big mug")
        self.assertEqual((product.quantity, product.price), (5, Decimal("10.00")))

    def test_unquoted_comma_is_reported_not_silently_shifted(self):
        with self.assertRaisesMessage(RowError, "expected 8 columns"):
            mappers.map_product(parse("MUG/1,Mug, Large,Big mug,5,10.00,777,1,10"), self.MUG)

    def test_bad_number_is_reported_instead_of_becoming_zero(self):
        # legacy Util.parseIntOrDefault turned any unreadable quantity into 0
        with self.assertRaisesMessage(RowError, "quantity 'lots' is not a whole number"):
            mappers.map_product(parse("MUG/1,x,y,lots,10.25,9876,25,150"), self.MUG)
        with self.assertRaisesMessage(RowError, "price 'free' is not a number"):
            mappers.map_product(parse("MUG/1,x,y,5,free,9876,25,150"), self.MUG)
        with self.assertRaisesMessage(RowError, "quantity -5 is below 0"):
            mappers.map_product(parse("MUG/1,x,y,-5,10.25,9876,25,150"), self.MUG)

    def test_unknown_category_is_reported(self):
        # legacy skipped the product without a word (ProductManager.java:70-71)
        with self.assertRaisesMessage(RowError, "category 'XYZ' of product 'XYZ/1' does not exist"):
            mappers.map_product(parse("XYZ/1,x,y,1,1,1,1,1"), None)

    def test_hidden_category_key_is_read_from_the_id(self):
        self.assertEqual(mappers.product_category_code("CLO/1"), "CLO")
        self.assertEqual(mappers.product_category_code(" sta/12 "), "STA")


class MemberMapperTests(SimpleTestCase):

    def test_legacy_column_order_is_name_then_id(self):
        member = mappers.map_member(parse("Yan Martel,F42563743156,150"))
        self.assertEqual((member.member_id, member.name), ("F42563743156", "Yan Martel"))
        self.assertEqual(member.loyalty_points, 150)
        self.assertFalse(member.is_first_purchase)

    def test_minus_one_becomes_never_purchased(self):
        # DS-5, through Member.from_legacy (refactoring A1)
        member = mappers.map_member(parse("Ang Lee,R64565FG4,-1"))
        self.assertEqual(member.loyalty_points, 0)
        self.assertTrue(member.is_first_purchase)

    def test_unreadable_points_are_reported(self):
        # legacy read them as -1, i.e. quietly made the member a first-time buyer
        with self.assertRaisesMessage(RowError, "loyaltyPoints 'many' is not a whole number"):
            mappers.map_member(parse("Someone,X1,many"))

    def test_blank_member_id_is_reported(self):
        with self.assertRaisesMessage(RowError, "Member ID field is blank"):
            mappers.map_member(parse("Someone,,5"))


class DiscountMapperTests(SimpleTestCase):

    def test_always_becomes_none_and_m_becomes_member(self):
        discount = mappers.map_discount(parse("MEMBER_FIRST,First purchase by member,ALWAYS,ALWAYS,20,M"))
        self.assertIsNone(discount.start_date)
        self.assertIsNone(discount.period_days)
        self.assertEqual(discount.percent, Decimal("20"))
        self.assertEqual(discount.applies_to, Discount.AppliesTo.MEMBER)

    def test_dated_discount_for_all(self):
        discount = mappers.map_discount(parse("CENTENARY,Centenary Celebration in 2014,2014-01-01,365,15,A"))
        self.assertEqual(discount.start_date, date(2014, 1, 1))
        self.assertEqual(discount.period_days, 365)
        self.assertEqual(discount.applies_to, Discount.AppliesTo.ALL)

    def test_a_mistyped_date_is_reported_not_turned_into_always(self):
        # legacy Util.parseDateOrDefault returned null = a discount that never ends
        with self.assertRaisesMessage(RowError, "startDate '2014-13-45' is not a date"):
            mappers.map_discount(parse("BAD,x,2014-13-45,7,20,A"))

    def test_a_mistyped_period_is_reported(self):
        with self.assertRaisesMessage(RowError, "periodDays 'week' is not a whole number"):
            mappers.map_discount(parse("BAD,x,2014-02-01,week,20,A"))

    def test_unknown_flag_is_reported(self):
        # legacy treated every letter except M as "all customers"
        with self.assertRaisesMessage(RowError, "applicable-to flag 'X' must be M or A"):
            mappers.map_discount(parse("BAD,x,ALWAYS,ALWAYS,20,X"))


class TransactionMapperTests(SimpleTestCase):

    def test_member_sale_line(self):
        row = mappers.map_transaction(parse("1,CLO/1,F42563743156,2,2013-09-28"))
        self.assertEqual(row.sale_id, 1)
        self.assertEqual(row.product_code, "CLO/1")
        self.assertEqual(row.member_id, "F42563743156")
        self.assertEqual(row.quantity, 2)
        self.assertEqual(row.date, date(2013, 9, 28))

    def test_public_becomes_no_member(self):
        # DS-6
        self.assertIsNone(mappers.map_transaction(parse("2,STA/1,PUBLIC,1,2013-09-29")).member_id)

    def test_bad_values_are_reported(self):
        with self.assertRaisesMessage(RowError, "quantity 0 is below 1"):
            mappers.map_transaction(parse("2,STA/1,PUBLIC,0,2013-09-29"))
        with self.assertRaisesMessage(RowError, "date 'yesterday' is not a date"):
            mappers.map_transaction(parse("2,STA/1,PUBLIC,1,yesterday"))
        with self.assertRaisesMessage(RowError, "transactionId 'x' is not a whole number"):
            mappers.map_transaction(parse("x,STA/1,PUBLIC,1,2013-09-29"))


class OtherMapperTests(SimpleTestCase):

    def test_vendor(self):
        vendor = mappers.map_vendor(parse("Nancy’s Gifts,Best of the best gifts from Nancy’s"))
        self.assertEqual(vendor.name, "Nancy’s Gifts")

    def test_storekeeper(self):
        keeper = mappers.map_storekeeper(parse("Stacy,Dean56s"))
        self.assertEqual((keeper.name, keeper.password), ("Stacy", "Dean56s"))
        with self.assertRaisesMessage(RowError, "password is blank"):
            mappers.map_storekeeper(parse("Stacy,"))
