"""Phase 5: the product table (data smells DS-3 and DS-8).

The legacy Products.dat had no types and no constraints, and the category of
a product existed only as the text before the slash in its id.
"""
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from core.money import Money
from inventory.models import Category, Product


def make_product(category, **changes):
    fields = dict(code=f"{category.code}/1", category=category, name="Centenary Mug",
                  description="A really nice mug this time", quantity=525,
                  price=Decimal("10.25"), barcode=9876, threshold=25, order_quantity=150)
    fields.update(changes)
    return Product(**fields)


class ProductRulesTests(TestCase):

    def setUp(self):
        self.mug = Category.objects.create(code="MUG", name="Mugs")
        self.clo = Category.objects.create(code="CLO", name="Clothing")

    def test_product_is_stored_with_a_real_link_to_its_category(self):
        make_product(self.mug).save()
        product = Product.objects.get(code="MUG/1")
        self.assertEqual(product.category, self.mug)
        self.assertEqual(list(self.mug.products.all()), [product])

    def test_code_prefix_must_agree_with_the_category(self):
        # DS-3: the id and the foreign key can never say different things
        with self.assertRaisesMessage(ValidationError, "does not belong to category CLO"):
            make_product(self.clo, code="MUG/1").save()

    def test_code_must_look_like_category_slash_number(self):
        for bad in ["MUG", "MUG/", "MUG/x", "MUG-1", "/1", ""]:
            with self.assertRaises(ValidationError, msg=bad):
                make_product(self.mug, code=bad).save()

    def test_code_and_text_are_normalised(self):
        make_product(self.mug, code=" mug/1 ", name="  NUS Mug ").save()
        product = Product.objects.get()
        self.assertEqual((product.code, product.name), ("MUG/1", "NUS Mug"))

    def test_product_without_category_is_rejected_with_the_legacy_message(self):
        with self.assertRaisesMessage(ValidationError, "Category is not valid"):
            Product(code="MUG/1", name="x", price=Decimal("1"), barcode=1).save()

    def test_duplicate_code_is_refused_by_the_database(self):
        make_product(self.mug).save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_product(self.mug, barcode=1111).save()

    def test_duplicate_barcode_is_refused_by_the_database(self):
        # BR-04: the barcode is unique (legacy barcodeMap)
        make_product(self.mug).save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_product(self.mug, code="MUG/2").save()

    def test_negative_price_is_rejected(self):
        with self.assertRaisesMessage(ValidationError, "Price cannot be negative"):
            make_product(self.mug, price=Decimal("-0.01")).save()

    def test_negative_quantity_is_refused_by_the_database(self):
        make_product(self.mug).save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Product.objects.filter(code="MUG/1").update(quantity=-1)

    def test_category_with_products_cannot_be_deleted(self):
        make_product(self.mug).save()
        with self.assertRaises(ProtectedError):
            self.mug.delete()

    def test_price_is_exposed_as_money(self):
        product = make_product(self.mug)
        self.assertEqual(product.unit_price, Money("10.25"))

    def test_understock_when_quantity_is_at_or_below_threshold(self):
        # BR-05 (Product.java:49): quantity <= threshold
        self.assertTrue(make_product(self.mug, quantity=25, threshold=25).is_understock)
        self.assertTrue(make_product(self.mug, quantity=24, threshold=25).is_understock)
        self.assertFalse(make_product(self.mug, quantity=26, threshold=25).is_understock)

    def test_sequence_is_the_number_after_the_slash(self):
        self.assertEqual(make_product(self.mug, code="MUG/12").sequence, 12)
