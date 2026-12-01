# Phase 5: Data Restructuring

**Owner:** Member B (Suleman Ahmadzai)
**Builds on:** the legacy data dictionary (`02-legacy-system-documentation.md` §2.3), the data smells DS-1 to DS-12 (`06-reverse-engineering.md`) and Member A's `Category`, `Member` and `Money`.
**Brief:** "Redesign and normalize the data model. Migrate to a relational database and resolve data inconsistencies."

This document covers four things:

1. the new relational schema and why each table looks the way it does;
2. the normalisation argument (1NF, 2NF, 3NF);
3. the migration of the legacy `.dat` files into the database;
4. the proof that nothing was lost or changed by accident.

---

## 5.1 Method and tools

| Tool | Used for | Evidence |
|---|---|---|
| Django 5.2 migrations | Create the tables, keys and constraints from the model classes | `reengineered/*/migrations/`, script section 1 |
| Django ORM (through repositories) | All reads and writes of the new system | `reengineered/*/repositories.py` |
| Python `csv` module | Read the legacy files, including quoted fields | `reengineered/legacy_import/importer.py` |
| `import_legacy` management command | Run the migration and print the validation report | script section 2 |
| `sqlite3` command-line shell | Look at the schema and the rows **without** our own code | script sections 3, 4, 5 |
| `awk`, `sort`, `uniq`, `grep` | Count and sum the legacy files independently of the importer | script section 4 |
| Django test runner | 127 automated tests of the data layer | script section 6 |
| Django admin (read-only) | Browse the migrated tables in a browser | `screenshots/member-b-db/` |

Everything in this document can be reproduced with one script. It builds a throw-away database, so the development database is not touched:

```bash
./analysis/data-migration/run-migration.sh        # all sections
./analysis/data-migration/run-migration.sh 2      # one section
```

| Section | What it does | Saved output |
|---|---|---|
| 1 | Creates the schema on an empty database | `analysis/data-migration/output/1-create-schema.txt` |
| 2 | Imports `legacy-pos/data-sample` and prints the validation report | `2-import-report.txt` |
| 3 | Prints the schema as the database holds it | `3-schema.sql` |
| 4 | Compares file counts and sums with table counts and sums | `4-independent-checks.txt` |
| 5 | Shows each data smell in the file and then in the database | `5-before-after.txt` |
| 6 | Runs the automated tests | `6-tests.txt` |

---

## 5.2 Starting point: the legacy data

The legacy system keeps its data in eleven comma-separated text files. The recovered data model and the full smell catalogue are in `06-reverse-engineering.md`. The problems that drive the new design are:

| ID | Problem in the files | Example from `data-sample/` |
|---|---|---|
| DS-1 | Member and date are repeated on every line of a sale | `1,CLO/1,F42563743156,2,2013-09-28` and `1,MUG/1,F42563743156,3,2013-09-28` |
| DS-2 | A sale line has no price, discount, points or payment | every line of `Transactions.dat` has 5 columns |
| DS-3 | The category of a product is only the text before the slash | `CLO/1,Centenary Jumper,...` |
| DS-4 | The category of a vendor list is in the file name; the same 4 vendors are typed into 5 files | `VendorsCLO.dat` … `VendorsSTA.dat`, identical checksums |
| DS-5 | Special values instead of types | `ALWAYS`, `M`/`A`, loyalty `-1` |
| DS-6 | A fake member id for walk-in customers | `2,STA/1,PUBLIC,1,2013-09-29` |
| DS-7 | Passwords in readable text | `Storekeepers.dat` |
| DS-8 | No header, no quoting, no types, no constraints | a comma in a name shifts every later column (defect P4) |
| DS-11 | Two files contradict each other | `Ang Lee,R64565FG4,-1` (never purchased) but `3,STA/2,R64565FG4,2,2013-09-30` |

---

## 5.3 The new schema

### 5.3.1 Tables

`category` and `member` were created by Member A (refactorings A1 and A2). Member B added the other six tables. Django names a table `<app>_<model>`.

