from django.contrib import admin

from core.admin import ReadOnlyAdmin
from vendors.models import Vendor, VendorCategory


@admin.register(Vendor)
class VendorAdmin(ReadOnlyAdmin):
    list_display = ("name", "description")


@admin.register(VendorCategory)
class VendorCategoryAdmin(ReadOnlyAdmin):
    list_display = ("category", "position", "vendor")
    list_filter = ("category",)
