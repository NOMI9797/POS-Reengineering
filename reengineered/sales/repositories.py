"""Data access for sales (refactoring B1).

Replaces the file handling in legacy TransactionManager. The legacy
``store()`` rewrote the *entire* Transactions.dat after every sale, from
objects that had been loaded with the wrong customer, which is how defect P1
turned every earlier member sale into ``PUBLIC``. Here saving a sale inserts
that sale's rows and touches nothing else.
"""
from __future__ import annotations

from datetime import date as Date
from typing import Iterable

from django.core.management.color import no_style
from django.db import connection, transaction
from django.db.models import Max

from core.repository import Repository
from inventory.models import Product
from members.models import Member
from sales.models import Sale, SaleLine


class SaleRepository(Repository[Sale]):
    model = Sale
    key = "pk"

    def get(self, key) -> Sale | None:
        return Sale.objects.filter(pk=key).prefetch_related("lines__product").first()

    def all(self) -> list[Sale]:
        return list(Sale.objects.prefetch_related("lines__product").select_related("member"))

    @transaction.atomic
    def add(self, sale: Sale, lines: Iterable[SaleLine]) -> Sale:
        """Store a sale header together with its lines: all of it or none of it."""
        sale.save()
        for line in lines:
            line.sale = sale
            line.save()
        return sale

    def next_id(self) -> int:
        """BR-15: a new sale gets the highest existing id + 1."""
        return (Sale.objects.aggregate(highest=Max("pk"))["highest"] or 0) + 1

    def sync_id_sequence(self) -> None:
        """After rows were inserted with their legacy ids, move the id counter past them.

        SQLite needs nothing (it always continues from the highest id);
        PostgreSQL keeps a separate counter that must be told.
        """
        statements = connection.ops.sequence_reset_sql(no_style(), [Sale])
        if statements:
            with connection.cursor() as cursor:
                for statement in statements:
                    cursor.execute(statement)

    def for_member(self, member: Member) -> list[Sale]:
        return list(Sale.objects.filter(member=member))

    def member_has_sales(self, member: Member) -> bool:
        return Sale.objects.filter(member=member).exists()

    def between(self, start: Date, end: Date) -> list[Sale]:
        """BR-17: sales whose date is inside the inclusive range."""
        return list(Sale.objects.filter(date__gte=start, date__lte=end)
                    .prefetch_related("lines__product").select_related("member"))

    def first_and_last_dates(self) -> tuple[Date | None, Date | None]:
        """BR-17: the report's default range is the first and last sale date."""
        ordered = Sale.objects.order_by("date", "pk")
        first, last = ordered.first(), ordered.last()
        return (first.date if first else None, last.date if last else None)

    def lines(self) -> list[SaleLine]:
        """Every sale line with its sale and product (the legacy report listed one row per line)."""
        return list(SaleLine.objects.select_related("sale__member", "product"))

    def line_count(self) -> int:
        return SaleLine.objects.count()

    def lines_for_product(self, product: Product) -> list[SaleLine]:
        return list(SaleLine.objects.filter(product=product))