| Table | Columns | Keys and constraints | Fixes |
|---|---|---|---|
| `inventory_category` (A) | `code`, `name` | PK `code` (3 letters, upper-case) | – |
| `inventory_product` | `id`, `code`, `category_id`, `name`, `description`, `quantity`, `price`, `barcode`, `threshold`, `order_quantity` | PK `id`; `code` unique; `barcode` unique; FK `category_id` → category; `quantity`, `threshold`, `order_quantity` ≥ 0; `price` ≥ 0, `DECIMAL(10,2)` | DS-3, DS-8 |
| `vendors_vendor` | `id`, `name`, `description` | PK `id`; `name` unique | DS-4 |
| `vendors_vendorcategory` | `id`, `vendor_id`, `category_id`, `position` | FK → vendor; FK → category; unique (`vendor_id`, `category_id`) | DS-4 |
| `members_member` (A) | `id`, `member_id`, `name`, `loyalty_points`, `has_purchased` | PK `id`; `member_id` unique; `loyalty_points` ≥ 0 | DS-5 |
| `discounts_discount` | `code`, `description`, `start_date`, `period_days`, `percent`, `applies_to` | PK `code` (upper-case); `start_date` and `period_days` may be NULL; `percent` between 0 and 100, `DECIMAL(5,2)`; `applies_to` is `MEMBER` or `ALL` | DS-5 |
| `sales_sale` | `id`, `date`, `member_id`, `discount_code`, `discount_percent`, `discount_amount`, `points_redeemed`, `points_earned`, `amount_paid` | PK `id` (keeps the legacy transaction number); FK `member_id` → member, NULL = walk-in customer; FK `discount_code` → discount, may be NULL; amounts and points ≥ 0 | DS-1, DS-2, DS-6 |
| `sales_saleline` | `id`, `sale_id`, `product_id`, `quantity`, `unit_price` | FK → sale; FK → product; unique (`sale_id`, `product_id`); `quantity` > 0; `unit_price` ≥ 0 | DS-1, DS-2 |
| `auth_user` (Django) | `username`, `password` (hash), … | `username` unique | DS-7 |

A storekeeper is a row in Django's own `auth_user` table. We did not write a storekeeper table because Django already stores a salted password hash and checks it at login.

### 5.3.2 ER diagram

The diagram is produced from the model classes by `analysis/data-migration/schema_diagram.py`, so it always matches the code. `PK` = primary key, `FK` = foreign key, `UK` = unique.

```mermaid
erDiagram
    inventory_category {
        varchar code PK
        varchar name
    }
    inventory_product {
        bigint id PK
        varchar code UK
        varchar category_id FK
        varchar name
        varchar description
        integer quantity
        decimal price
        bigint barcode UK
        integer threshold
        integer order_quantity
    }
    vendors_vendor {
        bigint id PK
        varchar name UK
        varchar description
    }
    vendors_vendorcategory {
        bigint id PK
        bigint vendor_id FK
        varchar category_id FK
        integer position
    }
    members_member {
        bigint id PK
        varchar member_id UK
        varchar name
        integer loyalty_points
        boolean has_purchased
    }
    discounts_discount {
        varchar code PK
        varchar description
        date start_date "NULL allowed"
        integer period_days "NULL allowed"
        decimal percent
        varchar applies_to
    }
    sales_sale {
        bigint id PK
        date date
        bigint member_id FK "NULL allowed"
        varchar discount_code FK "NULL allowed"
        decimal discount_percent "NULL allowed"
        decimal discount_amount "NULL allowed"
        integer points_redeemed "NULL allowed"
        integer points_earned "NULL allowed"
        decimal amount_paid "NULL allowed"
    }
    sales_saleline {
        bigint id PK
        bigint sale_id FK
        bigint product_id FK
        integer quantity
        decimal unit_price
    }
    inventory_category ||--o{ inventory_product : "category_id"
    vendors_vendor ||--o{ vendors_vendorcategory : "vendor_id"
    inventory_category ||--o{ vendors_vendorcategory : "category_id"
    members_member |o--o{ sales_sale : "member_id"
    discounts_discount |o--o{ sales_sale : "discount_code"
    sales_sale ||--o{ sales_saleline : "sale_id"
    inventory_product ||--o{ sales_saleline : "product_id"
```

How to read the lines: one category has many products; one sale has many sale lines; a sale has zero or one member and zero or one discount.

### 5.3.3 The schema as the database holds it

This is not our description of the schema. It is what the `sqlite3` shell prints for the product table after the migrations ran (script section 3, full listing in `3-schema.sql`):

