from django.contrib import admin

from core.admin import ReadOnlyAdmin
from members.models import Member


@admin.register(Member)
class MemberAdmin(ReadOnlyAdmin):
    list_display = ("member_id", "name", "loyalty_points", "has_purchased")
