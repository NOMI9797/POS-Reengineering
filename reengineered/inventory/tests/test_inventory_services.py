from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from inventory.models import Category, Product
from inventory.services import add_product, generate_purchase_order, understock_products


class InventoryServiceTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(code="MUG", name="Mugs")
        self.product = Product.objects.create(code="MUG/1", category=self.category,
            name="Cup", price=Decimal("10.00"), barcode=123, quantity=2, threshold=2, order_quantity=5)

    def test_product_code_uses_next_category_sequence(self):
        product = add_product("MUG", "Travel mug", "", "12.50", 124, 10, 3, 4)
        self.assertEqual(product.code, "MUG/2")

    def test_product_barcode_must_be_unique(self):
        with self.assertRaisesMessage(ValidationError, "Barcode already exists"):
            add_product("MUG", "Duplicate", "", "1.00", 123, 1, 1, 1)

    def test_understock_includes_quantity_equal_to_threshold(self):
        self.assertEqual([p.code for p in understock_products()], ["MUG/1"])

    def test_purchase_order_adds_order_quantity_to_stock(self):
        product = generate_purchase_order(["MUG/1"])[0]
        self.assertEqual(product.quantity, 7)

    def test_purchase_order_rejects_product_that_is_not_understock(self):
        self.product.quantity = 3
        self.product.save()
        with self.assertRaisesMessage(ValidationError, "is not an understock product"):
            generate_purchase_order(["MUG/1"])
