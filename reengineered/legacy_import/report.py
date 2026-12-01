"""What an import run produced (refactoring B3).

The legacy loaders had only two outcomes for a bad line: skip it without a
word, or throw and stop the program from starting (defect P5). Problems went
to ``printStackTrace()`` on a console nobody reads. An import now returns
these objects, so every row is accounted for: read = imported + rejected.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RejectedRow:
    file: str
    line: int          # line number inside the file, starting at 1 (0 = the whole file)
    text: str          # the row as it was read
    reason: str        # why it was not imported, in plain words


@dataclass
class ImportResult:
    """Outcome for one legacy file."""
    file: str
    read: int = 0
    imported: int = 0
    rejected: list[RejectedRow] = field(default_factory=list)

    @property
    def balanced(self) -> bool:
        """Every row read is either imported or rejected; none can vanish."""
        return self.read == self.imported + len(self.rejected)


@dataclass(frozen=True)
class DataFix:
    """One data inconsistency resolved during the migration."""
    finding: str       # the data smell or deviation it traces to, e.g. DS-6
    description: str
    rows: int


@dataclass
class ImportReport:
    source: str
    results: list[ImportResult] = field(default_factory=list)
    fixes: list[DataFix] = field(default_factory=list)
    table_counts: dict[str, int] = field(default_factory=dict)
    foreign_keys_ok: bool = False

    @property
    def rejected(self) -> list[RejectedRow]:
        return [row for result in self.results for row in result.rejected]

    @property
    def imported(self) -> int:
        return sum(result.imported for result in self.results)

    @property
    def read(self) -> int:
        return sum(result.read for result in self.results)

    @property
    def balanced(self) -> bool:
        return all(result.balanced for result in self.results)

    def result_for(self, file: str) -> ImportResult:
        return next(result for result in self.results if result.file == file)

    def fix(self, finding: str, description: str, rows: int) -> None:
        if rows:
            self.fixes.append(DataFix(finding, description, rows))
