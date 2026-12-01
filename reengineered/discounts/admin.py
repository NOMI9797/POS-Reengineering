from django.contrib import admin

from core.admin import ReadOnlyAdmin
from discounts.models import Discount


@admin.register(Discount)
class DiscountAdmin(ReadOnlyAdmin):
    list_display = ("code", "description", "start_date", "period_days", "percent", "applies_to")
