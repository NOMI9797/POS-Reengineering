"""python manage.py import_legacy <folder with the legacy .dat files>

Runs the Phase 5 data migration and prints the validation report.
"""
from django.core.management.base import BaseCommand, CommandError

from legacy_import.importer import LegacyImporter, LegacyImportError
from legacy_import.report import ImportReport


class Command(BaseCommand):
    help = "Import the legacy POS data files (Category.dat, Products.dat, ...) into the database."

    def add_arguments(self, parser):
        parser.add_argument("directory", help="folder holding the legacy .dat files, "
                                              "e.g. ../legacy-pos/data-sample")
        parser.add_argument("--strict", action="store_true",
                            help="import nothing at all if any row is rejected")

    def handle(self, *args, **options):
        try:
            report = LegacyImporter(options["directory"], strict=options["strict"]).run()
        except LegacyImportError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(render(report))
        if not (report.balanced and report.foreign_keys_ok):
            raise CommandError("validation failed: see the report above")


def render(report: ImportReport) -> str:
    """The validation report as plain text."""
    out = [f"Legacy import from {report.source}", ""]

    out.append("1. Rows per legacy file")
    out.append(f"   {'File':<18}{'Read':>6}{'Imported':>10}{'Rejected':>10}   Check")
    for result in report.results:
        out.append(f"   {result.file:<18}{result.read:>6}{result.imported:>10}{len(result.rejected):>10}   "
                   f"{'OK' if result.balanced else 'MISMATCH'}")
    out.append(f"   {'Total':<18}{report.read:>6}{report.imported:>10}{len(report.rejected):>10}   "
               f"{'OK' if report.balanced else 'MISMATCH'}")
    out.append("")

    out.append("2. Rejected rows")
    if report.rejected:
        for row in report.rejected:
            out.append(f"   {row.file} line {row.line}: {row.reason}")
            out.append(f"      {row.text}")
    else:
        out.append("   none")
    out.append("")

    out.append("3. Data inconsistencies resolved")
    for fix in report.fixes:
        out.append(f"   {fix.finding:<5} {fix.rows:>3} row(s)  {fix.description}")
    out.append("")

    out.append("4. Rows now in the database")
    for table, count in report.table_counts.items():
        out.append(f"   {table:<26}{count:>5}")
    out.append("")

    out.append("5. Integrity")
    out.append(f"   every row read is imported or rejected : {'OK' if report.balanced else 'FAILED'}")
    out.append(f"   foreign-key check                       : {'OK' if report.foreign_keys_ok else 'FAILED'}")
    return "\n".join(out)
