# Refactoring Log: Member B (Data Access and Persistence)

**Scope owned by Member B (Suleman Ahmadzai):** everything between the business classes and the stored data: how rows are read, written, mapped and checked.
**Rule followed:** each refactoring
* traces to an inventory finding (INV-x), a code smell (S-x), a data smell (DS-x) or a verified defect (P1–P8),
* keeps the business rules in `02-legacy-system-documentation.md §2.4` unchanged,
* is protected by tests, and every intended difference from the legacy behaviour is listed as a deviation with its own test.

"Before" is the unmodified legacy Java code in `legacy-pos/`. "After" is the Django code in `reengineered/`.

| # | Refactoring (catalogue name) | Smell removed | Legacy classes |
|---|---|---|---|
| B1 | **Extract Class → Repository** | Duplicated `load()`/`store()` in 7 Manager classes; Managers with mixed responsibilities | `CategoryManager`, `ProductManager`, `MemberManager`, `DiscountManager`, `VendorManager`, `StoreKeeperManager`, `TransactionManager` |
| B2 | **Replace `toString()` serialisation with an explicit mapper** | The file format is a side effect of `toString()`; columns read by position | `Product`, `Category`, `Member`, `Discount`, `TransactionItem`, `Util.splitCsv`, every `load()` |
| B3 | **Replace swallowed errors with validated row-level loading** (Replace Error Code with Exception + result object) | 16 `printStackTrace()` calls; silent skips; silent defaults; start-up crash on one bad line | every `load()`, `Util.parse…OrDefault` |

**Status:** all three implemented and committed separately. Run with `cd reengineered && python manage.py test` (171 tests in total, all passing; 127 written for this work).

---

## B1: Extract Class → Repository

| | |
|---|---|
| **Smell** | Duplicated code and a large class with several reasons to change. Each Manager opens its own file, parses it, keeps the rows in a list and one or more maps, validates input, applies business rules, feeds a Swing table and writes the whole file back. |
| **Found in** | `load()` in 7 classes and `store()` in 5: `CategoryManager.java:34, 117`; `MemberManager.java:33, 152`; `DiscountManager.java:32, 144`; `ProductManager.java:47, 236`; `TransactionManager.java:53, 210`; `StoreKeeperManager.java:38`; `VendorManager.java:34` |
| **Traces to** | S-01, S-02, INV-1; defect P1 |
| **Evidence** | `analysis/reverse-engineering/output/3-code-smells.txt` (S-01, S-02): 7 `load()`, 5 `store()`, 7 copies of the "read lines → split → for each" loop. SonarQube: 6 duplicated blocks, 82 duplicated lines. |
| **Why it matters** | To move from files to a database, all 7 classes would have to be edited, and each edit sits next to business rules. A business rule cannot be tested without real files on disk. Because `store()` rewrites the **whole** file from memory, one wrong object in memory damages every row: this is how defect P1 turns all earlier member sales into `PUBLIC`. |

### Before (legacy)

The same three pieces appear in every Manager. Shown here for products; the other six differ only in the field names.

```java
// ProductManager.java
private List<Product> productList;                 // rows
private Map<String, Product> productMap;           // index by id
private Map<Integer, Product> barcodeMap;          // index by barcode
private List<Product> understockProductList;       // a filtered copy
private Map<String, Integer> maxSubIdMap;          // highest number per category

private void load() {                              // line 47
    try (Stream<String> stream = Files.lines(Paths.get(filename))) {
        stream.map(Util::splitCsv).forEach(a -> { ... productMap.put(id, product); ... });
    } catch (IOException e) {
        e.printStackTrace();
    }
}

private void store() {                             // line 236: rewrites the entire file
    Stream<String> stream = productList.stream()
            .sorted(Comparator.comparing(Product::getId))
            .map(Product::toString);
    try {
        Files.write(Paths.get(filename), (Iterable<String>) stream::iterator);
    } catch (IOException e) {
        e.printStackTrace();
    }
}
```

The rule "is this category already used?" talks to the storage directly:

```java
// CategoryManager.java:70
if (categoryMap.get(categoryId) != null)
    throw new IllegalArgumentException("Category " + categoryId + " already existed. Please input again");
...
categoryMap.put(categoryId, category);
categoryList.add(category);
store();
```

### After

One base class holds what every table needs (`reengineered/core/repository.py`):