```sql
CREATE TABLE IF NOT EXISTS "inventory_product" (
    "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
    "code" varchar(12) NOT NULL UNIQUE,
    "name" varchar(100) NOT NULL,
    "description" varchar(255) NOT NULL,
    "quantity" integer unsigned NOT NULL CHECK ("quantity" >= 0),
    "price" decimal NOT NULL,
    "barcode" bigint unsigned NOT NULL UNIQUE CHECK ("barcode" >= 0),
    "threshold" integer unsigned NOT NULL CHECK ("threshold" >= 0),
    "order_quantity" integer unsigned NOT NULL CHECK ("order_quantity" >= 0),
    "category_id" varchar(3) NOT NULL REFERENCES "inventory_category" ("code") DEFERRABLE INITIALLY DEFERRED,
    CONSTRAINT "product_price_not_negative" CHECK ("price" >= '0')
);
```

![Terminal: the Django migrations create the schema on an empty database](screenshots/member-b/b07-create-schema.png)

![Terminal: the schema of the new tables as the sqlite3 shell prints it](screenshots/member-b/b09-schema.png)

### 5.3.4 Rules the database now enforces

In the legacy system a bad value was accepted by the file and only (sometimes) noticed by the code. Now the database refuses it, whoever writes to it. Script section 5 tries seven bad statements directly in `sqlite3`; every one fails:

```text
sqlite> update inventory_product set quantity = -1 where code = 'CLO/1';
   -> Error: stepping, CHECK constraint failed: quantity (19)
sqlite> update inventory_product set category_id = 'XXX' where code = 'CLO/1';
   -> Error: stepping, FOREIGN KEY constraint failed (19)
sqlite> update inventory_product set barcode = 1235 where code = 'CLO/1';
   -> Error: stepping, UNIQUE constraint failed: inventory_product.barcode (19)
sqlite> update discounts_discount set percent = 150 where code = 'CENTENARY';
   -> Error: stepping, CHECK constraint failed: discount_percent_between_0_and_100 (19)
sqlite> insert into sales_saleline (sale_id, product_id, quantity, unit_price) values (1, 1, 0, 1);
   -> Error: stepping, CHECK constraint failed: sale_line_quantity_positive (19)
sqlite> update sales_sale set member_id = 999 where id = 2;
   -> Error: stepping, FOREIGN KEY constraint failed (19)
sqlite> delete from inventory_category where code = 'CLO';
   -> Error: stepping, FOREIGN KEY constraint failed (19)
```

The last line also protects business rule BR-18 (no record is deleted): a category that still has products cannot be removed.

---

## 5.4 Normalisation

For each normal form: what the rule says in one sentence, where the legacy files break it, and how the new schema meets it.

### First normal form (1NF): one value per field, no repeating groups

| Legacy problem | Evidence | New schema |
|---|---|---|
| The product id `CLO/1` holds two facts in one field: the category `CLO` and the number `1`. The code takes it apart with `id.split("/")` (`ProductManager.java:66`). | `Products.dat` column 1 | `category_id` is its own column with a foreign key. |
| The vendor files have no category column at all. The category is in the file **name** (`VendorManager.java:40` reads characters 7–10). | `VendorsCLO.dat` | `vendors_vendorcategory` has a `category_id` column. |
| A sale is a repeating group: several lines that share one id. | `Transactions.dat` lines 1 and 2 | One row in `sales_sale`, one row per product in `sales_saleline`. |
| Fields hold text where a date or a number is meant. | `ALWAYS` in the date column of `Discounts.dat` | Typed columns; "no value" is NULL. |

We keep the product `code` (`CLO/1`) as a second, unique column. The storekeeper sees and types this code, and rule BR-04 defines how it is numbered, so it is real business data. It is no longer the place where the category is *stored*: the model checks on every save that the prefix of the code equals `category_id` (`Product.clean()`, test `test_code_prefix_must_agree_with_the_category`).

### Second normal form (2NF): every column depends on the whole key

The key of a line in `Transactions.dat` is (transaction id, product id). The member and the date depend only on the transaction id, which is only part of that key:

```text
1,CLO/1,F42563743156,2,2013-09-28      member and date written twice
1,MUG/1,F42563743156,3,2013-09-28      for the same sale
```

Nothing stops the two lines from disagreeing. In the new schema the member and the date are columns of `sales_sale` (key: sale id), and `sales_saleline` keeps only what depends on the sale **and** the product: `quantity` and `unit_price`. The importer rejects a legacy line that disagrees with the first line of its sale (test `test_line_that_contradicts_its_sale_header_is_reported`).

The vendor files break the same rule in another way: the vendor's description depends only on the vendor, not on the (vendor, category) pair, yet it is typed again in every file. Now the description is stored once in `vendors_vendor`.

### Third normal form (3NF): no column depends on another non-key column

