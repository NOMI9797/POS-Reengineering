"""Phase 5: vendors (data smell DS-4: category hidden in the file name,
the same vendor typed into five files)."""
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from inventory.models import Category
from vendors.models import Vendor
from vendors.repositories import VendorRepository


class VendorTests(TestCase):

    def setUp(self):
        self.repository = VendorRepository()
        self.clo = Category.objects.create(code="CLO", name="Clothing")
        self.mug = Category.objects.create(code="MUG", name="Mugs")

    def test_one_vendor_row_serves_many_categories(self):
        nancy = self.repository.save(Vendor(name="Nancy’s Gifts", description="Best of the best"))
        self.repository.link(nancy, self.clo, 1)
        self.repository.link(nancy, self.mug, 1)
        self.assertEqual(self.repository.count(), 1)
        self.assertEqual(self.repository.link_count(), 2)
        self.assertEqual({c.code for c in nancy.categories.all()}, {"CLO", "MUG"})

    def test_vendors_of_a_category_come_back_in_file_order(self):
        # legacy VendorManager.getVendorListByCategoryId
        second = self.repository.save(Vendor(name="Office Sovenirs"))
        first = self.repository.save(Vendor(name="Nancy’s Gifts"))
        self.repository.link(first, self.clo, 1)
        self.repository.link(second, self.clo, 2)
        self.assertEqual([v.name for v in self.repository.for_category("clo")],
                         ["Nancy’s Gifts", "Office Sovenirs"])
        self.assertEqual(self.repository.for_category("MUG"), [])

    def test_the_same_link_cannot_be_stored_twice(self):
        nancy = self.repository.save(Vendor(name="Nancy’s Gifts"))
        self.repository.link(nancy, self.clo)
        self.assertTrue(self.repository.is_linked(nancy, self.clo))
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.repository.link(nancy, self.clo)

    def test_vendor_name_is_unique_and_required(self):
        self.repository.save(Vendor(name="Nancy’s Gifts"))
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.repository.save(Vendor(name="Nancy’s Gifts"))
        with self.assertRaisesMessage(ValidationError, "Vendor name is blank"):
            self.repository.save(Vendor(name="   "))
