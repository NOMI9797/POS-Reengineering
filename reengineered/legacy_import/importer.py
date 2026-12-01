"""Loads the legacy ``.dat`` files into the relational database (Phase 5).

Order follows the foreign keys: a table is loaded only after the tables it
points to. Each file goes through three steps:

    read (csv module, UTF-8)  ->  map (mappers.py, B2)  ->  save (repositories, B1)

A row that cannot be mapped or saved is rejected with a reason and the import
carries on with the next row (B3). The whole run is one database transaction:
if anything unexpected fails, the database is left exactly as it was.
"""
from __future__ import annotations

import csv
import logging
import re
from pathlib import Path

from django.db import connection, transaction
from django.db.utils import IntegrityError

from accounts.repositories import StorekeeperRepository
from discounts.repositories import DiscountRepository
from inventory.repositories import CategoryRepository, ProductRepository
from legacy_import import mappers
from legacy_import.mappers import RowError
from legacy_import.report import ImportReport, ImportResult, RejectedRow
from members.repositories import MemberRepository
from sales.models import Sale, SaleLine
from sales.repositories import SaleRepository
from vendors.repositories import VendorRepository

logger = logging.getLogger("pos.legacy_import")

VENDOR_FILE = re.compile(r"^Vendors([A-Z]{3})\.dat$")     # legacy VendorManager.java:38


class LegacyImportError(Exception):
    """The import could not run at all; nothing was changed."""


