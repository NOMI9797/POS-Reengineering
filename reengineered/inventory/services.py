"""Category use cases (business layer).

Format rules live in the Category entity (refactoring A2); the service keeps
only the rule that needs the whole table: uniqueness.
Data access goes through CategoryRepository (refactoring B1): this module no
longer names the ORM, and a test can pass its own repository.
"""
from django.core.exceptions import ValidationError

from inventory.models import Category
from inventory.repositories import CategoryRepository

categories = CategoryRepository()


def add_category(code: str, name: str, repository: CategoryRepository | None = None) -> Category:
    repository = repository or categories
    category = Category(code=code, name=name)
    category.clean()
    if repository.exists(category.code):
        raise ValidationError(
            f"Category {category.code} already existed. Please input again")
    return repository.save(category)


def get_category(code: str, repository: CategoryRepository | None = None) -> Category | None:
    """Case-insensitive lookup, as in legacy CategoryManager.getCategory."""
    return (repository or categories).get(code)
