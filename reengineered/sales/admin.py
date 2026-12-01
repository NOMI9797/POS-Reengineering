from django.contrib import admin

from core.admin import ReadOnlyAdmin
from sales.models import Sale, SaleLine


@admin.register(Sale)
class SaleAdmin(ReadOnlyAdmin):
    list_display = ("id", "date", "member", "discount", "discount_amount",
                    "points_redeemed", "points_earned", "amount_paid")


@admin.register(SaleLine)
class SaleLineAdmin(ReadOnlyAdmin):
    list_display = ("sale", "product", "quantity", "unit_price")