```python
class Repository(Generic[M]):
    model: type[M]
    key: str = "pk"                       # the business key callers look rows up by

    def get(self, key) -> M | None:
        if key is None:
            return None
        return self.model.objects.filter(**{self.key: self._normalise(key)}).first()

    def exists(self, key) -> bool: ...
    def all(self) -> list[M]: ...
    def count(self) -> int: ...
    def save(self, entity: M) -> M:
        entity.save()                     # the entity validates itself (refactoring A2)
        return entity
```

Each table adds only its own questions (`reengineered/inventory/repositories.py`). The five in-memory structures of `ProductManager` become five small methods:

```python
class ProductRepository(Repository[Product]):
    model = Product
    key = "code"

    def get_by_barcode(self, barcode):                 # was barcodeMap
        return Product.objects.filter(barcode=barcode).first()

    def understock(self):                              # was understockProductList (BR-05)
        return list(Product.objects.filter(quantity__lte=F("threshold")))

    def next_code(self, category):                     # was maxSubIdMap (BR-04)
        highest = max((p.sequence for p in Product.objects.filter(category=category)), default=0)
        return f"{category.code}/{highest + 1}"
```

The service no longer names the storage. It asks a repository, and a caller may pass a different one (`reengineered/inventory/services.py`):

```python
categories = CategoryRepository()

def add_category(code, name, repository=None):
    repository = repository or categories
    category = Category(code=code, name=name)
    category.clean()
    if repository.exists(category.code):
        raise ValidationError(f"Category {category.code} already existed. Please input again")
    return repository.save(category)
```

Saving a sale inserts that sale and nothing else (`reengineered/sales/repositories.py`):

```python
@transaction.atomic
def add(self, sale, lines):
    sale.save()
    for line in lines:
        line.sale = sale
        line.save()
    return sale
```

