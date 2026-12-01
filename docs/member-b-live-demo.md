# Live Demo and Study Notes – Member B (Reverse Engineering + Data Restructuring)

About 3 minutes live. Part 1 is what to run and say. Part 2 is what you must be able to explain. Part 3 is small changes you can make live if asked. Part 4 is the list of terminal screenshots to capture as proof.

All commands are run from the repository root.

---

## Part 0 – Before the class (5 minutes, not shown)

```bash
./analysis/sonarqube/start-sonarqube.sh          # starts Docker + SonarQube, waits until ready
```

Open http://localhost:9000 and log in as `admin`.

* If the project **Legacy POS** is listed: nothing more to do.
* If SonarQube asks for the default login `admin` / `admin`, or shows no project, its data was reset. Run the two commands below (about 1 minute):

```bash
./analysis/sonarqube/setup-sonarqube.sh          # asks for your admin password, creates the rules profile
./analysis/sonarqube/run-sonar-scan.sh           # scans the legacy code, wait for ANALYSIS SUCCESSFUL
```

Then make sure the Django environment exists (once):

```bash
cd reengineered && python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && cd ..
```

Open a Terminal in the repository root, text enlarged (Cmd +).

---

## Part 1 – Live part

### 1. Reverse engineering with SonarQube (about 50 seconds)

| Click | Point at | Say |
|---|---|---|
| Project **Legacy POS** → Measures → Complexity → Cyclomatic complexity, view as **List** | ProductManager 64, Transaction 58, ConfirmPaymentDialog 48 | "SonarQube measures every class. The most complex classes are a Manager, an entity and a dialog." |
| Measures → Duplications | 6 blocks, 82 lines; ProductManager 32 | "The Managers copy the same code. ProductManager even contains the same table model twice." |
| Issues → open the **Rule** filter | S4507 16, S1166 18, S138 4, S3776 2 | "16 places print a stack trace instead of handling the error. Four methods are longer than 75 lines; the longest has 165." |

### 2. What SonarQube cannot see: our script (about 40 seconds)

```bash
./analysis/reverse-engineering/reverse-engineering.sh 1     # metrics per class
./analysis/reverse-engineering/reverse-engineering.sh 5     # data smells
```

Point at and say:

* Section 1, last block: "Six business classes depend on the Swing GUI toolkit. jdeps found this from the compiled classes. A business class should not know about the screen."
* Section 5, DS-4: "The five vendor files have the same checksum. The same four vendors are stored five times."
* Section 5, DS-11: "This member is marked as 'never purchased' in one file and has a sale in another. Two files contradict each other."

### 3. Data restructuring: migrate and prove it (about 60 seconds)

```bash
./analysis/data-migration/run-migration.sh 1     # create the tables
./analysis/data-migration/run-migration.sh 2     # import the legacy files
./analysis/data-migration/run-migration.sh 4     # independent checks
```

Point at and say:

* Section 2, part 1: "57 rows read, 57 imported, 0 rejected. For every file, read equals imported plus rejected, so no row can disappear."
* Section 2, part 3: "Each data problem we resolved is listed with the number of rows."
* Section 4: "These counts and sums do not come from our program. The file side is counted with awk, the database side with SQL in the sqlite3 shell. Stock value is 30,244.00 on both sides."

### 4. Tests (about 20 seconds)

```bash
cd reengineered && python manage.py test && cd ..
```

Say: "171 tests pass. 127 of them are for the data layer. Three of them prove that legacy defects P1, P4 and P5 are fixed."

---

## Part 2 – What you must be able to explain

### Tools

| Question | Answer |
|---|---|
| Which tool did you use for reverse engineering? | **SonarQube** (Community Build, running locally in Docker) for size, complexity, duplication and rule violations per class. **javap** and **jdeps** from the JDK for methods inside anonymous classes and for dependencies between classes. **grep/awk** for the smells SonarQube has no rule for. The **defect probes** to confirm the bugs by running the legacy code. |
| Where is the proof? | Screenshots in `docs/screenshots/member-b-sonar/`, `member-b-db/` and `member-b/`. Raw tool output in `analysis/reverse-engineering/output/` and `analysis/data-migration/output/`. Everything can be re-run with the two scripts. |
| Which tool did you use for data restructuring? | **Django migrations** create the schema, the **`import_legacy`** command moves the data, and the **sqlite3 shell** plus **awk** check the result independently. |
| What is the quality profile "POS Inventory"? | The set of SonarQube rules used for the scan: the built-in Java rules plus 24 maintainability rules that Member A switched on (TODO comments, commented-out code, long methods, coupling, exception handling). |

### Metrics

