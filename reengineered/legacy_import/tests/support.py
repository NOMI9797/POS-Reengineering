"""Helpers for the import tests: a throw-away copy of the legacy sample data."""
import shutil
import tempfile
from pathlib import Path

from django.conf import settings

SAMPLE = Path(settings.BASE_DIR).parent / "legacy-pos" / "data-sample"


class LegacyDataMixin:
    """Gives each test its own copy of data-sample/ that it may damage freely.
    The real legacy folder is never written to."""

    def setUp(self):
        super().setUp()
        self.folder = Path(tempfile.mkdtemp(prefix="legacy-data-"))
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        for source in SAMPLE.glob("*.dat"):
            shutil.copy(source, self.folder / source.name)

    def write(self, filename: str, text: str) -> None:
        (self.folder / filename).write_text(text, encoding="utf-8")

    def append(self, filename: str, line: str) -> None:
        path = self.folder / filename
        path.write_text(path.read_text(encoding="utf-8").rstrip("\n") + "\n" + line + "\n", encoding="utf-8")