| Table | Check |
|---|---|
| `inventory_product` | Name, description, quantity, price, barcode, threshold and order quantity describe the product only. The category **name** is not copied into the product; it is read through the foreign key. |
| `members_member` | Points and `has_purchased` describe the member only. |
| `discounts_discount` | All columns describe the discount only. |
| `vendors_vendorcategory` | `position` describes the pair (vendor, category). |
| `sales_sale`, `sales_saleline` | See the three deliberate exceptions below. |

Three columns look like 3NF violations and are kept on purpose. Each records what was true **at the moment of the sale**, which is a fact about the sale and not about the product or discount as it is today:

| Column | Why it is not derived |
|---|---|
| `sales_saleline.unit_price` | The price charged. If we read `product.price` instead, changing a price would rewrite the value of every past sale. This is exactly what the legacy system does (DS-2). Test: `test_unit_price_is_frozen_on_the_sale_line`. |
| `sales_sale.discount_percent` | The percent applied on that day. |
| `sales_sale.discount_amount` | The rounded amount printed on the receipt. Member A's deviation D-A3 shows that rounding matters by one cent, so the amount printed is stored and not recalculated. |

These stored values are what makes a past receipt reproducible, which the legacy data cannot do (limitation L-07).

---

## 5.5 The migration

### 5.5.1 Command

```bash
cd reengineered
python manage.py migrate                                  # create the tables
python manage.py import_legacy ../legacy-pos/data-sample   # load the legacy files
python manage.py import_legacy <folder> --strict          # import nothing if any row is rejected
```

### 5.5.2 How it works

```mermaid
flowchart LR
    F[".dat files"] -->|"csv module, UTF-8"| R["rows as lists of text"]
    R -->|"mappers.py: one function per file"| O["model objects, validated"]
    O -->|"repositories"| D[("database")]
    R -.->|"row cannot be mapped or saved"| X["rejected row: file, line, reason"]
    X --> P["ImportReport + log"]
    D --> P
```

1. **Read.** Each file is opened as UTF-8 and read with Python's `csv` module. A quoted field such as `"Mug, Large"` stays one value (fixes defect P4).
2. **Map.** `legacy_import/mappers.py` has one function per legacy file. It names every column and converts the legacy conventions (refactoring B2).
3. **Save.** The object is saved through its repository (refactoring B1). The model's own `clean()` rules run on every save (Member A's refactoring A2).
4. **Reject, do not crash.** A row that fails step 2 or 3 is recorded with its file, line number and reason, and the import continues (refactoring B3).
5. **All or nothing.** The whole run is one database transaction. If a file is missing or unreadable, everything is rolled back and the database is left as it was.
6. **Run once.** The command refuses to run on a database that already holds POS data, so data cannot be loaded twice.

### 5.5.3 Load order

A table is loaded only after the tables it points to:

| Step | File(s) | Table(s) | Needs |
|---|---|---|---|
| 1 | `Category.dat` | `inventory_category` | – |
| 2 | `Vendors<CAT>.dat` (5 files) | `vendors_vendor`, `vendors_vendorcategory` | category |
| 3 | `Products.dat` | `inventory_product` | category |
| 4 | `Members.dat` | `members_member` | – |
| 5 | `Discounts.dat` | `discounts_discount` | – |
| 6 | `Storekeepers.dat` | `auth_user` | – |
| 7 | `Transactions.dat` | `sales_sale`, `sales_saleline` | product, member |

### 5.5.4 Column mapping

