"""Refactoring B1: data access through repositories.

Each test names the legacy in-memory structure the repository method
replaces (CategoryManager / ProductManager).
"""
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase

from inventory.models import Category, Product
from inventory.repositories import CategoryRepository, ProductRepository
from inventory.services import add_category, get_category


class CategoryRepositoryTests(TestCase):

    def setUp(self):
        self.repository = CategoryRepository()

    def test_save_then_find_by_code(self):
        self.repository.save(Category(code="CLO", name="Clothing"))
        self.assertEqual(self.repository.get("CLO").name, "Clothing")

    def test_find_is_case_insensitive_and_trims(self):
        # legacy CategoryManager.getCategory upper-cased the lookup key
        self.repository.save(Category(code="CLO", name="Clothing"))
        self.assertEqual(self.repository.get(" clo ").code, "CLO")

    def test_missing_code_gives_none_not_an_error(self):
        self.assertIsNone(self.repository.get("XXX"))
        self.assertIsNone(self.repository.get(None))

    def test_exists(self):
        self.repository.save(Category(code="CLO", name="Clothing"))
        self.assertTrue(self.repository.exists("clo"))
        self.assertFalse(self.repository.exists("MUG"))

    def test_all_and_count(self):
        self.repository.save_all([Category(code="MUG", name="Mugs"), Category(code="CLO", name="Clothing")])
        self.assertEqual([c.code for c in self.repository.all()], ["CLO", "MUG"])
        self.assertEqual(self.repository.count(), 2)

    def test_save_still_runs_the_entity_rules(self):
        # refactoring A2 is not bypassed by going through the repository
        with self.assertRaises(ValidationError):
            self.repository.save(Category(code="TOOLONG", name="x"))


class ProductRepositoryTests(TestCase):

    def setUp(self):
        self.repository = ProductRepository()
        self.mug = Category.objects.create(code="MUG", name="Mugs")
        self.sta = Category.objects.create(code="STA", name="Stationary")

    def add(self, code, barcode, quantity=100, threshold=10, category=None):
        return self.repository.save(Product(
            code=code, category=category or self.mug, name=code, price=Decimal("9.50"),
            barcode=barcode, quantity=quantity, threshold=threshold, order_quantity=50))

    def test_find_by_code(self):
        self.add("MUG/1", 9876)
        self.assertEqual(self.repository.get("mug/1").barcode, 9876)
        self.assertIsNone(self.repository.get("MUG/9"))

    def test_find_by_barcode(self):
        # legacy barcodeMap
        self.add("MUG/1", 9876)
        self.assertEqual(self.repository.get_by_barcode(9876).code, "MUG/1")
        self.assertIsNone(self.repository.get_by_barcode(1))
        self.assertTrue(self.repository.barcode_exists(9876))
        self.assertFalse(self.repository.barcode_exists(1))

    def test_products_of_one_category(self):
        self.add("MUG/1", 1)
        self.add("STA/1", 2, category=self.sta)
        self.assertEqual([p.code for p in self.repository.for_category("mug")], ["MUG/1"])

    def test_understock_list(self):
        # legacy understockProductList, rule BR-05
        self.add("MUG/1", 1, quantity=10, threshold=10)
        self.add("MUG/2", 2, quantity=11, threshold=10)
        self.assertEqual([p.code for p in self.repository.understock()], ["MUG/1"])

    def test_next_code_is_highest_number_in_the_category_plus_one(self):
        # BR-04, legacy maxSubIdMap. Sample data has MUG/1 and MUG/2 -> MUG/3
        self.add("MUG/1", 1)
        self.add("MUG/2", 2)
        self.add("STA/1", 3, category=self.sta)
        self.assertEqual(self.repository.next_code(self.mug), "MUG/3")
        self.assertEqual(self.repository.next_code(self.sta), "STA/2")

    def test_next_code_in_an_empty_category_is_one(self):
        self.assertEqual(self.repository.next_code(self.mug), "MUG/1")

    def test_numbering_uses_the_number_not_the_text(self):
        # "MUG/10" is higher than "MUG/9" although it sorts lower as text
        self.add("MUG/9", 1)
        self.add("MUG/10", 2)
        self.assertEqual(self.repository.next_code(self.mug), "MUG/11")


class FakeCategoryRepository:
    """Keeps categories in a dictionary. No database is involved."""

    def __init__(self):
        self.rows = {}

    def exists(self, code):
        return code in self.rows

    def get(self, code):
        return self.rows.get((code or "").strip().upper())

    def save(self, category):
        self.rows[category.code] = category
        return category


class ServiceUsesTheRepositoryItIsGivenTests(SimpleTestCase):
    """SimpleTestCase forbids database queries: these pass only because the
    service really does go through the repository (the point of B1)."""

    def test_add_category_stores_through_the_repository(self):
        fake = FakeCategoryRepository()
        add_category("clo", "Clothing", repository=fake)
        self.assertEqual(fake.rows["CLO"].name, "Clothing")

    def test_duplicate_rule_works_against_the_fake(self):
        fake = FakeCategoryRepository()
        add_category("CLO", "Clothing", repository=fake)
        with self.assertRaisesMessage(ValidationError, "Category CLO already existed. Please input again"):
            add_category("CLO", "Again", repository=fake)

    def test_lookup_goes_through_the_repository(self):
        fake = FakeCategoryRepository()
        add_category("CLO", "Clothing", repository=fake)
        self.assertEqual(get_category("clo", repository=fake).name, "Clothing")