| Term | Meaning in one sentence |
|---|---|
| Lines / code lines | All lines of the file / lines that are not blank and not comments. |
| Cyclomatic complexity | The number of different paths through the code: 1 plus one for each `if`, loop, `case` and each "and" / "or" in a condition. More paths need more tests. |
| Cognitive complexity | How hard the code is to read: like cyclomatic, but nesting counts extra. |
| Fan-out | How many other classes of the application this class uses. High = it breaks when many others change. |
| Fan-in | How many other classes use this class. High = changing it is risky. |
| Duplicated lines | Lines that appear again elsewhere (SonarQube compares blocks of at least 10 statements). |
| Why 219 methods in SonarQube but 255 in our table? | SonarQube does not count the methods written inside anonymous inner classes. The Managers build their Swing table models as anonymous classes. javap counts them: 36 more. |

### Code smells (the ones behind your refactorings)

| Smell | In plain words | Your refactoring |
|---|---|---|
| S-01 Large class, mixed responsibilities | One Manager reads files, validates, applies rules and feeds the screen. | B1 |
| S-02 Duplicated code | The same `load()`/`store()` in 7 Managers. | B1 |
| S-09 Swallowed exceptions | `printStackTrace()` in 16 places: the error goes to a console nobody reads. | B3 |
| S-14 Error-hiding defaults | An unreadable number silently becomes 0. | B3 |
| The file format is `toString()` | A comma in a name breaks the row (defect P4). | B2 |

### Your three refactorings

| | Before | After | Proof |
|---|---|---|---|
| **B1 Repository** | Each Manager opens, parses and rewrites its own file. | One repository class per table. Services ask the repository and never touch the database directly. | Services run on a fake in-memory repository in tests that forbid database access. P1 fixed. |
| **B2 Explicit mapping** | `Product.toString()` is the file format; columns read by position. | The table definition is the format. `mappers.py` has one function per legacy file that names every column. | 24 mapper tests. P4 fixed. |
| **B3 Validated loading** | Bad rows are skipped silently, defaulted, or crash start-up. | Each bad row is rejected with file, line and reason; the rest import; read = imported + rejected. | 18 rejection tests. P5 fixed. |

### Database design

| Question | Answer |
|---|---|
| What is a foreign key? | A column that must match a row in another table. `inventory_product.category_id` must be an existing category. The database refuses anything else. |
| Why NULL instead of `ALWAYS`? | `ALWAYS` is text in a date column. NULL is the database's own way to say "no value", so the column holds only real dates and can be compared and sorted. |
| Why is the member of a sale NULL for a walk-in customer? | Legacy used a fake member called `PUBLIC`. A fake row would need special handling everywhere. NULL means "no member". |
| 1NF here? | One value per field. `CLO/1` held the category and the number together; now the category is its own column. |
| 2NF here? | Every column depends on the whole key. In `Transactions.dat` the member and date depend only on the transaction id, not on (transaction, product). They moved to the `sale` table. |
| 3NF here? | No column depends on another non-key column. The category name is not copied into the product. |
| Why store `unit_price` on the sale line if the product has a price? | It is the price charged on that day. Otherwise a price change would rewrite the value of every past sale. This is a deliberate, documented exception. |
| What does `transaction.atomic()` do? | All changes inside it are saved together or not at all. If the import fails half-way, the database is exactly as before. |
| How are passwords stored? | Django's `create_user()` stores a salted PBKDF2-SHA256 hash. The readable password is never written to the database. Login still works with the old password. |
| Why SQLite, and why also PostgreSQL? | SQLite is one file with no server: easy to run and test. PostgreSQL is for several users at the same time; it is switched on with the `POS_DB_*` variables, no code change. |
| What is deviation D-B1? | Ang Lee is marked "never purchased" (−1) in `Members.dat` but has sale 3 in `Transactions.dat`. We trust the sale, so he is not a first-time buyer. |
| What assumption did you make? | A-B1: legacy sales have no price, so we use the product's current price for the 4 migrated lines. |

---

## Part 3 – Small changes you can make live

Each takes under two minutes and has a visible result.

**A. Show a rejected row.** Copy the sample data, damage one line, import the copy:

```bash
cp -r legacy-pos/data-sample /tmp/bad-data
printf '\nMUG/3,Broken Mug,No price,five,abc,7777,1,10\n' >> /tmp/bad-data/Products.dat
./analysis/data-migration/run-migration.sh 1
cd reengineered && POS_DB_NAME=../analysis/data-migration/output/pos-migrated.sqlite3 \
  python manage.py import_legacy /tmp/bad-data ; cd ..
```

