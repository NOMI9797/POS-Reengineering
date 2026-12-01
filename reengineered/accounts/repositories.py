"""Data access for storekeepers (refactoring B1).

Legacy StoreKeeperManager kept ``name,password`` in plain text and compared
the typed password with ``String.equals`` (StoreKeeperManager.java:51-55,
data smell DS-7). A storekeeper is now a Django ``User``: create_user() stores
a salted hash, and check_password() compares against it.
"""
from __future__ import annotations

from django.contrib.auth import get_user_model


class StorekeeperRepository:
    def __init__(self):
        self.model = get_user_model()

    def get(self, name: str):
        """User names stay case-sensitive, as in legacy (BR-01)."""
        return self.model.objects.filter(username=name or "").first()

    def exists(self, name: str) -> bool:
        return self.model.objects.filter(username=name or "").exists()

    def all(self) -> list:
        return list(self.model.objects.all())

    def count(self) -> int:
        return self.model.objects.count()

    def add(self, name: str, password: str):
        """Create a storekeeper; only the password hash reaches the database."""
        return self.model.objects.create_user(username=name, password=password)
