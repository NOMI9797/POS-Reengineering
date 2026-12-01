"""Category use cases (business layer).

Format rules live in the Category entity (refactoring A2); the service keeps
only the rule that needs the whole table: uniqueness.
Data access goes through CategoryRepository (refactoring B1): this module no
longer names the ORM, and a test can pass its own repository.
"""
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError

from inventory.models import Category
from inventory.repositories import CategoryRepository
from inventory.repositories import ProductRepository
from inventory.models import Product
from vendors.repositories import VendorRepository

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


def add_product(category_code: str, name: str, description: str, price, barcode: int,
                quantity: int, threshold: int, order_quantity: int,
                repository: ProductRepository | None = None) -> Product:
    repository = repository or ProductRepository()
    category = CategoryRepository().get(category_code)
    if category is None:
        raise ValidationError("Category is not valid")
    if repository.barcode_exists(barcode):
        raise ValidationError("Barcode already exists")
    try:
        price = Decimal(str(price))
    except InvalidOperation as exc:
        raise ValidationError("Price must be a valid amount") from exc
    product = Product(code=repository.next_code(category), category=category, name=name,
                      description=description, price=price, barcode=barcode,
                      quantity=quantity, threshold=threshold, order_quantity=order_quantity)
    return repository.save(product)


def understock_products(repository: ProductRepository | None = None) -> list[Product]:
    return (repository or ProductRepository()).understock()


def generate_purchase_order(product_codes: list[str], repository: ProductRepository | None = None) -> list[Product]:
    repository = repository or ProductRepository()
    products = []
    for code in product_codes:
        product = repository.get(code)
        if product is None or not product.is_understock:
            raise ValidationError(f"{code} is not an understock product")
        product.quantity += product.order_quantity
        products.append(repository.save(product))
    return products