Result: `Products.dat 11 read, 10 imported, 1 rejected` and the reason `quantity 'five' is not a whole number`. The other rows are imported.

**B. Show all-or-nothing.** Same as A, but add `--strict` at the end of the import command. Result: `strict mode: 1 row(s) rejected, nothing was imported`.

**C. Show a constraint.** Try to break the data directly in the database:

```bash
sqlite3 analysis/data-migration/output/pos-migrated.sqlite3 \
  "PRAGMA foreign_keys=ON; update inventory_product set category_id='XXX' where code='CLO/1';"
```

Result: `FOREIGN KEY constraint failed`.

**D. Change a rule and see a test catch it.** In `reengineered/legacy_import/mappers.py`, in `map_transaction`, change `minimum=1` for the quantity to `minimum=0`. Run:

```bash
cd reengineered && python manage.py test legacy_import.tests.test_mappers ; cd ..
```

Result: `test_bad_values_are_reported` fails, because a sale line with quantity 0 is now accepted. Change it back and the tests pass.

**E. Add a query to a repository.** In `reengineered/inventory/repositories.py`, add to `ProductRepository`:

```python
    def out_of_stock(self) -> list[Product]:
        return list(Product.objects.filter(quantity=0))
```

Explain: "A new question about products goes in the repository. No service and no page has to know how products are stored."

---

## Part 4 – Terminal screenshots to capture (proof for the report)

**Status:** b01 to b12 were captured on 1 Dec 2026 and are used in `06-reverse-engineering.md` and `07-data-restructuring.md`. They are cropped to the terminal area. The second "b" shots in the table are optional. Use this part again if a screenshot has to be retaken.

Run each command in your own Terminal (text enlarged), take the screenshot, and save it under `docs/screenshots/member-b/` with the name shown. SonarQube and database screenshots are already in `docs/screenshots/member-b-sonar/` and `member-b-db/`.

How to capture on a Mac, from the repository root. Paste this helper once into the Terminal window:

```bash
shot() { mkdir -p docs/screenshots/member-b && screencapture -o -W "docs/screenshots/member-b/$1.png"; }
```

Then for each row: type `clear`, run the command, and when the output is on screen type `shot <name without .png>` (for example `shot b08-import-report`). The pointer turns into a camera: click the Terminal window. The picture is saved with the right name in the right folder. The first time, macOS may ask to allow Terminal to record the screen. Without the helper, press Cmd+Shift+4, then Space, click the window, and move the file from the Desktop.

Do not add `| head` or `| less` to the commands: that cuts off the output file the script saves. If the output is longer than the window, make the window taller or the text smaller (Cmd −), or scroll and take a second shot with the "b" name.

| # | Command | Save as | Must be visible |
|---|---|---|---|
| 1 | `./analysis/sonarqube/run-sonar-scan.sh` | `b01-sonar-scan.png` | `ANALYSIS SUCCESSFUL` |
| 2 | `./analysis/reverse-engineering/reverse-engineering.sh 1` | `b02-class-metrics.png` | the table header and the first 12 classes; a second shot `b02b-class-metrics-summary.png` for the "layer violation" and "five highest" blocks |
| 3 | `./analysis/reverse-engineering/reverse-engineering.sh 2` | `b03-sonar-issues.png` | the rule list with counts |
| 4 | `./analysis/reverse-engineering/reverse-engineering.sh 3` | `b04-code-smells.png` | S-01 and S-02 blocks (scroll for more: `b04b-…`) |
| 5 | `./analysis/reverse-engineering/reverse-engineering.sh 5` | `b05-data-smells.png` | DS-1 to DS-4; second shot `b05b-data-smells.png` for DS-5 to DS-11 |
| 6 | `./analysis/reverse-engineering/reverse-engineering.sh 6` | `b06-defect-probes.png` | P1 to P8 |
| 7 | `./analysis/data-migration/run-migration.sh 1` | `b07-create-schema.png` | the applied migrations |
| 8 | `./analysis/data-migration/run-migration.sh 2` | `b08-import-report.png` | parts 1 to 5 of the validation report |
| 9 | `./analysis/data-migration/run-migration.sh 3` | `b09-schema.png` | `inventory_product` and `sales_sale` |
| 10 | `./analysis/data-migration/run-migration.sh 4` | `b10-independent-checks.png` | row counts, control totals, foreign-key check |
| 11 | `./analysis/data-migration/run-migration.sh 5` | `b11-before-after.png` | sale tables; second shot `b11b-constraints.png` for the seven failing statements |
| 12 | `./analysis/data-migration/run-migration.sh 6` | `b12-tests.png` | `Ran 171 tests` and `OK` |