| Legacy file and column | New table.column | Conversion |
|---|---|---|
| `Category.dat` 1 code | `inventory_category.code` | trimmed, upper-case (A2) |
| `Category.dat` 2 name | `inventory_category.name` | trimmed |
| `Products.dat` 1 id | `inventory_product.code` **and** `.category_id` | prefix before `/` looked up as a category |
| `Products.dat` 2–3 name, description | `.name`, `.description` | trimmed |
| `Products.dat` 4 quantity | `.quantity` | whole number ≥ 0 |
| `Products.dat` 5 price | `.price` | decimal with 2 places (`12.5` → `12.50`) |
| `Products.dat` 6 barcode | `.barcode` | whole number, unique |
| `Products.dat` 7–8 threshold, orderQuantity | `.threshold`, `.order_quantity` | whole numbers ≥ 0 |
| `Members.dat` 1 name, 2 memberId | `members_member.name`, `.member_id` | trimmed |
| `Members.dat` 3 loyaltyPoints | `.loyalty_points`, `.has_purchased` | `-1` → 0 points and `False`; `n ≥ 0` → n and `True` (`Member.from_legacy`, A1) |
| `Discounts.dat` 1–2 code, description | `discounts_discount.code`, `.description` | code upper-case |
| `Discounts.dat` 3 startDate | `.start_date` | `ALWAYS` → NULL, else a date |
| `Discounts.dat` 4 periodDays | `.period_days` | `ALWAYS` → NULL, else whole number ≥ 0 |
| `Discounts.dat` 5 percent | `.percent` | decimal 0–100 |
| `Discounts.dat` 6 M/A | `.applies_to` | `M` → `MEMBER`, `A` → `ALL` |
| `Vendors<CAT>.dat` file name | `vendors_vendorcategory.category_id` | the three letters after `Vendors` |
| `Vendors<CAT>.dat` 1–2 name, description | `vendors_vendor.name`, `.description` | stored once per vendor |
| `Vendors<CAT>.dat` line order | `vendors_vendorcategory.position` | 1, 2, 3 … inside each file |
| `Storekeepers.dat` 1 name | `auth_user.username` | unchanged (case-sensitive, BR-01) |
| `Storekeepers.dat` 2 password | `auth_user.password` | salted PBKDF2-SHA256 hash |
| `Transactions.dat` 1 transactionId | `sales_sale.id` | kept, so old receipts keep their numbers |
| `Transactions.dat` 2 productId | `sales_saleline.product_id` | looked up by product code |
| `Transactions.dat` 3 memberId | `sales_sale.member_id` | `PUBLIC` → NULL, else looked up |
| `Transactions.dat` 4 quantity | `sales_saleline.quantity` | whole number ≥ 1 |
| `Transactions.dat` 5 date | `sales_sale.date` | a date |
| *(not in the file)* | `sales_saleline.unit_price` | the product's current price (assumption A-B1) |
| *(not in the file)* | `sales_sale.discount_*`, `points_*`, `amount_paid` | NULL |

---

## 5.6 Data inconsistencies and how each was resolved

| # | Inconsistency | Decision | Rows | Trace |
|---|---|---|---|---|
| 1 | Walk-in customer written as member `PUBLIC` | `member_id` = NULL | 1 sale | DS-6 |
| 2 | Loyalty `-1` means "never purchased" | 0 points, `has_purchased = False` | 1 member | DS-5, A1 |
| 3 | `ALWAYS` in the start-date and period columns | NULL | 2 + 2 values | DS-5 |
| 4 | `M` / `A` flag | `MEMBER` / `ALL` | 5 discounts | DS-5 |
| 5 | The same 4 vendors in 5 files | 4 vendor rows + 20 link rows; 16 repeated rows removed | 20 lines | DS-4 |
| 6 | Category only inside the product id | Foreign key `category_id` | 10 products | DS-3 |
| 7 | Member and date repeated on each sale line | Stored once in `sales_sale` | 4 lines → 3 sales | DS-1 |
| 8 | Sale lines have no price | `unit_price` = the product's price in `Products.dat` (**assumption A-B1**) | 4 lines | DS-2 |
| 9 | Sales have no discount, points or payment | Left NULL: we do not invent data | 3 sales | DS-2 |
| 10 | Passwords in readable text | Stored as a salted hash; the old password still logs in | 2 users | DS-7 |
| 11 | Ang Lee (`R64565FG4`) has `-1` = never purchased, but sale 3 is his | The sales history wins: `has_purchased = True`, points stay 0 (**deviation D-B1**) | 1 member | DS-11 |
| 12 | Prices written as `2`, `12.5`, `21.45` | Always two decimals: `2.00`, `12.50`, `21.45` | 10 products | DS-12, A3 |
| 13 | Spelling: "Stationary", "Sovenirs", "momento" | Kept exactly as in the files. Changing master data is not the job of a migration; they are listed here so the owner can correct them. | 11 + 15 + 1 occurrences in the files | DS-9 |
| 14 | Curly apostrophes (`Nancy’s Gifts`, `President’s`) | Read and stored as UTF-8, unchanged | all text | R-13 |

**Assumption A-B1 (unit price).** The legacy file never stored the price charged. The only price we have is today's price in `Products.dat`, so we use it and say so. Sale 1 then has the subtotal $73.65, the same value the legacy system shows for it.

