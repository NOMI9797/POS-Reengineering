"""Legacy file row -> model object (refactoring B2).

In the legacy system the file format was whatever ``toString()`` happened to
print: ``Product.toString()`` joined eight fields with commas
(Product.java:52-57) and ``TransactionItem.toString()`` wrote a sale line
(TransactionItem.java:39-50). Reading was the mirror image, by position:
``a[0]``, ``a[1]``, ``a[4]`` ... in each manager's ``load()``. Nothing named
the columns, so a comma inside a product name shifted every later field
(defect P4).

Here each legacy file has one mapper function. It names every column, says
which model field it becomes, and converts the legacy conventions:

    ALWAYS -> None      M / A -> MEMBER / ALL      PUBLIC -> no member
    -1 points -> has_purchased = False (Member.from_legacy, refactoring A1)

A mapper only builds an object; it never saves. If a row cannot be mapped it
raises RowError with a reason a person can read, and the importer reports the
row instead of crashing or guessing a default (refactoring B3).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError

from core.money import Money
from discounts.models import Discount
from inventory.models import Category, Product
from members.models import Member
from vendors.models import Vendor

ALWAYS = "ALWAYS"
PUBLIC = "PUBLIC"
DATE_FORMAT = "%Y-%m-%d"          # legacy Util.DATE_FORMAT "yyyy-MM-dd"


class RowError(Exception):
    """This row cannot be imported; the message says why."""


# --- column converters ---------------------------------------------------

def _columns(row: list[str], expected: int, layout: str) -> list[str]:
    if len(row) != expected:
        raise RowError(f"expected {expected} columns ({layout}), found {len(row)}")
    return [value.strip() for value in row]


def _whole_number(text: str, column: str, minimum: int | None = 0) -> int:
    try:
        number = int(text)
    except ValueError:
        raise RowError(f"{column} '{text}' is not a whole number") from None
    if minimum is not None and number < minimum:
        raise RowError(f"{column} {number} is below {minimum}")
    return number


def _decimal(text: str, column: str) -> Decimal:
    try:
        number = Decimal(text)
    except InvalidOperation:
        raise RowError(f"{column} '{text}' is not a number") from None
    if not number.is_finite() or number < 0:
        raise RowError(f"{column} '{text}' must be zero or more")
    return number


def _date(text: str, column: str) -> date:
    try:
        return datetime.strptime(text, DATE_FORMAT).date()
    except ValueError:
        raise RowError(f"{column} '{text}' is not a date in the form YYYY-MM-DD") from None


def _validated(entity):
    """Run the entity's own rules (refactoring A2) and turn a failure into a RowError."""
    try:
        entity.clean()
    except ValidationError as error:
        raise RowError("; ".join(error.messages)) from None
    return entity


# --- one mapper per legacy file ------------------------------------------

def map_category(row: list[str]) -> Category:
    """Category.dat: code, name"""
    code, name = _columns(row, 2, "code, name")
    return _validated(Category(code=code, name=name))


def map_product(row: list[str], category: Category | None) -> Product:
    """Products.dat: id, name, description, quantity, price, barcode, threshold, orderQuantity

    ``category`` is the row the importer found for the prefix of the id.
    """
    code, name, description, quantity, price, barcode, threshold, order_quantity = _columns(
        row, 8, "id, name, description, quantity, price, barcode, threshold, orderQuantity")
    if category is None:
        raise RowError(f"category '{product_category_code(code)}' of product '{code}' does not exist")
    return _validated(Product(
        code=code,
        category=category,
        name=name,
        description=description,
        quantity=_whole_number(quantity, "quantity"),
        price=Money(_decimal(price, "price")).amount,      # two decimals, rounded once (A3)
        barcode=_whole_number(barcode, "barcode"),
        threshold=_whole_number(threshold, "threshold"),
        order_quantity=_whole_number(order_quantity, "orderQuantity"),
    ))


def product_category_code(product_code: str) -> str:
    """The hidden foreign key of Products.dat: ``CLO`` inside ``CLO/1`` (data smell DS-3)."""
    return product_code.strip().split("/")[0].upper()


def map_member(row: list[str]) -> Member:
    """Members.dat: name, memberId, loyaltyPoints (-1 = has never purchased)"""
    name, member_id, points = _columns(row, 3, "name, memberId, loyaltyPoints")
    legacy_points = _whole_number(points, "loyaltyPoints", minimum=None)
    return _validated(Member.from_legacy(name, member_id, legacy_points))


def map_discount(row: list[str]) -> Discount:
    """Discounts.dat: code, description, startDate|ALWAYS, periodDays|ALWAYS, percent, M|A"""
    code, description, start, period, percent, applicable = _columns(
        row, 6, "code, description, startDate, periodDays, percent, M/A")
    flags = {"M": Discount.AppliesTo.MEMBER, "A": Discount.AppliesTo.ALL}
    if applicable.upper() not in flags:
        raise RowError(f"applicable-to flag '{applicable}' must be M or A")
    return _validated(Discount(
        code=code,
        description=description,
        start_date=None if start.upper() == ALWAYS else _date(start, "startDate"),
        period_days=None if period.upper() == ALWAYS else _whole_number(period, "periodDays"),
        percent=_decimal(percent, "percent"),
        applies_to=flags[applicable.upper()],
    ))


def map_vendor(row: list[str]) -> Vendor:
    """Vendors<CAT>.dat: name, description (the category is in the file name)"""
    name, description = _columns(row, 2, "name, description")
    return _validated(Vendor(name=name, description=description))


@dataclass(frozen=True)
class StorekeeperRow:
    name: str
    password: str       # in memory only; the repository stores a hash (DS-7)


def map_storekeeper(row: list[str]) -> StorekeeperRow:
    """Storekeepers.dat: name, password"""
    if len(row) != 2:
        raise RowError(f"expected 2 columns (name, password), found {len(row)}")
    name, password = row[0].strip(), row[1]
    if not name:
        raise RowError("storekeeper name is blank")
    if not password:
        raise RowError("password is blank")
    return StorekeeperRow(name, password)


@dataclass(frozen=True)
class TransactionRow:
    """One line of Transactions.dat, with its repeated header fields named."""
    sale_id: int
    product_code: str
    member_id: str | None     # None = the legacy PUBLIC customer (DS-6)
    quantity: int
    date: date


def map_transaction(row: list[str]) -> TransactionRow:
    """Transactions.dat: transactionId, productId, memberId|PUBLIC, quantity, date"""
    sale_id, product_code, member_id, quantity, sold_on = _columns(
        row, 5, "transactionId, productId, memberId, quantity, date")
    if not product_code:
        raise RowError("productId is blank")
    return TransactionRow(
        sale_id=_whole_number(sale_id, "transactionId", minimum=1),
        product_code=product_code.upper(),
        member_id=None if member_id.upper() == PUBLIC else member_id,
        quantity=_whole_number(quantity, "quantity", minimum=1),
        date=_date(sold_on, "date"),
    )