class LegacyImporter:
    def __init__(self, directory, strict: bool = False):
        self.directory = Path(directory)
        self.strict = strict
        self.categories = CategoryRepository()
        self.products = ProductRepository()
        self.members = MemberRepository()
        self.discounts = DiscountRepository()
        self.vendors = VendorRepository()
        self.storekeepers = StorekeeperRepository()
        self.sales = SaleRepository()
        self.report = ImportReport(source=str(self.directory))

    # --- entry point ----------------------------------------------------

    def run(self) -> ImportReport:
        if not self.directory.is_dir():
            raise LegacyImportError(f"{self.directory} is not a folder")
        self._require_empty_database()
        try:
            with transaction.atomic():
                self._import_categories()
                self._import_vendors()
                self._import_products()
                self._import_members()
                self._import_discounts()
                self._import_storekeepers()
                self._import_sales()
                if self.strict and self.report.rejected:
                    raise LegacyImportError(
                        f"strict mode: {len(self.report.rejected)} row(s) rejected, nothing was imported")
        except (OSError, UnicodeDecodeError, csv.Error) as error:
            raise LegacyImportError(f"could not read the legacy files: {error}") from error
        self._validate()
        return self.report

    # --- reading --------------------------------------------------------

    def _rows(self, filename: str):
        """Yield (line number, columns) for each non-empty line.

        The csv module understands quoted fields, so ``"Mug, Large"`` stays
        one value. Legacy split on every comma (Util.splitCsv, defect P4).
        """
        path = self.directory / filename
        if not path.is_file():
            raise LegacyImportError(f"{filename} was not found in {self.directory}")
        with open(path, encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle)
            for row in reader:
                if row and any(value.strip() for value in row):
                    yield reader.line_num, row

    def _start(self, filename: str) -> ImportResult:
        result = ImportResult(file=filename)
        self.report.results.append(result)
        return result

    def _reject(self, result: ImportResult, line: int, row: list[str], reason: str) -> None:
        result.rejected.append(RejectedRow(result.file, line, ",".join(row), reason))
        logger.warning("Rejected %s line %s: %s", result.file, line, reason)

    def _load(self, filename: str, handle_row) -> ImportResult:
        """Common loop: every row is counted, then either imported or rejected."""
        result = self._start(filename)
        for line, row in self._rows(filename):
            result.read += 1
            try:
                handle_row(row)
            except RowError as error:
                self._reject(result, line, row, str(error))
            else:
                result.imported += 1
        logger.info("%s: %d read, %d imported, %d rejected",
                    filename, result.read, result.imported, len(result.rejected))
        return result

    # --- one method per legacy file --------------------------------------

    def _import_categories(self) -> None:
        def handle(row):
            category = mappers.map_category(row)
            if self.categories.exists(category.code):
                raise RowError(f"category {category.code} appears more than once")
            self.categories.save(category)

        self._load("Category.dat", handle)

    def _import_vendors(self) -> None:
        """Five files with the category in the file name -> vendor + vendor_category (DS-4)."""
        created = 0
        lines = 0
        for path in sorted(self.directory.glob("Vendors*.dat")):
            result = self._start(path.name)
            match = VENDOR_FILE.match(path.name)
            category = self.categories.get(match.group(1)) if match else None
            position = 0
            for line, row in self._rows(path.name):
                result.read += 1
                lines += 1
                try:
                    if not match:
                        raise RowError("file name is not Vendors<CAT>.dat with a three-letter category")
                    if category is None:
                        raise RowError(f"category {match.group(1)} in the file name does not exist")
                    vendor = mappers.map_vendor(row)
                    existing = self.vendors.get(vendor.name)
                    if existing is None:
                        existing = self.vendors.save(vendor)
                        created += 1
                    if self.vendors.is_linked(existing, category):
                        raise RowError(f"vendor '{existing.name}' is listed twice for {category.code}")
                    position += 1
                    self.vendors.link(existing, category, position)
                except RowError as error:
                    self._reject(result, line, row, str(error))
                else:
                    result.imported += 1
        self.report.fix("DS-4", f"{lines} vendor lines in {self.vendors_file_count()} files stored as "
                                f"{created} vendors plus {self.vendors.link_count()} vendor-category links "
                                f"(repeated name/description rows removed)", lines - created)

    def vendors_file_count(self) -> int:
        return len(list(self.directory.glob("Vendors*.dat")))

    def _import_products(self) -> None:
        def handle(row):
            category = self.categories.get(mappers.product_category_code(row[0])) if row else None
            product = mappers.map_product(row, category)
            if self.products.exists(product.code):
                raise RowError(f"product {product.code} appears more than once")
            other = self.products.get_by_barcode(product.barcode)
            if other is not None:
                raise RowError(f"barcode {product.barcode} is already used by {other.code}")
            self.products.save(product)

        result = self._load("Products.dat", handle)
        self.report.fix("DS-3", "category read from the product id prefix and stored as a foreign key",
                        result.imported)

    def _import_members(self) -> None:
        never_purchased = 0

        def handle(row):
            nonlocal never_purchased
            member = mappers.map_member(row)
            if self.members.exists(member.member_id):
                raise RowError(f"member {member.member_id} appears more than once")
            self.members.save(member)
            never_purchased += member.is_first_purchase

        self._load("Members.dat", handle)
        self.report.fix("DS-5", "loyalty -1 stored as 0 points with has_purchased = False", never_purchased)

    def _import_discounts(self) -> None:
        no_start = no_period = 0

        def handle(row):
            nonlocal no_start, no_period
            discount = mappers.map_discount(row)
            if self.discounts.exists(discount.code):
                raise RowError(f"discount {discount.code} appears more than once")
            self.discounts.save(discount)
            no_start += discount.start_date is None
            no_period += discount.period_days is None

        result = self._load("Discounts.dat", handle)
        self.report.fix("DS-5", "start date ALWAYS stored as NULL", no_start)
        self.report.fix("DS-5", "period ALWAYS stored as NULL", no_period)
        self.report.fix("DS-5", "flag M / A stored as MEMBER / ALL", result.imported)

    def _import_storekeepers(self) -> None:
        def handle(row):
            keeper = mappers.map_storekeeper(row)
            if self.storekeepers.exists(keeper.name):
                raise RowError(f"storekeeper {keeper.name} already exists")
            self.storekeepers.add(keeper.name, keeper.password)

        result = self._start("Storekeepers.dat")
        for line, row in self._rows("Storekeepers.dat"):
            result.read += 1
            try:
                handle(row)
            except RowError as error:
                # never copy a password into the report or the log
                self._reject(result, line, [row[0] if row else "", "***"], str(error))
            else:
                result.imported += 1
        self.report.fix("DS-7", "plain-text password stored as a salted hash", result.imported)

    def _import_sales(self) -> None:
        """Transactions.dat (one line per product) -> sale header + sale lines (DS-1)."""
        result = self._start("Transactions.dat")
        headers: dict[int, Sale] = {}
        lines: dict[int, dict[str, SaleLine]] = {}
        merged = 0
        for line, row in self._rows("Transactions.dat"):
            result.read += 1
            try:
                item = mappers.map_transaction(row)
                product = self.products.get(item.product_code)
                if product is None:
                    raise RowError(f"product {item.product_code} does not exist")
                member = None
                if item.member_id is not None:
                    member = self.members.get(item.member_id)
                    if member is None:
                        raise RowError(f"member {item.member_id} does not exist")
                sale = headers.get(item.sale_id)
                if sale is None:
                    if self.sales.exists(item.sale_id):
                        raise RowError(f"sale {item.sale_id} already exists")
                    sale = headers[item.sale_id] = Sale(id=item.sale_id, date=item.date, member=member)
                    lines[item.sale_id] = {}
                elif (sale.member, sale.date) != (member, item.date):
                    # the update anomaly the repeated columns allowed (DS-1)
                    raise RowError(f"sale {item.sale_id} started with member "
                                   f"{sale.member.member_id if sale.member else 'PUBLIC'} on {sale.date}; "
                                   f"this line disagrees")
                existing = lines[item.sale_id].get(product.code)
                if existing is not None:
                    existing.quantity += item.quantity      # legacy merged repeated products (BR-10)
                    merged += 1
                else:
                    lines[item.sale_id][product.code] = SaleLine(
                        product=product, quantity=item.quantity, unit_price=product.price)
            except RowError as error:
                self._reject(result, line, row, str(error))
            else:
                result.imported += 1

        for sale_id in sorted(headers):
            self.sales.add(headers[sale_id], lines[sale_id].values())
        self.sales.sync_id_sequence()

        line_count = sum(len(group) for group in lines.values())
        public = sum(1 for sale in headers.values() if sale.member is None)
        self.report.fix("DS-1", f"{result.imported} file lines stored as {len(headers)} sales plus "
                                f"{line_count} sale lines (member and date kept once per sale)",
                        result.imported)
        self.report.fix("DS-1", "repeated product inside one sale merged into one line", merged)
        self.report.fix("DS-6", "customer PUBLIC stored as member = NULL", public)
        self.report.fix("DS-2", "unit price missing in the file: taken from the product's current price",
                        line_count)
        self.report.fix("DS-2", "discount, points and payment missing in the file: left NULL", len(headers))
        self._correct_first_purchase_flags(headers.values())

    def _correct_first_purchase_flags(self, sales) -> None:
        """Deviation D-B1: a member who appears in a sale has purchased.

        Members.dat says Ang Lee (R64565FG4) never bought anything (-1), yet
        Transactions.dat holds sale 3 for him. The sales history is the
        record of what happened, so it wins.
        """
        corrected = 0
        for member in {sale.member for sale in sales if sale.member is not None}:
            if member.is_first_purchase:
                member.has_purchased = True
                self.members.save(member)
                corrected += 1
        self.report.fix("D-B1", "member marked 'never purchased' but present in a sale: "
                                "has_purchased set to True", corrected)

    # --- before and after -----------------------------------------------

    def _require_empty_database(self) -> None:
        holders = {
            "categories": self.categories, "products": self.products, "members": self.members,
            "discounts": self.discounts, "vendors": self.vendors, "sales": self.sales,
        }
        filled = [name for name, repository in holders.items() if repository.count()]
        if filled:
            raise LegacyImportError(
                "the database already holds " + ", ".join(filled) +
                "; the legacy import runs once, on an empty database")

    def _validate(self) -> None:
        self.report.table_counts = {
            "category": self.categories.count(),
            "product": self.products.count(),
            "member": self.members.count(),
            "discount": self.discounts.count(),
            "storekeeper (auth_user)": self.storekeepers.count(),
            "vendor": self.vendors.count(),
            "vendor_category": self.vendors.link_count(),
            "sale": self.sales.count(),
            "sale_line": self.sales.line_count(),
        }
        try:
            connection.check_constraints()      # every foreign key points at an existing row
            self.report.foreign_keys_ok = True
        except IntegrityError as error:
            logger.error("Foreign-key check failed: %s", error)
            self.report.foreign_keys_ok = False