**Deviation D-B1 (Ang Lee).** `Members.dat` says he never purchased; `Transactions.dat` says he bought 2 × STA/2 on 2013-09-30. Both cannot be true. A sale is a record of something that happened, so we trust it. Effect: at his next purchase he gets `MEMBER_SUBSEQ` (10 %), not `MEMBER_FIRST` (20 %). His sale was $6.30, which earns ⌊6.30 / 10⌋ = 0 points, so 0 points is consistent. Test: `test_deviation_d_b1_ang_lee_has_a_sale_so_he_is_not_a_first_time_buyer`.

> **Note for Member C:** `05-team-handoff.md` §3.2 lists the test case "New member `R64565FG4` → `MEMBER_FIRST` 20 %". After D-B1 that case no longer holds for the migrated data. Use a member created with `add_member()` for the first-purchase test.

**Deviation D-B2 (discount percent).** The legacy system accepts any number as a percent. A value above 100 would make the total negative. The new table allows only 0 to 100. No sample row is affected. Test: `test_percent_outside_0_to_100_is_rejected`.

**Deviation D-B3 (unreadable values).** When a number or date in a legacy file cannot be read, the legacy loader silently uses 0, `-1` or "no date" (`Util.parseIntOrDefault`, `parseDoubleOrDefault`, `parseDateOrDefault`). A mistyped start date therefore turns a one-week promotion into a permanent one. The importer rejects such a row and reports it. No sample row is affected. Tests: `test_bad_number_is_reported_instead_of_becoming_zero`, `test_a_mistyped_date_is_reported_not_turned_into_always`.

---

## 5.7 Validation

### 5.7.1 Validation report printed by the import

Output of `python manage.py import_legacy ../legacy-pos/data-sample` (script section 2):

```text
Legacy import from ../legacy-pos/data-sample

1. Rows per legacy file
   File                Read  Imported  Rejected   Check
   Category.dat           5         5         0   OK
   VendorsCLO.dat         4         4         0   OK
   VendorsDIA.dat         4         4         0   OK
   VendorsMUG.dat         4         4         0   OK
   VendorsSNA.dat         4         4         0   OK
   VendorsSTA.dat         4         4         0   OK
   Products.dat          10        10         0   OK
   Members.dat           11        11         0   OK
   Discounts.dat          5         5         0   OK
   Storekeepers.dat       2         2         0   OK
   Transactions.dat       4         4         0   OK
   Total                 57        57         0   OK

2. Rejected rows
   none

3. Data inconsistencies resolved
   DS-4   16 row(s)  20 vendor lines in 5 files stored as 4 vendors plus 20 vendor-category links (repeated name/description rows removed)
   DS-3   10 row(s)  category read from the product id prefix and stored as a foreign key
   DS-5    1 row(s)  loyalty -1 stored as 0 points with has_purchased = False
   DS-5    2 row(s)  start date ALWAYS stored as NULL
   DS-5    2 row(s)  period ALWAYS stored as NULL
   DS-5    5 row(s)  flag M / A stored as MEMBER / ALL
   DS-7    2 row(s)  plain-text password stored as a salted hash
   DS-1    4 row(s)  4 file lines stored as 3 sales plus 4 sale lines (member and date kept once per sale)
   DS-6    1 row(s)  customer PUBLIC stored as member = NULL
   DS-2    4 row(s)  unit price missing in the file: taken from the product's current price
   DS-2    3 row(s)  discount, points and payment missing in the file: left NULL
   D-B1    1 row(s)  member marked 'never purchased' but present in a sale: has_purchased set to True

4. Rows now in the database
   category                      5
   product                      10
   member                       11
   discount                      5
   storekeeper (auth_user)       2
   vendor                        4
   vendor_category              20
   sale                          3
   sale_line                     4

5. Integrity
   every row read is imported or rejected : OK
   foreign-key check                       : OK
```

![Terminal: import_legacy on the legacy sample data with its validation report](screenshots/member-b/b08-import-report.png)

The key property is in part 1: for every file, **read = imported + rejected**. A row cannot disappear without a trace.

### 5.7.2 Independent check with other tools

A report printed by our own importer could be wrong in the same way as the importer. Script section 4 therefore counts the legacy files with `awk`/`grep` and the tables with SQL in the `sqlite3` shell. Neither side uses our Python code.