| Legacy (inside the Manager) | Now |
|---|---|
| `categoryMap`, `categoryList`, `load()`, `store()` | `CategoryRepository` |
| `productMap`, `barcodeMap`, `understockProductList`, `maxSubIdMap`, `load()`, `store()` | `ProductRepository` |
| `memberMap`, `memberList`, `load()`, `store()` | `MemberRepository` |
| `discountMap`, `discountList`, `load()`, `store()` | `DiscountRepository` |
| `vendorMap`, `vendorListMap`, `load()` | `VendorRepository` |
| `storeKeeperMap`, `load()` | `StorekeeperRepository` (over Django's `User`) |
| `transactionMap`, `transactionList`, `transactionItemList`, `maxId`, `load()`, `store()` | `SaleRepository` |

**Mechanics:**
1. Write tests for the lookups the Managers offer (find by code, exists, case rules, numbering).
2. Create `Repository` with `get`, `exists`, `all`, `count`, `save`.
3. Create one subclass per table; move each in-memory index into a query method.
4. Replace `Category.objects` in `inventory/services.py` and `Member.objects` in `members/services.py` with a repository; give each service function an optional `repository` parameter.
5. Run Member A's 44 tests: they pass unchanged.
6. Add tests that run the services on a fake repository with no database.

**Behaviour preserved (tests):**

| Behaviour | Legacy | New | Test |
|---|---|---|---|
| Category lookup ignores case | `getCategory` upper-cases the key | `CategoryRepository.get(" clo ")` finds `CLO` | `test_find_is_case_insensitive_and_trims` |
| Member ids are case-sensitive | `memberMap.get(id)` | `MemberRepository.get("x437f356")` → nothing | `test_member_ids_are_case_sensitive_as_in_legacy` |
| Unknown key | `null` | `None` | `test_missing_code_gives_none_not_an_error` |
| Duplicate category message | "Category CLO already existed. Please input again" | same text | `test_duplicate_code_is_rejected` (Member A), `test_duplicate_rule_works_against_the_fake` |
| Product numbering (BR-04) | `MUG/1`, `MUG/2` → next `MUG/3` | same | `test_next_code_is_highest_number_in_the_category_plus_one` |
| Understock list (BR-05) | `quantity <= threshold` | same | `test_understock_list` |
| New sale id (BR-15) | `++maxId` | `SaleRepository.next_id()`; a saved sale gets max + 1 | `test_new_sale_gets_highest_id_plus_one` |
| Report date range (BR-17) | inclusive start and end | `between(start, end)` | `test_sales_between_two_dates_inclusive` |

**Defect removed, P1:** in the legacy system, after any new sale, every earlier member sale is rewritten as `PUBLIC` (`TransactionManager.java:78-80` loads the wrong customer, then `store()` rewrites the whole file). The repository never rewrites existing rows.

| Test | Legacy result (probe P1) | New result |
|---|---|---|
| Save sale 1 for member `F42563743156`, then save a new public sale, then read sale 1 again | `1,CLO/1,PUBLIC,2,2013-09-28` | member is still `F42563743156` (`test_earlier_member_sales_keep_their_member_after_a_new_sale`) |

**Testability gained:** `ServiceUsesTheRepositoryItIsGivenTests` and `MemberServiceWithoutDatabaseTests` use Django's `SimpleTestCase`, which **forbids** database access. They pass, which proves the services reach the data only through the repository.

| Implementation | |
|---|---|
| Commit | `50a7ba3` |
| Code | `reengineered/core/repository.py`; `repositories.py` in `inventory/`, `members/`, `discounts/`, `vendors/`, `sales/`, `accounts/`; `inventory/services.py`, `members/services.py` |
| Tests | `inventory/tests/test_repositories.py` (16), `members/tests/test_member_repository.py` (6), `vendors/tests/test_vendors.py` (4), `sales/tests/test_sales.py` (14): 40 tests, all passing; the discount repository is tested in `discounts/tests/test_discount_model.py` |

---

## B2: Replace `toString()` serialisation with an explicit mapper

| | |
|---|---|
| **Smell** | The storage format has no definition. A line in a data file is whatever `toString()` prints, and reading is done by position (`a[0]`, `a[1]`, `a[4]` …) in a different class. Display and storage are the same method. |
| **Found in** | Writing: `Product.java:52-57`, `Category.java:26-30`, `Member.java:40-44`, `Discount.java:45-54`, `TransactionItem.java:39-50`. Reading: `load()` in each Manager, e.g. `ProductManager.java:50-55`. Splitting: `Util.java:47-50`. |
| **Traces to** | DS-1, DS-8; defects P1 and P4; limitation L-02 |
| **Evidence** | Probe P4: storing a product named `Mug, Large` and loading it again gives name `Mug`, description `Large`, quantity 0, price 10.0. `5-data-smells.txt` DS-8: no file has a header or a quote character. |
| **Why it matters** | A comma typed into a name silently shifts every later column. Nobody can change how a product is shown without changing the file format. Conventions such as `ALWAYS`, `-1`, `M`/`A` and `PUBLIC` are scattered over the classes that read and write them. |

### Before (legacy)

```java
// Product.java:52 - this IS the file format
@Override
public String toString() {
    return Arrays.asList(id, name, description, quantity, price,
            barcode, threshold, orderQuantity).stream()
            .map(Object::toString)
            .collect(Collectors.joining(","));
}

// ProductManager.java:50 - reading the same line back, by position
String id = a[0], name = a[1], description = a[2];
double price = Util.parseDoubleOrDefault(a[4], 0);
int quantity = Util.parseIntOrDefault(a[3], 0),
        barcode = Util.parseIntOrDefault(a[5], 0), ...

// Util.java:47 - no quoting, no escaping
public static String[] splitCsv(String string) {
    if (string == null) return new String[0];
    return string.split(",", -1);
}

// TransactionItem.java:46 - a sale line repeats its header on every row
return Arrays.asList(parentId, productId, customer.getId(),
        quantity, Util.formatDateOrDefault(parent.getDate(), null)).stream() ...
```

### After

Storage is defined by the table (the model fields). `__str__` is for display only:

```python
# inventory/models.py
class Product(models.Model):
    code = models.CharField(max_length=12, unique=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=100)
    quantity = models.PositiveIntegerField(default=0)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    barcode = models.PositiveBigIntegerField(unique=True)
    ...
    def __str__(self):
        return f"{self.code} {self.name}"          # display only
```

The legacy format is described in exactly one place, `reengineered/legacy_import/mappers.py`, with one function per file:

```python
def map_product(row, category):
    """Products.dat: id, name, description, quantity, price, barcode, threshold, orderQuantity"""
    code, name, description, quantity, price, barcode, threshold, order_quantity = _columns(
        row, 8, "id, name, description, quantity, price, barcode, threshold, orderQuantity")
    if category is None:
        raise RowError(f"category '{product_category_code(code)}' of product '{code}' does not exist")
    return _validated(Product(
        code=code, category=category, name=name, description=description,
        quantity=_whole_number(quantity, "quantity"),
        price=Money(_decimal(price, "price")).amount,
        barcode=_whole_number(barcode, "barcode"),
        threshold=_whole_number(threshold, "threshold"),
        order_quantity=_whole_number(order_quantity, "orderQuantity"),
    ))

def map_discount(row):
    """Discounts.dat: code, description, startDate|ALWAYS, periodDays|ALWAYS, percent, M|A"""
    ...
    start_date=None if start.upper() == ALWAYS else _date(start, "startDate"),
    period_days=None if period.upper() == ALWAYS else _whole_number(period, "periodDays"),
    applies_to=flags[applicable.upper()],            # M -> MEMBER, A -> ALL
```

Rows are read with Python's `csv` module, which understands quoted fields (`legacy_import/importer.py`):

```python
with open(path, encoding="utf-8", newline="") as handle:
    reader = csv.reader(handle)
```

| Legacy convention | Where it was handled | Now handled in one place |
|---|---|---|
| `ALWAYS` (date and period) | `DiscountManager.load` 36-37, `Discount.toString` 49-50, table model 130-132 | `map_discount` → `None` |
| `M` / `A` | `DiscountManager.load` 39, `Discount.toString` 52, table model 136 | `map_discount` → `MEMBER` / `ALL` |
| `-1` loyalty | `MemberManager.load` 38, `Member`, `DiscountManager`, `ConfirmPaymentDialog` | `map_member` → `Member.from_legacy` (A1) |
| `PUBLIC` | `TransactionManager.load` 78, `PublicCustomer`, `TransactionItem.toString` | `map_transaction` → no member |
| category inside `CLO/1` | `ProductManager.load` 66-68 | `product_category_code` → foreign key |

**Mechanics:**
1. Define the tables (models and migrations), so the storage format exists independently of any `toString`.
2. Write one mapper per legacy file with every column named; write a test per column.
3. Move each legacy convention into its mapper.
4. Read rows with the `csv` module instead of `split(",")`.
5. Keep `__str__` for display only.

**Behaviour preserved (tests):**

| Legacy row | Legacy object | New object | Test |
|---|---|---|---|
| `MUG/1,Centenary Mug,A really nice mug this time,525,10.25,9876,25,150` | id, name, description, 525, 10.25, 9876, 25, 150 | same values in named fields | `test_every_column_goes_to_a_named_field` |
| `Yan Martel,F42563743156,150` (name first, then id) | member `F42563743156`, 150 points | same | `test_legacy_column_order_is_name_then_id` |
| `Ang Lee,R64565FG4,-1` | points `-1` | 0 points, first purchase | `test_minus_one_becomes_never_purchased` |
| `MEMBER_FIRST,…,ALWAYS,ALWAYS,20,M` | start `null`, period `-1`, member only | start `None`, period `None`, `MEMBER` | `test_always_becomes_none_and_m_becomes_member` |
| `2,STA/1,PUBLIC,1,2013-09-29` | public customer | no member | `test_public_becomes_no_member` |
| Price `12.5`, `2` | `double` 12.5, 2.0 | `12.50`, `2.00` | `test_price_always_has_two_decimals` |

**Defect removed, P4:**

| Input | Legacy result (probe P4) | New result | Test |
|---|---|---|---|
| Product name `Mug, Large`, description `Big`, quantity 10 … | reloaded as name `Mug`, description `Large`, quantity 0, price 10.0 | name `Mug, Large` and all other fields unchanged after import and reload | `test_comma_inside_a_quoted_name_stays_in_the_name`, `test_quoted_comma_survives_import_and_reload` |
| The same line **without** quotes (9 fields instead of 8) | accepted, columns shifted | rejected: "expected 8 columns … found 9" | `test_unquoted_comma_is_reported_not_silently_shifted` |

| Implementation | |
|---|---|
| Commit | `6888450` (mappers); table definitions in `0b6ce42` |
| Code | `reengineered/legacy_import/mappers.py`; `models.py` in `inventory/`, `vendors/`, `discounts/`, `sales/` |
| Tests | `legacy_import/tests/test_mappers.py`: 24 tests, all passing (no database needed) |

---

## B3: Replace swallowed errors with validated row-level loading

| | |
|---|---|
| **Smell** | Errors are hidden. A problem while loading data has one of three outcomes, and none of them tells the user: the row is skipped without a message; an unreadable value is replaced by 0, `-1` or "no date"; or an exception escapes and the program cannot start. Other failures are printed with `printStackTrace()` to a console the storekeeper never sees. |
| **Found in** | `printStackTrace()`: 16 calls in 7 Managers. Silent skips in `load()`: `CategoryManager.java:41-42`, `MemberManager.java:43`, `DiscountManager.java:45`, `ProductManager.java:62, 64, 71`, `VendorManager.java:44`. Silent defaults: `Util.java:23-36`, used at 21 places. |
| **Traces to** | S-09, S-14; defect P5; limitations L-03, L-15 |
| **Evidence** | SonarQube rule S4507 (16 issues) and S1166 (18 issues). Probe P5: one malformed line gives `ArrayIndexOutOfBoundsException: Index 1 out of bounds for length 1` and the application does not start. `3-code-smells.txt` S-09 and S-14. |
| **Why it matters** | Data can be lost or changed during loading and nobody finds out. The next `store()` then writes the damaged state back over the file. A typing mistake in one line stops the whole shop from opening. |

### Before (legacy)

```java
// CategoryManager.java:36 - three different outcomes, no message for any of them
stream.map(Util::splitCsv).forEach(a -> {
    String id = a[0], name = a[1];                      // short line -> exception, program stops (P5)
    ...
    if (categoryMap.containsKey(requestedId)) return;   // duplicate: dropped silently
    if (requestedId.length() != 3) return;              // invalid: dropped silently
    ...
});
} catch (IOException e) {
    e.printStackTrace();                                // missing file: start with no data
}

// Util.java:23 - an unreadable number quietly becomes the default
public static int parseIntOrDefault(String string, int defaultValue) {
    try { return Integer.parseInt(string); }
    catch (NumberFormatException e) { return defaultValue; }
}

// DiscountManager.java:36 - a mistyped date becomes null, which means "always valid"
Date start = Util.parseDateOrDefault(a[2], null);
```

### After

A row that cannot be used raises `RowError` with a reason a person can read (`legacy_import/mappers.py`):

```python
def _whole_number(text, column, minimum=0):
    try:
        number = int(text)
    except ValueError:
        raise RowError(f"{column} '{text}' is not a whole number") from None
    if minimum is not None and number < minimum:
        raise RowError(f"{column} {number} is below {minimum}")
    return number
```

The importer has one loop for every file. Each row is counted, then either imported or rejected (`legacy_import/importer.py`):

```python
def _load(self, filename, handle_row):
    result = self._start(filename)
    for line, row in self._rows(filename):
        result.read += 1
        try:
            handle_row(row)
        except RowError as error:
            self._reject(result, line, row, str(error))     # record it and carry on
        else:
            result.imported += 1
    return result

def _reject(self, result, line, row, reason):
    result.rejected.append(RejectedRow(result.file, line, ",".join(row), reason))
    logger.warning("Rejected %s line %s: %s", result.file, line, reason)
```

The outcome is an object, not a console message (`legacy_import/report.py`):

```python
@dataclass
class ImportResult:
    file: str
    read: int = 0
    imported: int = 0
    rejected: list[RejectedRow] = field(default_factory=list)

    @property
    def balanced(self) -> bool:
        return self.read == self.imported + len(self.rejected)
```

The whole run is one transaction, and problems go to Python's `logging` (logger `pos.legacy_import`, configured in `pos/settings.py`):

```python
with transaction.atomic():
    self._import_categories()
    ...
    if self.strict and self.report.rejected:
        raise LegacyImportError(f"strict mode: {len(self.report.rejected)} row(s) rejected, nothing was imported")
```

What the user sees when one line is wrong:

```text
1. Rows per legacy file
   File                Read  Imported  Rejected   Check
   Products.dat          11        10         1   OK
2. Rejected rows
   Products.dat line 11: expected 8 columns (id, name, description, quantity, price, barcode, threshold, orderQuantity), found 1
      this line is not a product
```

**Mechanics:**
1. Write a test for each bad input: what must be reported, and that the good rows still arrive.
2. Introduce `RowError` and make each converter raise it with the column name and the bad value.
3. Introduce `ImportResult`, `RejectedRow` and `ImportReport`.
4. Put the count / try / reject loop in one method used by every file.
5. Wrap the run in `transaction.atomic()`; add `--strict`.
6. Send rejections to the `pos.legacy_import` logger; never write a password to the report or the log.

**Behaviour compared (tests):**

| Input | Legacy | New | Test |
|---|---|---|---|
| A line with too few columns (P5) | exception, application cannot start | that line rejected with a reason; the other 10 products and all later files import | `test_malformed_row_is_rejected_and_the_rest_still_import` |
| Duplicate category, member or barcode | second row dropped, no message | second row dropped **and reported** ("category CLO appears more than once") | `test_duplicate_keys_are_reported` |
| Product in a category that does not exist | dropped, no message | reported | `test_product_in_unknown_category_is_reported` |
| Sale line for an unknown product | stack trace on the console; an empty sale is created | line reported; no empty sale | `test_sale_line_for_unknown_product_or_member_is_reported` |
| Repeated product inside one sale | quantities added together | same | `test_repeated_product_in_one_sale_is_merged_like_legacy` |
| Data file missing | stack trace; program starts with an empty list | import stops, **nothing** is changed | `test_missing_file_stops_the_import_and_changes_nothing` |
| Rejection | `printStackTrace()` | `WARNING pos.legacy_import: Rejected Products.dat line 11: …` | `test_rejection_goes_to_the_log_not_to_a_stack_trace` |
| Every row accounted for | not possible | read = imported + rejected for each file | `test_every_row_is_accounted_for` |
| Valid sample data | all rows load | 57 read, 57 imported, 0 rejected | `test_no_row_is_rejected_and_none_is_lost` |

| Implementation | |
|---|---|
| Commit | `1c84b29` |
| Code | `reengineered/legacy_import/importer.py`, `report.py`, `management/commands/import_legacy.py`; `LOGGING` in `pos/settings.py` |
| Tests | `legacy_import/tests/test_import_rejections.py` (18) and `test_import_sample.py` (24): 42 tests, all passing |

---

## Intentional deviations from legacy behaviour

Each is a place where keeping the legacy behaviour would keep a defect. Each has a test.

| ID | Deviation | Legacy behaviour | Reason | Test |
|---|---|---|---|---|
| D-B1 | A member who appears in a sale is not a first-time buyer | `Ang Lee,R64565FG4,-1` would get `MEMBER_FIRST` although sale 3 is his | The two files contradict each other (DS-11); the sales history is the record of what happened | `test_deviation_d_b1_ang_lee_has_a_sale_so_he_is_not_a_first_time_buyer` |
| D-B2 | A discount percent must be between 0 and 100 | any number accepted | above 100 the total becomes negative | `test_percent_outside_0_to_100_is_rejected` |
| D-B3 | An unreadable number or date in a data file rejects the row | replaced by 0, `-1` or "no date" | a mistyped date made a promotion permanent; a mistyped quantity became 0 | `test_bad_number_is_reported_instead_of_becoming_zero`, `test_a_mistyped_date_is_reported_not_turned_into_always` |
| D-B4 | A missing data file stops the import | program starts with an empty list and later overwrites the file | an empty product list is not a valid starting state | `test_missing_file_stops_the_import_and_changes_nothing` |
| D-B5 | A sale line for an unknown member is rejected | shown as `PUBLIC` | a sale cannot point to a member that does not exist; a person must decide | `test_sale_line_for_unknown_product_or_member_is_reported` |

No sample row is affected by D-B2 to D-B5. D-B1 affects one member.

---

## Traceability

| Finding | Refactoring | Verified by |
|---|---|---|
| S-01 Managers with mixed responsibilities | B1 | repository tests; services run on a fake repository |
| S-02 Duplicated `load()`/`store()` | B1 | one `Repository` base class; one `_load` loop in the importer |
| S-09 Swallowed exceptions (16 `printStackTrace`) | B3 | `test_rejection_goes_to_the_log_not_to_a_stack_trace` |
| S-14 Error-hiding defaults | B3 | mapper tests for bad numbers and dates |
| DS-1, DS-8 No defined storage format | B2 | mapper tests, schema in `07-data-restructuring.md` §5.3 |
| P1 Member sales rewritten as `PUBLIC` | B1 | `test_earlier_member_sales_keep_their_member_after_a_new_sale` |
| P4 Comma corrupts a row | B2 | `test_quoted_comma_survives_import_and_reload` |
| P5 One bad line stops start-up | B3 | `test_malformed_row_is_rejected_and_the_rest_still_import` |
