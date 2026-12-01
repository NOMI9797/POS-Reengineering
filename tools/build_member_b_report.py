"""Assemble docs/Member-B-Report.md from Member B's section documents.

The section documents (docs/06, 07, 08) stay the single source. This script
adds a title, an introduction, the testing evidence and an appendix, and
adapts the Markdown to what tools/md2docx.py understands (three heading
levels, "- " bullets, no rules or quotes).

Usage (from the repository root):
    python3 tools/build_member_b_report.py
    python3 tools/md2docx.py docs/Member-B-Report.md <output.docx> <path to mmdc> <work dir>
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

SECTIONS = [
    ("2. Phase 3: Reverse Engineering", "06-reverse-engineering.md"),
    ("3. Phase 5: Data Restructuring", "07-data-restructuring.md"),
    ("4. Code Restructuring: Refactorings B1–B3", "08-refactorings-member-B.md"),
]

def body_of(filename: str) -> list[str]:
    """A section document without its own title block, adapted for md2docx."""
    lines = (DOCS / filename).read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("## "))
    out, in_code = [], False
    for line in lines[start:]:
        if line.startswith("```"):
            in_code = not in_code
            out.append(line)
            continue
        if in_code:
            out.append(line)
            continue
        if line.strip() == "---":
            continue
        caption = re.match(r"^\*([^*].*)\*$", line)
        if caption:
            previous = next((k for k in range(len(out) - 1, -1, -1) if out[k].strip()), None)
            if previous is not None and out[previous].startswith("!["):
                # an image followed by an italic caption line: use the caption as the figure text
                path = out[previous][out[previous].rindex("]("):]
                text = caption.group(1).replace("`", "")
                if out[previous].startswith("![[landscape] "):       # md2docx: own landscape page
                    text = "[landscape] " + text
                out[previous] = f"![{text}{path}"
                continue
            out.append(caption.group(1))        # md2docx has no italics: keep the words
            continue
        if line.startswith("#### "):
            out += [f"**{line[5:]}**", ""]
        elif line.startswith("### "):
            out += [f"**{line[4:]}**", ""]
        elif line.startswith("## "):
            out.append("### " + line[3:])
        elif line.startswith("> "):
            out.append(line[2:])
        elif re.match(r"^\* ", line):
            out.append("- " + line[2:])
        else:
            out.append(line)
    return out


def commits() -> list[str]:
    log = subprocess.run(
        ["git", "log", "--reverse", "--author=Suleman", "--format=%h|%s"],
        cwd=ROOT, capture_output=True, text=True).stdout.strip().splitlines()
    return [f"| `{entry.split('|', 1)[0]}` | {entry.split('|', 1)[1]} |" for entry in log]


FRONT = """# POS Reengineering – Member B Report

Reverse Engineering, Data Restructuring and Persistence Refactorings

Member B: Suleman Ahmadzai · 1 December 2026

## 1. Introduction

This report covers Member B's share of the reengineering of the legacy University Souvenir Store POS. It contains the reverse engineering of the legacy code and data, the new relational database with the migration of the legacy data, and three implemented refactorings of the persistence layer with 127 passing tests.

| Item | Value |
| --- | --- |
| Legacy system | University Souvenir Store application, `github.com/yangzai/unit1-ca`, commit `87bee5f` |
| Legacy technology | Java 8, Swing desktop GUI, 11 CSV `.dat` files |
| Target technology | Python 3.12 + Django 5.2 LTS, relational database (SQLite in development, PostgreSQL configurable) |
| Project repository | `github.com/NOMI9797/POS-Reengineering` (private) |
| Member B | Suleman Ahmadzai |

### 1.1 Scope of Member B

| Process-model phase / activity | Member B deliverable | Section |
| --- | --- | --- |
| 3. Reverse Engineering | Metrics per class, recovered algorithms, recovered data model, code and data smell catalogues, defect confirmation | 2 |
| 5. Data Restructuring | New schema, normalisation, migration command, inconsistencies resolved, validation | 3 |
| 4. Code Restructuring | Refactorings B1, B2, B3 (data access and persistence) | 4 |
| Testing (throughout) | 127 new tests; legacy defects P1, P4 and P5 shown fixed | 5 |
| Risk analysis (throughout) | Risks R-03, R-09, R-10, R-13 closed with evidence; R-18 to R-20 added | `03-risk-register.md` |