```text
-- Row counts: lines in each file = rows in each table
table                      file lines table rows
inventory_category                  5          5  OK
inventory_product                  10         10  OK
members_member                     11         11  OK
discounts_discount                  5          5  OK
auth_user                           2          2  OK
vendors_vendor                      4          4  OK
vendors_vendorcategory             20         20  OK
sales_sale                          3          3  OK
sales_saleline                      4          4  OK

-- Control totals: the same sums computed from the file and from the table
total                                   from file     from table
units in stock                               3912           3912  OK
stock value                              30244.00       30244.00  OK
loyalty points                              20698          20698  OK
units sold                                      8              8  OK
sum of discount percents                      115            115  OK

-- Referential integrity checked by the database engine
sqlite> PRAGMA foreign_key_check;
(no rows = no broken foreign key)
sqlite> PRAGMA integrity_check;
integrity_check
---------------
ok
```

![Terminal: row counts and control totals, legacy files against the database](screenshots/member-b/b10-independent-checks.png)

Row counts show that no row was lost. Control totals show that the **values** inside the rows did not change: if one quantity or price had been read wrongly, the stock value would differ.

### 5.7.3 Before and after, per data smell

From script section 5 (`5-before-after.txt`). The sale data, first in the file and then in the two tables:

```text
   file: 1,CLO/1,F42563743156,2,2013-09-28
   file: 1,MUG/1,F42563743156,3,2013-09-28
   file: 2,STA/1,PUBLIC,1,2013-09-29
   file: 3,STA/2,R64565FG4,2,2013-09-30

id  date        member        discount_code  amount_paid
--  ----------  ------------  -------------  -----------
1   2013-09-28  F42563743156
2   2013-09-29
3   2013-09-30  R64565FG4

sale_id  product  quantity  unit_price
-------  -------  --------  ----------
1        CLO/1    2         21.45
1        MUG/1    3         10.25
2        STA/1    1         5.75
3        STA/2    2         3.15
```

The discounts, with `ALWAYS` gone and the flag spelled out:

```text
code             start_date  period_days  percent  applies_to
---------------  ----------  -----------  -------  ----------
MEMBER_FIRST                              20       MEMBER
MEMBER_SUBSEQ                             10       MEMBER
CENTENARY        2014-01-01  365          15       ALL
PRESIDENT_BDAY   2014-02-01  7            20       ALL
ORIENTATION_DAY  2014-02-02  3            50       ALL
```

The passwords:

```text
   file: Stacy,<7 readable characters>
   file: Johny,<8 readable characters>

username  stored_password                        length
--------  -------------------------------------  ------
Stacy     pbkdf2_sha256$1000000$hcrfbdKj1k9X...  89
Johny     pbkdf2_sha256$1000000$IZnTtZLm3T6H...  89
```

The characters after the last `$` are the salt. It is random, so it is different every time the migration runs; the browser screenshot in §5.7.4 comes from an earlier run and shows another salt for the same user.

![Terminal: legacy file rows and the same data in the new tables](screenshots/member-b/b11-before-after.png)

### 5.7.4 The migrated tables in the browser

Screenshots of the read-only Django admin on the migrated database:

![Database view 1: the tables of the new database in the read-only Django admin](screenshots/member-b-db/admin-01-tables.png)

![Database view 2: 10 products, each linked to its category](screenshots/member-b-db/admin-03-products.png)

![Database view 3: 11 members; Ang Lee has 0 points and "has purchased" set (deviation D-B1)](screenshots/member-b-db/admin-04-members.png)

![Database view 4: 5 discounts; start date and period are empty where the file said ALWAYS](screenshots/member-b-db/admin-05-discounts.png)

![Database view 5: 20 vendor-category links replace the five vendor files](screenshots/member-b-db/admin-07-vendor-categories.png)

![Database view 6: 3 sales; sale 2 has no member (legacy PUBLIC)](screenshots/member-b-db/admin-08-sales.png)

![Database view 7: 4 sale lines with their unit price](screenshots/member-b-db/admin-09-sale-lines.png)

