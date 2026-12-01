"""Base class for the data-access layer (refactoring B1: Extract Class -> Repository).

In the legacy system every ``*Manager`` class opened its own ``.dat`` file,
parsed it, kept the rows in a list and a map, and wrote the whole file back
(the same ``load()`` / ``store()`` pair copied into seven classes). Data
access is now one small class per table. Services ask a repository for
objects and never touch ``Model.objects`` themselves, so:

* the storage technology is named in one place per table;
* a test can hand a service a fake repository and run without a database.
"""
from __future__ import annotations

from typing import Generic, Iterable, TypeVar

from django.db import models

M = TypeVar("M", bound=models.Model)


class Repository(Generic[M]):
    """Operations every table needs. Subclasses set ``model`` and ``key``."""

    model: type[M]
    key: str = "pk"          # the business key callers look rows up by

    def _normalise(self, key):
        """Hook: how a lookup key is cleaned (e.g. upper-cased) before matching."""
        return key.strip() if isinstance(key, str) else key

    def get(self, key) -> M | None:
        """The row with this business key, or None."""
        if key is None:
            return None
        return self.model.objects.filter(**{self.key: self._normalise(key)}).first()

    def exists(self, key) -> bool:
        if key is None:
            return False
        return self.model.objects.filter(**{self.key: self._normalise(key)}).exists()

    def all(self) -> list[M]:
        return list(self.model.objects.all())

    def count(self) -> int:
        return self.model.objects.count()

    def save(self, entity: M) -> M:
        """Insert or update. The entity validates itself in save() (refactoring A2)."""
        entity.save()
        return entity

    def save_all(self, entities: Iterable[M]) -> list[M]:
        return [self.save(entity) for entity in entities]
