"""Read-only table browser for developers (Django admin).

Used to inspect the migrated data. It can show rows but not add, change or
delete them: the application has no edit or delete feature (BR-18), and the
storekeeper's pages are built separately in the presentation layer.
"""
from django.contrib import admin


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