![Database view 8: a storekeeper's password stored as a salted hash](screenshots/member-b-db/admin-11-storekeeper-password-hash.png)

### 5.7.5 Automated tests

All tests run with `python manage.py test` (171 in total: 44 by Member A, 127 by Member B).

| Test file | Tests | Checks |
|---|---|---|
| `inventory/tests/test_product_model.py` | 13 | Product table rules: code and category agree, unique code and barcode, no negative values, understock rule BR-05 |
| `inventory/tests/test_repositories.py` | 16 | Category and product repositories; product numbering BR-04; a service running on a fake repository |
| `members/tests/test_member_repository.py` | 6 | Member repository; member service on a fake repository |
| `discounts/tests/test_discount_model.py` | 8 | NULL instead of `ALWAYS`; percent range; repository |
| `vendors/tests/test_vendors.py` | 4 | One vendor for many categories; order kept; no duplicate link |
| `sales/tests/test_sales.py` | 14 | Sale header and lines; NULL member; frozen unit price; **P1 fixed** |
| `legacy_import/tests/test_mappers.py` | 24 | Every legacy column goes to the right field; **P4 fixed** |
| `legacy_import/tests/test_import_sample.py` | 24 | The counts and values above; D-B1; hashed passwords; curly apostrophes |
| `legacy_import/tests/test_import_rejections.py` | 18 | **P5 fixed**: bad rows rejected and reported; all-or-nothing; strict mode |

![Terminal: the 171 automated tests pass; tests per area of the data layer](screenshots/member-b/b12-tests.png)

The four tests the team guide asks for:

| Required test | Test name |
|---|---|
| Import counts | `test_row_counts_in_the_database`, `test_report_counts_agree_with_the_database` |
| A name with a comma survives import and reload (P4) | `test_quoted_comma_survives_import_and_reload` |
| Earlier member sales keep their member after a new sale (P1) | `test_earlier_member_sales_keep_their_member_after_a_new_sale` |
| A malformed row is rejected, the rest import (P5) | `test_malformed_row_is_rejected_and_the_rest_still_import` |

---

## 5.8 Choice of database

**Development and tests: SQLite.** It is one file, needs no server and no installation, so every team member and the marker can run the system with `python manage.py migrate`. The test runner builds a fresh SQLite database in memory in a few seconds.

**Production: PostgreSQL**, by setting `POS_DB_ENGINE=django.db.backends.postgresql` and the other `POS_DB_*` variables (`reengineered/README.md`). A shop with more than one till needs several users writing at the same time, which is the limit of SQLite and the reason the legacy system (one user, whole file rewritten) cannot grow. No code changes: the models, migrations and repositories contain no SQLite-specific code. The one database-specific step, moving the id counter past the imported sale numbers, is done through Django's own `sequence_reset_sql` (`SaleRepository.sync_id_sequence`).

One difference to know: SQLite stores a `DECIMAL` as a number and shows `12.5`, while Django always reads it back as `12.50`. PostgreSQL stores `NUMERIC(10,2)` exactly. Money is never handled as a float in our code (Member A's `Money`, refactoring A3).

---

## 5.9 What the other layers get from this phase

Member C's services must not use `Model.objects`. They use these repositories:

| Repository | Module | Main methods |
|---|---|---|
| `CategoryRepository` | `inventory/repositories.py` | `get(code)`, `exists(code)`, `all()`, `save(category)` |
| `ProductRepository` | `inventory/repositories.py` | `get(code)`, `get_by_barcode(n)`, `barcode_exists(n)`, `for_category(code)`, `understock()`, `next_code(category)`, `save(product)` |
| `MemberRepository` | `members/repositories.py` | `get(member_id)`, `exists(member_id)`, `all()`, `save(member)` |
| `DiscountRepository` | `discounts/repositories.py` | `get(code)`, `exists(code)`, `all()`, `save(discount)` |
| `VendorRepository` | `vendors/repositories.py` | `for_category(code)`, `link(vendor, category, position)`, `save(vendor)` |
| `SaleRepository` | `sales/repositories.py` | `add(sale, lines)`, `get(id)`, `next_id()`, `between(start, end)`, `first_and_last_dates()`, `lines()`, `for_member(member)` |
| `StorekeeperRepository` | `accounts/repositories.py` | `get(name)`, `exists(name)`, `add(name, password)` |

Useful model helpers: `Product.unit_price` (a `Money`), `Product.is_understock` (BR-05), `SaleLine.line_total`, `Sale.subtotal` (BR-11), `Sale.is_public`, `Discount.is_member_only`.

---

## 5.10 Risks touched by this phase

| Risk | Status after Phase 5 |
|---|---|
| R-03 Data corruption during migration | **Mitigated**: migration from `data-sample/`, row counts, control totals and a foreign-key check; rejected rows are reported, never dropped silently |
| R-09 Plain-text passwords carried over | **Mitigated**: hashed at import; a test checks that the hash does not contain the password |
| R-10 Money precision | **Mitigated** in the schema: `DECIMAL` columns, two decimals fixed at import |
| R-13 Encoding of curly apostrophes | **Mitigated**: files read as UTF-8; test compares the stored text |
| New: prices of old sales are an assumption (A-B1) | Low impact (4 lines); stated in the report |
| New: SQLite shows decimals without trailing zeros | Low; display only, see §5.8 |