Phases 1 and 2 were done by Member A and are the starting point of this work. Phase 6 (forward engineering) belongs to Member C; Section 3 lists the repositories and models that Member C builds on.

Subsection numbers follow the phase (3.x for Phase 3, 5.x for Phase 5), so references between the documents stay valid.

### 1.2 Method

Every number in this report comes from a tool run on the unmodified legacy code or on the migrated database, and can be produced again with two scripts:

| Script | Covers | Tools it runs |
| --- | --- | --- |
| `analysis/reverse-engineering/reverse-engineering.sh` | Phase 3 | SonarQube (Web API), javap, jdeps, grep, awk, the defect probes |
| `analysis/data-migration/run-migration.sh` | Phase 5 | Django migrations, the `import_legacy` command, the sqlite3 shell, awk, the Django test runner |

The raw output of each script section is saved in the repository next to the script (`output/`). Screenshots of SonarQube and of the migrated tables are in `docs/screenshots/member-b-sonar/` and `docs/screenshots/member-b-db/`.
"""


def testing_section() -> list[str]:
    out = """## 5. Testing Evidence

All 171 tests of the reengineered system pass: 44 written by Member A and 127 written for the data layer.

| Test set | Runs against | Count | Result | How to run |
| --- | --- | --- | --- | --- |
| Defect probes P1–P8 (re-run) | Legacy Java, copies of `data-sample/` | 8 | All 8 defects reproduced | `./analysis/reverse-engineering/reverse-engineering.sh 6` |
| Product, discount, vendor and sale tables | Django models | 21 | Pass | `python manage.py test inventory.tests.test_product_model discounts` |
| B1 repositories | Django `inventory`, `members`, `vendors`, `sales` | 40 | Pass | `python manage.py test inventory.tests.test_repositories members.tests.test_member_repository vendors sales` |
| B2 row mappers | `legacy_import` (no database) | 24 | Pass | `python manage.py test legacy_import.tests.test_mappers` |
| B3 import, sample data | `legacy_import` | 24 | Pass | `python manage.py test legacy_import.tests.test_import_sample` |
| B3 import, rejected rows | `legacy_import` | 18 | Pass | `python manage.py test legacy_import.tests.test_import_rejections` |
| Independent migration checks | sqlite3 shell and awk | 14 checks + 7 constraint checks | All OK | `./analysis/data-migration/run-migration.sh 4` and `5` |

### 5.1 Legacy defects shown fixed

| Defect | Legacy behaviour (probe output) | New behaviour | Test |
| --- | --- | --- | --- |
| P1 | After a new sale, `1,CLO/1,F42563743156,…` is rewritten as `1,CLO/1,PUBLIC,…` | Earlier sales keep their member | `test_earlier_member_sales_keep_their_member_after_a_new_sale` |
| P4 | `Mug, Large` reloads as name `Mug`, description `Large`, quantity 0 | The name survives import and reload unchanged | `test_quoted_comma_survives_import_and_reload` |
| P5 | One malformed line: `ArrayIndexOutOfBoundsException`, the application cannot start | The line is rejected with a reason; the other rows import | `test_malformed_row_is_rejected_and_the_rest_still_import` |
""".splitlines()
    return out


def appendix() -> list[str]:
    return """## 6. Appendix

### 6.1 Member B commits

| Commit | Content |
| --- | --- |
""".splitlines() + commits() + """
### 6.2 How to run

```bash
# reengineered system (Python 3.12 or 3.13)
cd reengineered
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py test                                      # 171 tests
python manage.py import_legacy ../legacy-pos/data-sample    # validation report

# Phase 3 evidence (JDK 17+, Docker for SonarQube)
./analysis/sonarqube/setup-sonarqube.sh       # once per laptop
./analysis/sonarqube/run-sonar-scan.sh
./analysis/reverse-engineering/reverse-engineering.sh

# Phase 5 evidence
./analysis/data-migration/run-migration.sh
```
""".splitlines()


def main() -> None:
    out = FRONT.splitlines()
    for title, filename in SECTIONS:
        out += ["", f"## {title}", ""] + body_of(filename)
    out += [""] + testing_section() + [""] + appendix()
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(out)) + "\n"
    (DOCS / "Member-B-Report.md").write_text(text, encoding="utf-8")
    print(f"wrote docs/Member-B-Report.md ({len(text.splitlines())} lines)")


if __name__ == "__main__":
    main()
