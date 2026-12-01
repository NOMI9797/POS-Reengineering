from django.contrib import admin

from core.admin import ReadOnlyAdmin
from inventory.models import Category, Product


@admin.register(Category)
class CategoryAdmin(ReadOnlyAdmin):
    list_display = ("code", "name")


@admin.register(Product)
class ProductAdmin(ReadOnlyAdmin):
    list_display = ("code", "category", "name", "quantity", "price", "barcode", "threshold", "order_quantity")
    list_filter = ("category",)
