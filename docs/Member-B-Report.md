# POS Reengineering – Member B Report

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

## 2. Phase 3: Reverse Engineering

### 3.1 Method and tools

| Tool | Version | Used for | Evidence |
|---|---|---|---|
| **SonarQube** Community Build (local, Docker) | 26.11.0.134175 | Size, cyclomatic and cognitive complexity, duplicated blocks and rule violations per file. Project key `legacy-pos`, quality profile "POS Inventory". | Screenshots `screenshots/member-b-sonar/`, `output/1-class-metrics.txt`, `output/2-sonar-issues.txt` |
| **SonarScanner** CLI | 8.5.0.16571 | Sends the source and the compiled classes to SonarQube (`analysis/sonarqube/run-sonar-scan.sh`). | Scan log line `ANALYSIS SUCCESSFUL` |
| **SonarQube Web API** | – | Reads the measures of each file so that the table in §3.2 is generated, not typed by hand. | `class_metrics.py`, `sonar_issues.py` |
| **javap** (JDK 21) | 21.0.2 | Lists the anonymous inner classes in the bytecode and the methods written inside them. | `output/class-metrics.csv`, columns `anonymous_classes`, `methods_with_anonymous` |
| **jdeps** (JDK 21) | 21.0.2 | Class-to-class dependencies (fan-out, fan-in) and use of the GUI toolkit (`javax.swing`, `java.awt`). | `output/class-metrics.csv`, columns `fan_out`, `fan_in`, `uses_gui_toolkit` |
| **grep, awk, sort, uniq, md5** | macOS | Line-numbered evidence for each code smell and each data smell. | `output/3-code-smells.txt`, `output/5-data-smells.txt` |
| **Defect probes** (Phase 2) | – | Re-run of probes P1–P8 against the legacy classes. | `output/6-defect-probes.txt` |

**Quality profile.** "POS Inventory" is the built-in Java profile plus the 24 maintainability rules that `analysis/sonarqube/setup-sonarqube.sh` switches on (long methods, cognitive complexity, class coupling, commented-out code, unused code, exception handling and others).

![SonarQube: the "POS Inventory" quality profile that the scan used.](screenshots/member-b-sonar/sonar-b10-quality-profile.png)

**How to reproduce** (from the repository root, SonarQube running):

```bash
./analysis/sonarqube/run-sonar-scan.sh                          # scan the legacy code
./analysis/reverse-engineering/reverse-engineering.sh           # all six sections
./analysis/reverse-engineering/reverse-engineering.sh 3         # or one section only
```

![Terminal: run-sonar-scan.sh compiles the legacy code and sends it to SonarQube (ANALYSIS SUCCESSFUL).](screenshots/member-b/b01-sonar-scan.png)

| Section of the script | Content | Saved in `analysis/reverse-engineering/output/` |
|---|---|---|
| 1 | Metrics per class (SonarQube + javap + jdeps) | `1-class-metrics.txt`, `class-metrics.csv` |
| 2 | SonarQube issues by rule, long methods, duplicated blocks | `2-sonar-issues.txt` |
| 3 | Code smell evidence S-01 … S-14 | `3-code-smells.txt` |
| 4 | Line-numbered source of the three algorithms | `4-algorithms.txt` |
| 5 | Data smell evidence DS-1 … DS-12 | `5-data-smells.txt` |
| 6 | Defect probes P1–P8 | `6-defect-probes.txt` |

**Project totals measured by SonarQube**

| Measure | Value |
|---|---|
| Files / classes | 40 / 40 |
| Lines / lines of code | 3,901 / 2,848 |
| Methods | 219 |
| Cyclomatic complexity | 541 |
| Cognitive complexity | 351 |
| Duplicated blocks / duplicated lines | 6 / 82 |
| Issues | 109 (92 code smells, 16 vulnerabilities, 1 bug) |
| Issues by severity | 1 blocker, 10 critical, 36 major, 49 minor, 13 info |

These totals are the same as the ones Member A recorded in Phase 1, so both phases describe the same scan result.

![SonarQube: overview of project legacy-pos.](screenshots/member-b-sonar/sonar-b01-overview.png)

### 3.2 Code metrics per class

**3.2.1 What each column means**

| Column | Meaning | Tool |
|---|---|---|
| Lines | All lines of the file | SonarQube `lines` |
| Code | Lines that contain code (no blank lines, no comments) | SonarQube `ncloc` |
| Meth | Methods and constructors of the class | SonarQube `functions` |
| +anon | Meth plus the methods written inside anonymous inner classes | javap |
| Cyclo | Cyclomatic complexity: number of paths through the code | SonarQube `complexity` |
| Cogn | Cognitive complexity: how hard the control flow is to follow (nesting counts extra) | SonarQube `cognitive_complexity` |
| Out | Fan-out: other application classes that this class uses | jdeps |
| In | Fan-in: other application classes that use this class | jdeps |
| GUI kit | The compiled class needs `javax.swing` or `java.awt` | jdeps |
| Iss | SonarQube issues in the file | SonarQube `violations` |
| Responsibilities | Different jobs the class does, found by reading the class | manual |

Three notes on the numbers:

- **219 or 255 methods.** SonarQube counts 219 methods. It does not count the methods written inside anonymous inner classes. The bytecode holds 13 anonymous classes with 36 such methods, so the real total is 255. For `ProductManager` this gives 11 + 8 = 19, the figure used in Phase 1.
- **100 or 109 issues.** The table adds up to 100 issues because it lists production files only. The other 9 issues are in the test files (`output/2-sonar-issues.txt`: 7 × S1186, 1 × S2699, 1 × S1135).
- **Out and In.** By default jdeps hides dependencies between classes of the same package. The script switches this off (`-filter:none`), so Out and In count every other class of the application, inside and outside the package. Inner and anonymous classes are counted with the class that contains them.

**3.2.2 The table (sorted by cognitive complexity)**

Source: `analysis/reverse-engineering/output/class-metrics.csv`.

| Class | Layer | Lines | Code | Meth | +anon | Cyclo | Cogn | Out | In | GUI kit | Iss | Responsibilities |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ConfirmPaymentDialog | GUI | 287 | 231 | 13 | 13 | 48 | 49 | 6 | 1 | yes | 2 | **4**: payment window layout; redemption limit rule; payment input checks; balance display |
| ProductManager | business | 247 | 190 | 11 | 19 | 64 | 39 | 4 | 2 | yes | 6 | **6**: read/write `Products.dat`; product id numbering; category and barcode checks; stock deduction; understock list and purchase order; two Swing table models with GUI updates |
| Transaction | business | 237 | 165 | 25 | 29 | 58 | 33 | 6 | 7 | yes | 1 | **6**: sale data; merging of lines and stock check; subtotal, discount and balance maths; lock after the id is set; file lines of the sale; Swing table model |
| DiscountManager | business | 155 | 124 | 7 | 11 | 34 | 33 | 4 | 1 | yes | 7 | **4**: read/write `Discounts.dat`; duplicate check; best-discount rule; Swing table model with GUI updates |
| ReceiptDialog | GUI | 281 | 237 | 5 | 5 | 37 | 32 | 9 | 1 | yes | 1 | **3**: receipt window layout; receipt text formatting; printing |
| TransactionManager | business | 221 | 166 | 5 | 9 | 30 | 31 | 9 | 4 | yes | 13 | **7**: read/write `Transactions.dat`; rebuilding sales from file lines; redemption limit and payment check; member points debit and credit; stock deduction; sale id numbering; Swing table model |
| CheckoutPanel | GUI | 271 | 203 | 9 | 10 | 27 | 24 | 11 | 1 | yes | 8 | **4**: checkout screen; input checks; steps of a sale (discount, payment, save, receipt); understock alert |
| MemberManager | business | 164 | 120 | 9 | 13 | 31 | 19 | 2 | 2 | yes | 7 | **4**: read/write `Members.dat`; blank and duplicate id checks; points debit and credit; Swing table model with GUI updates |
| CategoryManager | business | 129 | 97 | 7 | 11 | 22 | 14 | 2 | 3 | yes | 6 | **3**: read/write `Category.dat`; code checks; Swing table model with GUI updates |
| VendorManager | business | 77 | 61 | 3 | 3 | 8 | 9 | 4 | 1 | no | 4 | **3**: list the data folder; read the category from each file name; read vendors and merge the same vendor |
| DiscountPanel | GUI | 232 | 168 | 5 | 6 | 12 | 7 | 4 | 1 | yes | 5 | **3**: discount list; add form; parsing of date, period and percent |
| ProductPanel | GUI | 207 | 155 | 6 | 6 | 11 | 7 | 4 | 1 | yes | 8 | **3**: product list; add form; parsing of five numbers |
| Member | business | 108 | 49 | 10 | 10 | 15 | 7 | 1 | 9 | no | 4 | **3**: member data; points arithmetic with the `-1` case; file line (`toString`) |
| Discount | business | 71 | 48 | 11 | 11 | 18 | 7 | 1 | 8 | no | 1 | **3**: discount data; "is it valid today" rule; file line (`toString`) |
| ReportPanel | GUI | 179 | 139 | 9 | 10 | 15 | 6 | 2 | 1 | yes | 3 | **2**: four report tables; date-range filter |
| InventoryPanel | GUI | 79 | 60 | 3 | 3 | 7 | 5 | 2 | 1 | yes | 3 | **2**: understock list; purchase-order selection |
| Util | business | 51 | 41 | 8 | 8 | 10 | 5 | 0 | 16 | no | 1 | **4**: date arithmetic; parsing with defaults; money formatting; splitting a file line |
| Product | business | 75 | 51 | 16 | 16 | 20 | 4 | 1 | 9 | no | 2 | **4**: product data; understock rule; stock changes; file line (`toString`) |
| CategoryPanel | GUI | 97 | 78 | 3 | 3 | 6 | 3 | 3 | 1 | yes | 1 | **2**: category list; add form |
| MemberPanel | GUI | 104 | 77 | 3 | 3 | 6 | 3 | 3 | 1 | yes | 0 | **2**: member list; add form |
| TransactionItem | business | 51 | 33 | 7 | 7 | 10 | 3 | 5 | 4 | no | 1 | **2**: sale line data; file line (`toString`) |
| LoginPanel | GUI | 114 | 78 | 5 | 5 | 6 | 2 | 0 | 1 | yes | 1 | **1**: login dialog |
| StoreKeeperManager | business | 57 | 32 | 3 | 3 | 5 | 2 | 2 | 1 | no | 3 | **2**: read `Storekeepers.dat`; login check |
| Category | business | 31 | 21 | 6 | 6 | 8 | 2 | 0 | 8 | no | 1 | **2**: category data; file line (`toString`) |
| Vendor | business | 29 | 17 | 5 | 5 | 7 | 2 | 1 | 1 | no | 1 | **1**: vendor data |
| StoreKeeper | business | 28 | 10 | 3 | 3 | 5 | 2 | 0 | 1 | no | 1 | **1**: name and password |
| StoreApplication | start-up | 115 | 95 | 1 | 6 | 8 | 1 | 29 | 0 | yes | 4 | **2**: create the managers with fixed file paths; connect panels and managers |
| FeaturePanel | GUI | 25 | 15 | 4 | 4 | 4 | 0 | 0 | 9 | yes | 0 | **1**: base class of the tab panels |
| MainFrame | GUI | 21 | 13 | 2 | 2 | 2 | 0 | 1 | 1 | yes | 0 | **1**: main window with tabs |
| PublicCustomer | business | 41 | 13 | 3 | 3 | 3 | 0 | 1 | 2 | no | 1 | **1**: the one "PUBLIC" customer object |
| Printer | business | 21 | 12 | 3 | 3 | 2 | 0 | 0 | 2 | no | 3 | **1**: print a text to the console |
| AdhesiveLabelPrinter | business | 12 | 7 | 1 | 1 | 1 | 0 | 1 | 0 | no | 0 | **0**: empty subclass, never used |
| ReceiptPrinter | business | 12 | 7 | 1 | 1 | 1 | 0 | 1 | 1 | no | 0 | **1**: name under which `Printer.print` is called |
| ProductPanelListener | GUI | 13 | 6 | 1 | 1 | 0 | 0 | 1 | 2 | no | 1 | **1**: callback interface |
| CategoryPanelListener | GUI | 11 | 5 | 1 | 1 | 0 | 0 | 1 | 2 | no | 0 | **1**: callback interface |
| CheckoutPanelListener | GUI | 11 | 5 | 1 | 1 | 0 | 0 | 1 | 2 | no | 0 | **1**: callback interface |
| DiscountPanelListener | GUI | 8 | 5 | 1 | 1 | 0 | 0 | 1 | 2 | no | 0 | **1**: callback interface |
| InventoryPanelListener | GUI | 10 | 5 | 1 | 1 | 0 | 0 | 0 | 2 | no | 0 | **1**: callback interface |
| MemberPanelListener | GUI | 11 | 5 | 1 | 1 | 0 | 0 | 1 | 2 | no | 0 | **1**: callback interface |
| Customer | business | 8 | 4 | 1 | 1 | 0 | 0 | 0 | 10 | no | 0 | **1**: interface with `getId()` |
| **Total (40)** | | **3,901** | **2,848** | **219** | **255** | **541** | **351** | | | | **100** | |

![Terminal: section 1 of the script. The table above is this output plus the responsibilities column. The lower part lists the six business classes that need the GUI toolkit and the five highest classes per measure.](screenshots/member-b/b02-class-metrics.png)

![SonarQube, Measures → Complexity → Cyclomatic complexity, shown per file.](screenshots/member-b-sonar/sonar-b02-complexity-by-file.png)

**3.2.3 What the table shows**

| Observation | Numbers |
|---|---|
| The business layer is harder to follow than the GUI, although it is smaller. | 21 business classes: 1,268 code lines, cognitive complexity 212. 18 GUI classes: 1,485 code lines, cognitive complexity 138. |
| The seven Manager classes hold a large share of the problems. | 790 of 2,848 code lines (28 %), but 147 of 351 cognitive complexity (42 %) and 46 of 100 issues. |
| Six business classes cannot be compiled without the GUI toolkit. | `ProductManager`, `Transaction`, `DiscountManager`, `TransactionManager`, `MemberManager`, `CategoryManager`. Together they contain 7 anonymous Swing table models. |
| Complexity is concentrated. | 13 of 40 classes have cognitive complexity 0. The five worst classes below hold 176 of 351 (50 %). |
| `StoreApplication` is the only place that knows every part. | Fan-out 29. This is expected for a start-up class, so it is not counted as a problem. |
| `Util` is used from everywhere. | Fan-in 16. A change to one of its parsers affects every loader (see S-14). |

**3.2.4 The five worst classes**

**Rule.** For each class take its rank (1 = highest value, ties share a rank) in four tool-measured columns: cognitive complexity, cyclomatic complexity, code lines and SonarQube issues. Add the four ranks. The lowest sum is the worst class. Fan-out is left out because the high value of `StoreApplication` is by design.

| Place | Class | Ranks (Cogn, Cyclo, Code, Iss) | Sum |
|---|---|---|---|
| 1 | `ProductManager` | 2, 1, 4, 6 | 13 |
| 2 | `TransactionManager` | 6, 7, 6, 1 | 20 |
| 2 | `CheckoutPanel` | 7, 8, 3, 2 | 20 |
| 4 | `ConfirmPaymentDialog` | 1, 3, 2, 16 | 22 |
| 4 | `DiscountManager` | 3, 5, 10, 4 | 22 |
| (6) | `ReceiptDialog` | 5, 4, 1, 18 | 28 |

Together the five classes hold 914 code lines (32 %), cyclomatic complexity 203 (38 %), cognitive complexity 176 (50 %) and 36 issues.

**1. `ProductManager`.** Highest cyclomatic complexity of the system (64) and the most duplicated lines (32). It does six jobs. Two of them are Swing table models that are copies of each other (lines 177–202 and 208–233). A stock deduction (`deductQuantity`, 132–153) updates the GUI and rewrites the whole file in the same method. Defect P2 comes from this mix: line 149 calls a table model that may not exist.

**2. `TransactionManager`.** Most SonarQube issues (13), among them 5 of the 16 `printStackTrace()` calls. Its `load()` holds the inverted condition of defect P1 (lines 78–80). `addTransaction` (150–208) changes member points, stock and the sales file one after the other with nothing that keeps them together (§3.3.2). It uses 9 other application classes, the highest value of all business classes.

**3. `CheckoutPanel`.** A GUI class that decides the steps of a sale: it asks for the discount, opens the payment dialog, sets the sale date and calls the listener (lines 117–149). The exception "Insufficient Amount" thrown by the manager is not caught here (line 126). It has 8 issues and uses 11 other application classes, the highest value after the start-up class.

**4. `ConfirmPaymentDialog`.** Highest cognitive complexity (49). One method, `getPaymentPanel` (41–242), builds the whole window and also holds a business rule (the redemption limit, 158–161) and the payment checks (206–223). SonarQube rates this one method at cognitive complexity 36 against a limit of 15.

**5. `DiscountManager`.** Only 124 code lines, but cognitive complexity 33 and 7 issues. The best-discount rule (57–75) is a nested lambda with two hard-coded discount codes and the `-1` value of `Member` (§3.3.1).

![SonarQube, Measures → Complexity → Cognitive Complexity, shown per file.](screenshots/member-b-sonar/sonar-b03-cognitive-complexity-by-file.png)

### 3.3 Recovered algorithms

The source lines of the three algorithms are printed with line numbers by section 4 of the script (`output/4-algorithms.txt`). The pseudocode below was written from those lines.

**3.3.1 Best-discount selection**

**Code:** `DiscountManager.getMaxDiscount` (57–75), `Discount.isDiscountAvailable` (56–66), `Util.addDate` (13–21).
**Business rules:** BR-07, BR-08, BR-09 (docs/02 §2.4).

```text
function getMaxDiscount(customer):
    kept = empty list
    for each discount d in discountList:                 # order of the file
        if not isDiscountAvailable(d): skip d
        if d is for all customers: keep d
        else if customer is a Member:
            points = customer.loyaltyPoint
            if d.code = "MEMBER_FIRST"  and points != -1: skip d
            if d.code = "MEMBER_SUBSEQ" and points  = -1: skip d
            keep d                                       # any other member-only code
        else:
            skip d                                       # public customer
    return the kept discount with the highest percent, or null if none was kept

function isDiscountAvailable(d):
    if d.start is null: return true                      # "ALWAYS" in the file
    today = current date and time of the computer
    if d.start is after today: return false
    if d.period < 0: return true                         # "ALWAYS" in the file
    end = d.start with the time set to 23:59:59, plus d.period days
    return end is not before today
```

When two kept discounts have the same percent, the one that comes first in the list is returned (`Stream.max` keeps the first of two equal elements).

**Weaknesses found**

| # | Weakness | Where | Linked to |
|---|---|---|---|
| 1 | The rule reads the clock inside the entity (`new Date()`). The result changes with the day the program runs, so a test cannot fix the date. | `Discount.java:59` | R-11, P7 |
| 2 | Two discount codes are written into the rule as text. A new kind of member discount needs a code change. | `DiscountManager.java:65, 67` | S-06 |
| 3 | The rule knows that `-1` points means "never purchased". | `DiscountManager.java:65, 67` | S-06, refactoring A1 |
| 4 | The rule sits in the class that also reads the file and feeds a GUI table. | `DiscountManager` | S-01 |
| 5 | `Util.addDate` sets `Calendar.HOUR`, the 12-hour field, to 23. This gives 23:59:59 only because every start date is parsed from `yyyy-MM-dd` and is therefore midnight. A start date with an afternoon time would end 12 hours later. No wrong result today, but the code depends on a hidden condition. | `Util.java:16` | found by code reading |

**3.3.2 Completing a sale**

**Code:** `TransactionManager.addTransaction` (150–208), with `MemberManager.debitLoyaltyPoint` (74–91), `MemberManager.creditLoyaltyPoint` (93–106) and `ProductManager.deductQuantity` (132–153).
**Business rules:** BR-12, BR-13, BR-14, BR-15.

```text
function addTransaction(sale):
    redeem      = sale.redeemPoint
    redeemValue = redeem × 5                              # POINT_TO_DOLLAR
    if redeemValue < 0: redeemValue = 0
    total = sale.subtotal − sale.discountAmount

    if redeemValue > total:                               # never give change for points
        redeem      = whole part of (total / 5)
        sale.redeemPoint = redeem
        redeemValue = redeem × 5

    if sale.payment + redeemValue < total:
        throw "Insufficient Amount"

    if customer is a Member:
        memberManager.debitLoyaltyPoint(member, redeem)   # rewrites Members.dat (not when redeem = 0)
        earned = whole part of (sale.subtotal / 10)       # subtotal BEFORE the discount
        memberManager.creditLoyaltyPoint(member, earned)  # rewrites Members.dat
        sale.creditPoint = earned

    for each line of the sale:
        try:   productManager.deductQuantity(product, line.quantity)      # rewrites Products.dat
        catch "Exceed inventory quantity":
               deduct all the stock that is left instead                  # error is only printed

    sale.id = highest id so far + 1
    add the sale to the lists and tell the GUI table
    store()                                               # rewrites the whole Transactions.dat
```

```mermaid
flowchart TD
    A["addTransaction(sale)"] --> B{"redeem value greater than total?"}
    B -- yes --> C["lower redeem points to total / 5"]
    B -- no --> D
    C --> D{"payment + redeem value less than total?"}
    D -- yes --> E["throw Insufficient Amount"]
    D -- no --> F{"customer is a member?"}
    F -- yes --> G["debit points: write Members.dat"]
    G --> H["credit points: write Members.dat"]
    H --> I
    F -- no --> I["for each line: deduct stock, write Products.dat"]
    I --> J["give the sale the next id"]
    J --> K["write the whole Transactions.dat"]
```

**Weaknesses found**

| # | Weakness | Where | Linked to |
|---|---|---|---|
| 1 | **Not all-or-nothing.** Three files are written one after the other. If a step fails, the earlier files are already changed. Example: with no understock table model, `deductQuantity` throws a `NullPointerException` at line 149 (P2). `addTransaction` catches only `IllegalArgumentException`, so the member points are already saved but the sale is never stored. | `TransactionManager.java:173–207`, `ProductManager.java:149` | P2, L-06, L-10 |
| 2 | **Silent fallback.** If stock is too low, the code deducts whatever is left and continues. The sale line keeps the quantity that was asked for, so stock and sales no longer agree. The error goes to `printStackTrace()`. | `TransactionManager.java:185–191` | S-09 |
| 3 | **Many full rewrites.** One member sale with two lines and a redemption rewrites `Members.dat` twice, `Products.dat` twice and `Transactions.dat` once: five complete files for one sale. | `MemberManager.java:90, 105`, `ProductManager.java:152`, `TransactionManager.java:207` | L-10 |
| 4 | **Rule repeated.** The redemption limit of lines 159–164 is also computed in the payment dialog and in `Transaction`. | see S-04 | S-04, L-11 |
| 5 | **Caller does not handle the error.** "Insufficient Amount" is thrown here; `CheckoutPanel` calls the listener without a `try`. | `CheckoutPanel.java:126` | docs/05 R3 |
| 6 | **The final rewrite destroys history.** `store()` writes every sale again from memory. Because `load()` gave earlier member sales the wrong customer (lines 78–80), this rewrite turns them into `PUBLIC`. | `TransactionManager.java:78–80, 207` | P1, L-01 |
| 7 | **Rates fixed in the code.** `DOLLAR_TO_POINT = 10` and `POINT_TO_DOLLAR = 5` are constants of this class and are read by GUI classes. | `TransactionManager.java:26–27` | S-11, L-13 |

**3.3.3 Product id generation**

**Code:** `ProductManager.addProduct` (88–108) and the counter handling in `ProductManager.load` (47–82).
**Business rule:** BR-04.

```text
function addProduct(category, product):                  # new product from the GUI
    if category is null: throw "Category is not valid"
    if product is null:  throw "Product is not valid"
    if product.barcode is already in barcodeMap: throw "Bar code: … already existed in the system"
    if category.id is null: throw "Category ID is empty. Please input again"
    number = maxSubIdMap[category.id] (0 if missing) + 1
    maxSubIdMap[category.id] = number
    id = category.id + "/" + number                       # e.g. MUG/3
    put the product into the lists and maps under this id
    store()                                               # rewrites Products.dat

function load():                                          # builds the counters at start-up
    for each line of Products.dat:
        split the line at every comma; read the 8 fields by position
        if the id is already known: skip the line
        if the barcode is already known: skip the line
        prefix, number = id split at "/"
        category = categoryManager.getCategory(prefix)    # lookup upper-cases the prefix
        if category is null: skip the line
        if number > maxSubIdMap[prefix] (0 if missing): maxSubIdMap[prefix] = number
        put the product into the lists and maps under its id
```

With the sample data (`MUG/1`, `MUG/2`) the next mug gets `MUG/3`.

**Weaknesses found**

| # | Weakness | Where | Linked to |
|---|---|---|---|
| 1 | The id is a text with two meanings: it names the product and it carries the category. The category link exists only as the text before the slash. | `ProductManager.java:66–68, 103` | S-07, DS-3 |
| 2 | The counter lives only in memory and is rebuilt from the ids at every start. | `ProductManager.java:26, 73–75` | S-10 |
| 3 | An id without a slash or without a number makes `Integer.parseInt(idArray[1])` or the array access throw. `load()` catches only `IOException`, so the error leaves the constructor, as in probe P5. | `ProductManager.java:66, 73, 79` | P5, L-03 (found by code reading) |
| 4 | Three kinds of bad lines are dropped without any message. | `ProductManager.java:62, 64, 71` | S-14 |
| 5 | The category lookup upper-cases the prefix, but the counter is stored under the prefix as written in the file. | `ProductManager.java:68, 74–75`, `CategoryManager.java:55` | found by code reading |

### 3.4 Recovered legacy data model

The diagram shows the data **exactly as the files hold it**: one box per file, one attribute per column. The dotted lines are links that exist only by convention. No file names its columns and nothing checks the links.

```mermaid
erDiagram
    CATEGORY ||..o{ PRODUCT : "text before the slash in the id"
    CATEGORY ||..o{ VENDOR_FILE_LINE : "three letters in the file name"
    PRODUCT ||..o{ TRANSACTION_LINE : "productId"
    MEMBER |o..o{ TRANSACTION_LINE : "memberId unless PUBLIC"
    CATEGORY {
        text code
        text name
    }
    VENDOR_FILE_LINE {
        text name
        text description
    }
    PRODUCT {
        text id "CLO/1: category code, slash, number"
        text name
        text description
        int quantity
        number price
        int barcode
        int threshold
        int orderQuantity
    }
    MEMBER {
        text name
        text memberId
        int loyaltyPoints "minus 1 means never purchased"
    }
    TRANSACTION_LINE {
        int transactionId "repeated on each line of a sale"
        text productId
        text memberId "member id or the word PUBLIC"
        int quantity
        text date "repeated on each line of a sale"
    }
    DISCOUNT {
        text code
        text description
        text startDate "date or the word ALWAYS"
        text periodDays "number or the word ALWAYS"
        number percent
        text applicableTo "M or A"
    }
    STOREKEEPER {
        text name
        text password "plain text"
    }
```

**Hidden keys and conventions**

| # | Hidden key or convention | Example in `data-sample/` | Code that depends on it | What happens when it is broken |
|---|---|---|---|---|
| 1 | The category of a product is the text before the slash in the product id. | `CLO/1,Centenary Jumper,…` | `ProductManager.java:66–68` | The product line is skipped without a message (line 71). |
| 2 | The category of a vendor line is in the **file name**: `substring(7, 10)` of `VendorsCLO.dat`. Only names matching `Vendors[A-Z]{3}.dat` are read. | `VendorsCLO.dat`, `VendorsDIA.dat`, … | `VendorManager.java:38, 40` | The whole file is skipped without a message (line 44). |
| 3 | The word `PUBLIC` in the member column means "no member". | `2,STA/1,PUBLIC,1,2013-09-29` | `TransactionManager.java:78–80`, `PublicCustomer.java:18` | The check is inverted in the code: defect P1. |
| 4 | `-1` loyalty points means "has never purchased". | `Ang Lee,R64565FG4,-1` | `Member.java:21, 54, 60`, `DiscountManager.java:65, 67` | An unreadable number also becomes `-1` (`MemberManager.java:38`). |
| 5 | The word `ALWAYS` means "no start date" and "no end". In memory it becomes `null` and `-1`. | `MEMBER_FIRST,First purchase by member,ALWAYS,ALWAYS,20,M` | `DiscountManager.java:36–37`, `Discount.java:49–50` | A mistyped date also becomes `null`, so the discount never ends. |
| 6 | All lines with the same transaction id form one sale. The member and the date of the first line are used. | `1,CLO/1,F42563743156,2,2013-09-28` and `1,MUG/1,F42563743156,3,2013-09-28` | `TransactionManager.java:63–72` | Later lines may say something else; the comment in the code is "assume no conflict in tx details" (line 65). |
| 7 | The letters `M` and `A` mean "members only" and "all customers". | last column of `Discounts.dat` | `DiscountManager.java:39` | Every letter other than `M` is read as "all customers". |

No link in this model is enforced. The loaders drop a line that points to something missing, and they do it silently in 8 places (S-14). The relational schema of Phase 5 (docs/07) replaces each convention with a column type, a foreign key or `NULL`.

### 3.5 Code smell catalogue

Smells S-01 to S-13 keep the numbers given by Member A in docs/05 §2.1. **S-14 is new** and was found in this phase. Refactorings: A1–A3 are done by Member A (docs/04), B1–B3 by Member B (docs/08), C1–C3 are assigned to Member C (docs/05 §3.1).

**3.5.1 Summary**

| ID | Smell | Main location | Evidence (tool) | Removed by |
|---|---|---|---|---|
| S-01 | Large class with mixed responsibilities | 5 Manager classes | 7 Managers = 28 % of the code, 42 % of the cognitive complexity; 4–7 responsibilities each (§3.2) | B1, C1, C2 |
| S-02 | Duplicated code | `load()`, `store()`, table models | 7 × `load()`, 5 × `store()`, 7 anonymous table models (grep); 6 duplicated blocks, 82 lines (SonarQube) | B1, C1 |
| S-03 | Long method | 4 GUI methods | 4 × rule S138 (96, 87, 165 and 124 code lines); 2 × rule S3776 | C1, C2 |
| S-04 | Business rule repeated in three classes | redemption limit | 3 places (grep) | C2 |
| S-05 | Layer violation | 6 business classes | 12 `javax.swing` imports in 6 business classes (grep); 6 × "GUI kit = yes" (jdeps) | C1 |
| S-06 | Magic numbers and strings | managers and entities | literal `-1` in 10 places, `"ALWAYS"` 4, `"PUBLIC"` 2, `"data/…"` 6 (grep) | A1, B2, C2, C3 |
| S-07 | Primitive obsession | money, product id | 21 `double` declarations in business classes (grep) | A3, Phase 5 schema |
| S-08 | Dead code | printers, vendors, comments | 62 commented-out lines; 6 × S125, 6 × S1128 | not carried into the new system |
| S-09 | Swallowed exceptions | all `load()` and `store()` | 16 × `printStackTrace()` (grep) = 16 × rule S4507; 18 × rule S1166 | B3 |
| S-10 | Temporal coupling | `Category`, `Member`, `Discount`, `Transaction` | 6 `setId()`/`setCode()` calls; 6 "only allow before id is set" guards (grep) | A2, B1, C2 |
| S-11 | Inappropriate intimacy | GUI reads manager constants | 6 uses in 2 GUI classes (grep) | C2 |
| S-12 | Copy-paste error | `ConfirmPaymentDialog` 110, 116–117 | 3 lines act on the wrong variable | C1 |
| S-13 | Global mutable data | `Util.DATE_FORMAT` | 1 × rule S2885 (the only "bug" SonarQube reports) | B2 (not carried over) |
| S-14 | Error-hiding defaults (**new**) | `Util.parse…OrDefault`, `load()` | 21 call sites; 8 silent `return` lines (grep) | B3 |

![SonarQube, Issues, grouped by rule: the counts used in the "Evidence" column.](screenshots/member-b-sonar/sonar-b05-issues-by-rule.png)

![Terminal: section 2 of the script. The same counts with the rule keys, the classes they are in, the long and complex methods, and the duplicated blocks.](screenshots/member-b/b03-sonar-issues.png)

![Terminal: section 3 of the script, first part (S-01 to S-05). The full output for S-01 to S-14 is in output/3-code-smells.txt.](screenshots/member-b/b04-code-smells.png)

**3.5.2 S-01 Large class with mixed responsibilities**

| | |
|---|---|
| **Fowler** | Large Class, Divergent Change (one class changes for several unrelated reasons) |
| **Where** | `ProductManager` (247 lines, 19 methods), `TransactionManager` (221), `MemberManager` (164), `DiscountManager` (155), `CategoryManager` (129) |
| **Evidence** | Count of what each Manager does itself (`output/3-code-smells.txt`), plus the responsibilities column of §3.2 |
| **Consequence** | A change to the file format, to a business rule or to a screen column all edit the same class. The business code cannot run without Swing (L-12). Named in the inventory as INV-1. |
| **Removed by** | **B1** takes the file handling out into repositories. **C1** takes the table models out. **C2** moves the checkout rules into a service. |

```text
class                  file I/O validation table model  GUI updates
CategoryManager               2          3           1            1
MemberManager                 2          5           1            3
DiscountManager               2          0           1            1
ProductManager                2          6           2            7
StoreKeeperManager            1          0           0            0
TransactionManager            2          7           1            1
VendorManager                 2          0           0            0
```

(file I/O = `Files.lines/write/list` calls; validation = `IllegalArgumentException` mentions; table model = `new AbstractTableModel`; GUI updates = `fireTable…` calls.)

**3.5.3 S-02 Duplicated code**

| | |
|---|---|
| **Fowler** | Duplicated Code |
| **Where** | `load()` in 7 Managers; `store()` in 5 Managers; 7 anonymous `AbstractTableModel` classes in 5 Managers and `Transaction` |
| **Evidence** | grep: 7 `load()`, 5 `store()`, 6 copies of `stream.map(Util::splitCsv)` plus 1 variant in `VendorManager`, 7 table models. SonarQube: 6 duplicated blocks, 82 lines: `ProductManager.java:190–199` = `221–230`; `CategoryManager.java:83–96` = `ProductManager.java:171–182`; `Transaction.java:95–112` = `TransactionManager.java:113–130`. |
| **Consequence** | A fix in one loader has to be repeated in six others. SonarQube finds only the blocks that are the same token by token (the table models). The loaders differ in field names, so only grep shows them. |
| **Removed by** | **B1**: one `Repository` base class, one small subclass per table. **C1**: no table models in the new system. |

```java
// The same skeleton in CategoryManager:34, MemberManager:33, DiscountManager:32,
// ProductManager:47, TransactionManager:53 and StoreKeeperManager:38
private void load() {
    try (Stream<String> stream = Files.lines(Paths.get(filename))) {
        stream.map(Util::splitCsv).forEach(a -> { /* read a[0], a[1], … by position */ });
    } catch (IOException e) {
        e.printStackTrace();
    }
}
```

![SonarQube, Measures → Duplications, per file.](screenshots/member-b-sonar/sonar-b04-duplications-by-file.png)

![SonarQube code view of ProductManager: the duplicated block is marked in the margin.](screenshots/member-b-sonar/sonar-b09-duplicated-code-productmanager.png)

**3.5.4 S-03 Long method**

| | |
|---|---|
| **Fowler** | Long Method |
| **Where** | `ConfirmPaymentDialog.getPaymentPanel` (41–242), `ReceiptDialog.getAdditionalInfo` (81–223), `DiscountPanel.newDiscountPanel` (99–230), `ProductPanel.newProductPanel` (75–195) |
| **Evidence** | SonarQube rule S138 (limit 75 code lines): 165, 124, 96 and 87 code lines. Rule S3776 (limit 15): `getPaymentPanel` has cognitive complexity 36, `Transaction.addTransactionItem` (138) has 17. |
| **Consequence** | Layout code, input checks and a business rule are in one method. The copy-paste error S-12 is inside the longest one and was not noticed. |
| **Removed by** | **C1** (screens become templates and views) and **C2** (rules move to a service). |

The handoff (docs/05) gives about 200 and 140 lines for the first two methods. That is the distance from the first to the last line (202 and 143). SonarQube counts only lines with code, which gives 165 and 124.

![SonarQube, rule S138 "Methods should not have too many lines": 4 issues.](screenshots/member-b-sonar/sonar-b07-issues-long-methods.png)

![SonarQube, rule S3776 "Cognitive Complexity of methods should not be too high": 2 issues.](screenshots/member-b-sonar/sonar-b08-issues-cognitive-complexity.png)

**3.5.5 S-04 Business rule repeated in three classes**

| | |
|---|---|
| **Fowler** | Duplicated Code, Shotgun Surgery (one rule change needs edits in several classes), Feature Envy (the dialog computes with the data of `Transaction` and `Member`) |
| **Where** | `ConfirmPaymentDialog.java:158–161` and `183–184`; `Transaction.java:206–207`; `TransactionManager.java:159–164` |
| **Evidence** | `output/3-code-smells.txt`, block S-04 |
| **Consequence** | The three versions are not the same. Two of them compare **points with dollars**. Limitation L-11. |
| **Removed by** | **C2**: one `LoyaltyPolicy` in the checkout service. |

```java
// TransactionManager.java:160-161  (dollars with dollars: correct)
if (debitPointDollarValue > subtotalAfterDiscount) {
    debitPoint = (int) (subtotalAfterDiscount / POINT_TO_DOLLAR);

// Transaction.java:206-207  (points with dollars)
double total = getSubtotalAfterDiscount();
if (redeemPoint > total) redeemPoint = (int) total;

// ConfirmPaymentDialog.java:158  (the same limit again, in the GUI)
int maxPoint = (int) (transaction.getSubtotalAfterDiscount() / TransactionManager.POINT_TO_DOLLAR);
```

**3.5.6 S-05 Layer violation**

| | |
|---|---|
| **Fowler** | Not in Fowler's list; an architecture smell. Closest: Divergent Change. |
| **Where** | `CategoryManager`, `MemberManager`, `DiscountManager`, `ProductManager`, `TransactionManager`, `Transaction` |
| **Evidence** | grep: 12 `import javax.swing…` lines in 6 business classes. jdeps: the same 6 classes are the only business classes with "GUI kit = yes". |
| **Consequence** | Business methods call the GUI (`fireTableRowsInserted`). Defect P2 is a direct result. The back end cannot be used from a test or a web page without Swing (L-12). |
| **Removed by** | **C1**. |

```java
// ProductManager.java:146-150, inside deductQuantity(): a stock rule that talks to a screen table
else if (index == -1 && product.isUnderstock()){
    understockProductList.add(product);
    int rowIndex = understockProductList.size() - 1;
    understockTableModel.fireTableRowsInserted(rowIndex, rowIndex);   // P2: may be null
}
```

**3.5.7 S-06 Magic numbers and strings**

| | |
|---|---|
| **Fowler** | Magic Number (refactoring: Replace Magic Literal) |
| **Where** | See the counts below |
| **Evidence** | `output/3-code-smells.txt`, block S-06 |
| **Consequence** | The meaning of `-1`, `ALWAYS`, `PUBLIC`, `M` is known only by reading several classes. File paths and discount codes need a recompile to change (L-13). |
| **Removed by** | **A1** (`-1` → `has_purchased`), **B2** (the mapper converts `ALWAYS`, `PUBLIC`, `M`/`A` once, at import), **C3** (discount codes become rule classes), **C2** (rates in settings). |

```text
"ALWAYS"            4 occurrence(s) in 2 file(s)
"PUBLIC"            2 occurrence(s) in 2 file(s)
"MEMBER_FIRST"      1 occurrence(s) in 1 file(s)
"MEMBER_SUBSEQ"     1 occurrence(s) in 1 file(s)
"M"                 3 occurrence(s) in 2 file(s)
"A"                 2 occurrence(s) in 2 file(s)
"data/              6 occurrence(s) in 1 file(s)
== -1               2 occurrence(s) in 2 file(s)
!= -1               1 occurrence(s) in 1 file(s)
> -1                6 occurrence(s) in 4 file(s)
= -1;               1 occurrence(s) in 1 file(s)
hard-coded column numbers in fireTableCellUpdated: 5
```

**3.5.8 S-07 Primitive obsession**

| | |
|---|---|
| **Fowler** | Primitive Obsession |
| **Where** | Money as `double`: `Product.java:14`, `Transaction.java:19, 24`, `Discount.java:15`. Product id as one `String` that also holds the category: `ProductManager.java:66`. |
| **Evidence** | grep: 21 `double` declarations in business classes |
| **Consequence** | Rounding errors in totals (L-08). The category of a product can only be found by cutting a text. |
| **Removed by** | **A3** (`Money`). Phase 5 schema: `DECIMAL(10,2)` columns and a real foreign key `inventory_product.category_id` (docs/07). |

```java
// Product.java:14 and ProductManager.java:66
private double price;
String[] idArray = id != null ? id.split("/") : new String[] {"", ""};
```

**3.5.9 S-08 Dead code**

| | |
|---|---|
| **Fowler** | Dead Code, Speculative Generality (a printer class hierarchy that is never used as one) |
| **Where** | `AdhesiveLabelPrinter` (never referenced); `Printer.id` (written, never read; `count` exists only to fill it) and `getTag()` (returns `null` in both subclasses, never called); `VendorManager` (created at `StoreApplication.java:43`, never asked for anything); 2 of the 4 `FeaturePanel` constructors (lines 11 and 19); commented-out methods in `Member.java:70–107` and `PublicCustomer.java:21–39` |
| **Evidence** | grep: 62 commented-out code lines, 12 TODO comments, 1 class with 0 references. SonarQube: 6 × S125 (commented-out code), 6 × S1128 (unused imports), 1 × S1068 (unused private field in `Printer`). |
| **Consequence** | Readers cannot tell what is in use. The vendor files are read at every start for nothing. |
| **Removed by** | Not carried into the new system. Vendors are kept as **data** (tables `vendors_vendor`, `vendors_vendorcategory`), because data must not be lost. |

**3.5.10 S-09 Swallowed exceptions**

| | |
|---|---|
| **Fowler** | Not in Fowler's list; an error-handling smell |
| **Where** | Every `load()` and `store()`; 5 of the 16 in `TransactionManager` |
| **Evidence** | grep: 16 `printStackTrace()` calls. SonarQube: 16 × S4507, 18 × S1166 ("Exception handlers should preserve the original exceptions"). |
| **Consequence** | A file that cannot be read or written leaves only a stack trace on a console that nobody watches. The program goes on with empty or old data (L-15). |
| **Removed by** | **B3**: the import returns a report with every rejected row, and problems go to Python `logging`. |

```text
printStackTrace() calls: 16
   category/CategoryManager.java            2
   customer/member/MemberManager.java       2
   discount/DiscountManager.java            2
   product/ProductManager.java              2
   storekeeper/StoreKeeperManager.java      1
   transaction/TransactionManager.java      5
   vendor/VendorManager.java                2
```

![SonarQube, rule S4507: the 16 printStackTrace() calls.](screenshots/member-b-sonar/sonar-b06-issues-printstacktrace.png)

**3.5.11 S-10 Temporal coupling**

| | |
|---|---|
| **Fowler** | Not in Fowler's list by this name. Closest: Temporary Field (`requestedId` is needed only until `setId()` is called). |
| **Where** | `Category.java:19, 23`, `Member.java:28, 47`, `Discount.java:32, 69` and their managers; `Transaction.java` (6 guards); `TransactionManager.java:82` |
| **Evidence** | grep: 6 `setId()`/`setCode()` calls in 3 managers; 6 comments "only allow before id is set" |
| **Consequence** | An object is built half-finished and becomes valid only after a second call by its manager. `Transaction` changes its behaviour once the id is set. The loader has to work around this (comment at line 82). `getId()` on a new sale throws: probe P8. |
| **Removed by** | **A2** (entities check themselves, no `requestedId`). **B1**: `SaleRepository.add` stores a sale and its lines in one step. **C2** for the checkout flow. |

```java
// Category.java:23 and CategoryManager.java:75
/*package*/ void setId() { id = requestedId; }
category.setId();

// TransactionManager.java:82
//do not setId yet or it will lock addTransactionItem
```

**3.5.12 S-11 Inappropriate intimacy**

| | |
|---|---|
| **Fowler** | Inappropriate Intimacy |
| **Where** | `ConfirmPaymentDialog.java:94, 158`; `ReceiptDialog.java:158, 175, 245, 247`; also the entity `Transaction.java:83` |
| **Evidence** | grep: 6 uses of `TransactionManager.POINT_TO_DOLLAR` / `DOLLAR_TO_POINT` in 2 GUI classes, 1 in `Transaction` |
| **Consequence** | GUI classes and an entity depend on the constants of one manager. The loyalty rates cannot move or become settings without editing the screens. |
| **Removed by** | **C2**. |

**3.5.13 S-12 Copy-paste error**

| | |
|---|---|
| **Fowler** | A result of Duplicated Code |
| **Where** | `ConfirmPaymentDialog.java:110, 116–117` |
| **Evidence** | Lines 105–118 printed by the script (`output/3-code-smells.txt`, block S-12) |
| **Consequence** | A new label and a new text area are created, but the next lines set the visibility of the **previous** ones (`redeemLabel`, `redeemTA`). For a public customer the "Redeem Value" label and field stay visible (L-16). |
| **Removed by** | **C1**: the dialog is rebuilt as a page. |

```java
109  JLabel redeemValueLabel = new JLabel("Redeem Value: ");
110  redeemLabel.setVisible(member != null);                 // should be redeemValueLabel
...
115  JTextArea redeemValueTA = new JTextArea(Util.formatDollar(getRedeemPointValue()));
116  redeemTA.setEditable(false);                            // should be redeemValueTA
117  redeemTA.setVisible(member != null);                    // should be redeemValueTA
```

**3.5.14 S-13 Global mutable data**

| | |
|---|---|
| **Fowler** | Global Data, Mutable Data |
| **Where** | `Util.java:9`; used at `Util.java:34, 40` and handed to GUI fields at `ReportPanel.java:80, 89` |
| **Evidence** | SonarQube rule S2885 "Non-thread-safe fields should not be static": 1 issue, the only issue of type "bug" |
| **Consequence** | One `SimpleDateFormat` object is shared by the loaders and by two GUI fields. The class is not safe for use from two threads. |
| **Removed by** | Not carried over. In **B2** the mapper parses dates with `datetime.strptime` and a constant pattern (`legacy_import/mappers.py`); nothing is shared. |

**3.5.15 S-14 Error-hiding defaults (new)**

| | |
|---|---|
| **Fowler** | Not a named smell. The refactoring is "Replace Error Code with Exception". |
| **Where** | `Util.parseIntOrDefault`, `parseDoubleOrDefault`, `parseDateOrDefault` (`Util.java:23–36`) and their 21 call sites; 8 `return;` lines inside `load()` methods |
| **Evidence** | `output/3-code-smells.txt`, block S-14 |
| **Consequence** | Wrong data is accepted as if it were right. An unreadable quantity or price becomes `0`. Unreadable loyalty points become `-1`, which makes the member a first-time buyer with a 20 % discount. A mistyped start date becomes `null`, which means "always valid". Duplicate ids and unknown categories are dropped with no message. By code reading: a sale line with an unknown product leaves a sale with no lines in memory (`TransactionManager.java:60–61, 86–97`), and the next `store()` writes the file without that line. |
| **Removed by** | **B3**: each mapper raises an error with a reason, and the importer lists the row as rejected instead of guessing. |

```java
// Util.java:23-26
public static int parseIntOrDefault(String string, int defaultValue) {
    try { return Integer.parseInt(string); }
    catch (NumberFormatException e) { return defaultValue; }
}
// MemberManager.java:38 and DiscountManager.java:36
int loyaltyPoint = Util.parseIntOrDefault(a[2], -1);
Date start = Util.parseDateOrDefault(a[2], null);
```

```text
rows dropped inside load() without any message: 8
   category/CategoryManager.java:41: if (categoryMap.containsKey(requestedId)) return;
   category/CategoryManager.java:42: if (requestedId.length() != 3) return;
   customer/member/MemberManager.java:43: if (memberMap.containsKey(requestedId)) return;
   discount/DiscountManager.java:45: if (discountMap.containsKey(requestedCode)) return;
   product/ProductManager.java:62: if (productMap.containsKey(id)) return;
   product/ProductManager.java:64: if (barcodeMap.containsKey(barcode)) return;
   product/ProductManager.java:71: if (category == null) return;
   vendor/VendorManager.java:44: if (category == null) return;
```

### 3.6 Data smell catalogue

Smells DS-1 to DS-10 keep the numbers of docs/05 §2.3. **DS-11 and DS-12 are new.** Every example is a real line of `legacy-pos/data-sample/`. The evidence is in `output/5-data-smells.txt`. The fixes are described in docs/07 (Phase 5).

| ID | Data smell | Real example | Evidence | Why it is a problem | Fix in the new schema |
|---|---|---|---|---|---|
| DS-1 | **Repeated group.** Member and date are written on every line of a sale. | `1,CLO/1,F42563743156,2,2013-09-28` and `1,MUG/1,F42563743156,3,2013-09-28` | `(1, F42563743156, 2013-09-28)` appears on 2 lines | Member and date depend on the sale, not on the product: a partial dependency (breaks 2NF). Two lines of one sale can disagree. | `sales_sale` (one row per sale) and `sales_saleline` (one row per product) |
| DS-2 | **Missing facts.** A sale line has no price, discount, points or payment. | `2,STA/1,PUBLIC,1,2013-09-29` | every line has exactly 5 columns | A receipt cannot be printed again. A later price change alters the value of old sales (L-07). | `sales_saleline.unit_price`; discount, points and payment columns on `sales_sale` |
| DS-3 | **Hidden foreign key.** The category is part of the product id. | `CLO/1`, `CLO/2`, `DIA/1`, … | 10 ids, 5 prefixes, 2 products each | One column holds two facts, so it is not atomic (breaks 1NF). Nothing checks that the prefix is a category. | `inventory_product.category_id` as a foreign key; the code stays as a unique business key |
| DS-4 | **Key in the file name, redundant rows.** | `VendorsCLO.dat` … `VendorsSTA.dat` | 5 files with the same md5 checksum; 20 lines, 4 distinct | Each vendor name and description is stored 5 times. A change must be made in 5 files (update anomaly). | `vendors_vendor` (4 rows) and `vendors_vendorcategory` (20 links) |
| DS-5 | **Sentinel values instead of types.** | `MEMBER_FIRST,First purchase by member,ALWAYS,ALWAYS,20,M` and `Ang Lee,R64565FG4,-1` | `ALWAYS` 4 times on 2 lines; flags 3 × `A`, 2 × `M`; 1 member with `-1` | A date column that holds a word is not a date. `-1` points is not a number of points. | `start_date` and `period_days` allow `NULL`; `applies_to` is `MEMBER` or `ALL`; `members_member.has_purchased` |
| DS-6 | **Pseudo-member.** `PUBLIC` is used as a member id. | `2,STA/1,PUBLIC,1,2013-09-29` | 1 line; 0 rows named `PUBLIC` in `Members.dat` | The column points to a member that does not exist. | `sales_sale.member_id` allows `NULL` (no member) |
| DS-7 | **Plain-text passwords.** | `Stacy,…` (7 readable characters), `Johny,…` (8) | 2 rows | Anyone who can open the file can log in as a storekeeper (L-09, risk R-09). | Django `auth_user`: only a salted hash is stored |
| DS-8 | **No schema.** No header, no quoting, no types, no final newline. | first line of `Category.dat` is data: `CLO,Clothing` | 11 files: 0 quote characters, no final newline in any file | A comma inside a value shifts every later column (P4). Nothing says which column is which. | Typed columns with `NOT NULL`, `UNIQUE`, `CHECK` and foreign-key constraints |
| DS-9 | **Spelling errors in master data.** | `STA,Stationary`; `Office Sovenirs`; `A really nice momento` | "Stationary" 11 times, "Sovenirs" 15, "momento" 1 | Search and reports use the wrong words. | Kept unchanged (the migration must not alter business data); listed in docs/07 |
| DS-10 | **Unsafe source.** The legacy program rewrites its own files. | after one new sale: `1,CLO/1,PUBLIC,2,2013-09-28` | probe P1; in `data-sample/` 3 of 4 lines still have a member id | Any `data/` folder that the program has used may already have lost its member sales. | Migration reads `data-sample/` only (risk R-03) |
| DS-11 | **Contradiction between files (new).** A member marked "never purchased" has a sale. | `Ang Lee,R64565FG4,-1` in `Members.dat`; `3,STA/2,R64565FG4,2,2013-09-30` in `Transactions.dat` | script block DS-11 | The same fact is stored in two places that disagree. | Deviation **D-B1** in Phase 5: the sales history wins, `has_purchased` is set to true |
| DS-12 | **Mixed number formats (new).** | prices `21.45`, `12.5`, `2`, `1` in `Products.dat`; percent `20` | price column: `21.45 12.5 5.5 2.5 10.25 9.5 2 1 5.75 3.15` | The format depends on who wrote the line. The legacy program writes `double` values back with `toString`, so `20` returns as `20.0` (`Discount.java:51`) and a price is written like `5.0` (`Product.java:53–56`, output of probe P4). | `DECIMAL(10,2)` for prices, `DECIMAL(5,2)` for the percent: always two decimals |

**Excerpts of the evidence** (`output/5-data-smells.txt`)

```text
-- DS-1  (id, member, date) combinations and how many lines repeat them:
      2 1,F42563743156,2013-09-28
      1 2,PUBLIC,2013-09-29
      1 3,R64565FG4,2013-09-30

-- DS-4  checksum of each vendor file (identical checksum = identical content):
      f2a47b15ccd3eb0bd989626beb532db5 VendorsCLO.dat
      f2a47b15ccd3eb0bd989626beb532db5 VendorsDIA.dat
      f2a47b15ccd3eb0bd989626beb532db5 VendorsMUG.dat
      f2a47b15ccd3eb0bd989626beb532db5 VendorsSNA.dat
      f2a47b15ccd3eb0bd989626beb532db5 VendorsSTA.dat
   vendor lines in total: 20; distinct lines: 4

-- DS-11 Contradiction between files: 'never purchased' member who has a sale
   Members.dat     : Ang Lee,R64565FG4,-1
   Transactions.dat: 3,STA/2,R64565FG4,2,2013-09-30
```

![Terminal: section 5 of the script, first part (DS-1 to DS-8). The full output is in output/5-data-smells.txt.](screenshots/member-b/b05-data-smells.png)

**What is consistent.** The same script checks the links that do hold in the sample data: all 10 product prefixes are categories, all product ids on sale lines exist in `Products.dat`, and all member ids on sale lines exist in `Members.dat` (0 missing in each check). It also records the control totals that Phase 5 uses to prove the migration: 10 products, 3,912 units in stock, stock value 30,244.00; 11 members, 20,698 loyalty points.

**Note on DS-11 for Member C.** Probe P7 shows that the legacy program gives `R64565FG4` the discount `MEMBER_FIRST`, because it only looks at the `-1`. After deviation D-B1 this member counts as a returning customer. The regression case for `R64565FG4` in docs/05 §3.2 has to follow the decision recorded in docs/07.

### 3.7 Defect confirmation

The eight probes of Phase 2 were run again on 1 Dec 2026 against the unmodified legacy classes (`analysis/legacy-bug-probe/run-probe.sh`, called by section 6 of the script). All eight defects are still reproduced. Output: `output/6-defect-probes.txt`.

| Probe | What was run | Observed output | Root cause | Fix in the new system |
|---|---|---|---|---|
| P1 | Load the sample data, save one new public sale, read `Transactions.dat` again | before: `1,CLO/1,F42563743156,2,2013-09-28` → after: `1,CLO/1,PUBLIC,2,2013-09-28` (all three member lines changed) | Inverted condition in `TransactionManager.java:78–80`, then a full rewrite at line 207 | **B1**: `SaleRepository.add` inserts only the new sale (test `test_earlier_member_sales_keep_their_member_after_a_new_sale`) |
| P2 | `deductQuantity("CLO/2", 395)` on a `ProductManager` whose understock table was never requested | `NullPointerException … "this.understockTableModel" is null` | `ProductManager.java:146–150` | Assigned to **C1** (no table model below the view layer) |
| P3 | `addCategory("bks")`, then `getCategory("bks")` | `getCategory("bks") = null` | Stored as typed (`CategoryManager.java:66–77`), looked up in upper case (line 55) | **A2**: `Category.clean()` stores the code in upper case (deviation D-A2a) |
| P4 | Add a product named `Mug, Large`, reload the file | stored `MUG/3,Mug, Large,Big,10,5.0,777,2,5`; reloaded name `Mug`, description `Large`, quantity 0, price 10.0 | `Product.toString` (52–57) writes without quoting; `Util.splitCsv` (47–50) splits at every comma | **B2**: values live in typed columns; the import reads with the `csv` module (tests `test_comma_inside_a_quoted_name_stays_in_the_name`, `test_quoted_comma_survives_import_and_reload`) |
| P5 | `Members.dat` with one line that has no comma | `ArrayIndexOutOfBoundsException: Index 1 out of bounds for length 1`; the manager is not created | `a[1]` read by position in every `load()`; only `IOException` is caught | **B3**: the row is rejected with a reason and the rest is imported (test `test_malformed_row_is_rejected_and_the_rest_still_import`) |
| P6 | `addDiscount` with the existing code `CENTENARY` | `addDiscount duplicate returns false` | `DiscountManager.java:84` returns `false`; `StoreApplication.java:61` ignores the result | The code is the primary key of `discounts_discount`; the import reports a duplicate as a rejected row (**B3**). The message on the "Add discount" page belongs to Member C. |
| P7 | Best discount today for a public customer, a new member and an existing member | public: `null`; new member: `MEMBER_FIRST`; existing member: `MEMBER_SUBSEQ` | Not a defect: all dated promotions in `Discounts.dat` are from 2014 | Behaviour kept. The date is passed in, not read from the clock: assigned to **C3** (risk R-11). |
| P8 | `new Transaction().getId()` | `NullPointerException … "this.id" is null` | `Integer id` returned as `int` (`Transaction.java:14, 52`) | The key of a sale is the database id (`sales/models.py`); it is empty before saving and reading it raises no error |

```text
P1 before: [1,CLO/1,F42563743156,2,2013-09-28, 1,MUG/1,F42563743156,3,2013-09-28, 2,STA/1,PUBLIC,1,2013-09-29, 3,STA/2,R64565FG4,2,2013-09-30]
P1 after : [1,CLO/1,PUBLIC,2,2013-09-28, 1,MUG/1,PUBLIC,3,2013-09-28, 2,STA/1,PUBLIC,1,2013-09-29, 3,STA/2,PUBLIC,2,2013-09-30, 4,SNA/2,PUBLIC,1,2026-12-01]
P4 stored: MUG/3,Mug, Large,Big,10,5.0,777,2,5
P4 reloaded name='Mug' desc='Large' qty=0 price=10.0
P5 java.lang.ArrayIndexOutOfBoundsException: Index 1 out of bounds for length 1
```

![[landscape] Terminal: section 6 of the script. All eight probes reproduce on 1 Dec 2026.](screenshots/member-b/b06-defect-probes.png)

**Found by code reading in this phase (not executed)**

| # | Finding | Where |
|---|---|---|
| 1 | A product id without a slash or number stops start-up in the same way as P5. | `ProductManager.java:66, 73` |
| 2 | A sale line with an unknown product leaves an empty sale in memory; the next rewrite drops the line. | `TransactionManager.java:60–61, 86–97` |
| 3 | When stock is too low at confirmation, the remaining stock is deducted and the sale keeps the larger quantity. | `TransactionManager.java:185–191` |
| 4 | A failure after the points are saved leaves points changed and no sale stored. | `TransactionManager.java:173–207` |
| 5 | `Util.addDate` uses the 12-hour field `Calendar.HOUR`; correct only for start dates at midnight. | `Util.java:16` |

### 3.8 Summary and traceability

**3.8.1 From finding to refactoring**

| Finding | Refactoring | Where it is implemented |
|---|---|---|
| S-01, S-02 (file handling in every Manager), INV-1 | **B1** Extract Repository | `reengineered/core/repository.py`, `<app>/repositories.py` |
| P1, S-10 (load order), DS-1 | **B1** | `sales/repositories.py` (`SaleRepository.add`) |
| P4, DS-8, S-06 (`ALWAYS`, `PUBLIC`, `M`/`A`), S-13 | **B2** Explicit row mapping instead of `toString()` | `legacy_import/mappers.py` |
| P5, S-09, S-14, L-15 | **B3** Validated row-level import with a report and logging | `legacy_import/importer.py`, `legacy_import/report.py`, command `import_legacy` |
| DS-1 … DS-8, DS-11, DS-12 | Phase 5 schema and migration | models and migrations of `inventory`, `vendors`, `discounts`, `sales`; docs/07 |
| S-06 (`-1`), DS-5 (`-1`) | **A1** | `members/models.py` |
| S-10 (`requestedId`), P3 | **A2** | `inventory/models.py`, `members/models.py` |
| S-07 (money), L-08 | **A3** | `core/money.py` |
| S-01, S-02 (table models), S-03, S-05, S-12, P2 | **C1** (assigned) | views and templates |
| S-04, S-11, S-10 (checkout), weaknesses of §3.3.2 | **C2** (assigned) | checkout service |
| S-06 (discount codes), weaknesses of §3.3.1, P7 | **C3** (assigned) | discount rule classes |
| S-08 | Not migrated | – |

**3.8.2 Conclusions**

1. **The problems are concentrated.** Five classes hold half of the cognitive complexity. All five take part in the checkout (stock, best discount, payment, saving the sale), so that is where the new design needs the most care.
2. **The Manager classes are the main cause.** Each one mixes file handling, rules and screen code. This one fact explains S-01, S-02, S-05, S-09 and the defects P1, P2 and P5.
3. **The data has no protection.** Seven conventions (hidden keys, `PUBLIC`, `-1`, `ALWAYS`) hold the files together and no code enforces them. Bad lines are dropped or replaced by defaults without a message (S-14). A relational schema with constraints is therefore needed, not optional.
4. **A sale is not safe.** Completing a sale writes up to three files in sequence with no way back, and the final rewrite destroys member history (P1). The new system must store a sale as one database transaction.
5. **Two findings are new in this phase:** the error-hiding defaults (S-14) and the contradiction between the member file and the sales file (DS-11). Both change what the migration has to do, and both are handled in Phase 5.

## 3. Phase 5: Data Restructuring

### 5.1 Method and tools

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

### 5.2 Starting point: the legacy data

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

### 5.3 The new schema

**5.3.1 Tables**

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

**5.3.2 ER diagram**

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

**5.3.3 The schema as the database holds it**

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

**5.3.4 Rules the database now enforces**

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

### 5.4 Normalisation

For each normal form: what the rule says in one sentence, where the legacy files break it, and how the new schema meets it.

**First normal form (1NF): one value per field, no repeating groups**

| Legacy problem | Evidence | New schema |
|---|---|---|
| The product id `CLO/1` holds two facts in one field: the category `CLO` and the number `1`. The code takes it apart with `id.split("/")` (`ProductManager.java:66`). | `Products.dat` column 1 | `category_id` is its own column with a foreign key. |
| The vendor files have no category column at all. The category is in the file **name** (`VendorManager.java:40` reads characters 7–10). | `VendorsCLO.dat` | `vendors_vendorcategory` has a `category_id` column. |
| A sale is a repeating group: several lines that share one id. | `Transactions.dat` lines 1 and 2 | One row in `sales_sale`, one row per product in `sales_saleline`. |
| Fields hold text where a date or a number is meant. | `ALWAYS` in the date column of `Discounts.dat` | Typed columns; "no value" is NULL. |

We keep the product `code` (`CLO/1`) as a second, unique column. The storekeeper sees and types this code, and rule BR-04 defines how it is numbered, so it is real business data. It is no longer the place where the category is *stored*: the model checks on every save that the prefix of the code equals `category_id` (`Product.clean()`, test `test_code_prefix_must_agree_with_the_category`).

**Second normal form (2NF): every column depends on the whole key**

The key of a line in `Transactions.dat` is (transaction id, product id). The member and the date depend only on the transaction id, which is only part of that key:

```text
1,CLO/1,F42563743156,2,2013-09-28      member and date written twice
1,MUG/1,F42563743156,3,2013-09-28      for the same sale
```

Nothing stops the two lines from disagreeing. In the new schema the member and the date are columns of `sales_sale` (key: sale id), and `sales_saleline` keeps only what depends on the sale **and** the product: `quantity` and `unit_price`. The importer rejects a legacy line that disagrees with the first line of its sale (test `test_line_that_contradicts_its_sale_header_is_reported`).

The vendor files break the same rule in another way: the vendor's description depends only on the vendor, not on the (vendor, category) pair, yet it is typed again in every file. Now the description is stored once in `vendors_vendor`.

**Third normal form (3NF): no column depends on another non-key column**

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

### 5.5 The migration

**5.5.1 Command**

```bash
cd reengineered
python manage.py migrate                                  # create the tables
python manage.py import_legacy ../legacy-pos/data-sample   # load the legacy files
python manage.py import_legacy <folder> --strict          # import nothing if any row is rejected
```

**5.5.2 How it works**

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

**5.5.3 Load order**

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

**5.5.4 Column mapping**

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

### 5.6 Data inconsistencies and how each was resolved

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

**Note for Member C:** `05-team-handoff.md` §3.2 lists the test case "New member `R64565FG4` → `MEMBER_FIRST` 20 %". After D-B1 that case no longer holds for the migrated data. Use a member created with `add_member()` for the first-purchase test.

**Deviation D-B2 (discount percent).** The legacy system accepts any number as a percent. A value above 100 would make the total negative. The new table allows only 0 to 100. No sample row is affected. Test: `test_percent_outside_0_to_100_is_rejected`.

**Deviation D-B3 (unreadable values).** When a number or date in a legacy file cannot be read, the legacy loader silently uses 0, `-1` or "no date" (`Util.parseIntOrDefault`, `parseDoubleOrDefault`, `parseDateOrDefault`). A mistyped start date therefore turns a one-week promotion into a permanent one. The importer rejects such a row and reports it. No sample row is affected. Tests: `test_bad_number_is_reported_instead_of_becoming_zero`, `test_a_mistyped_date_is_reported_not_turned_into_always`.

### 5.7 Validation

**5.7.1 Validation report printed by the import**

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

**5.7.2 Independent check with other tools**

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

**5.7.3 Before and after, per data smell**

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

**5.7.4 The migrated tables in the browser**

Screenshots of the read-only Django admin on the migrated database:

![Database view 1: the tables of the new database in the read-only Django admin](screenshots/member-b-db/admin-01-tables.png)

![Database view 2: 10 products, each linked to its category](screenshots/member-b-db/admin-03-products.png)

![Database view 3: 11 members; Ang Lee has 0 points and "has purchased" set (deviation D-B1)](screenshots/member-b-db/admin-04-members.png)

![Database view 4: 5 discounts; start date and period are empty where the file said ALWAYS](screenshots/member-b-db/admin-05-discounts.png)

![Database view 5: 20 vendor-category links replace the five vendor files](screenshots/member-b-db/admin-07-vendor-categories.png)

![Database view 6: 3 sales; sale 2 has no member (legacy PUBLIC)](screenshots/member-b-db/admin-08-sales.png)

![Database view 7: 4 sale lines with their unit price](screenshots/member-b-db/admin-09-sale-lines.png)

![Database view 8: a storekeeper's password stored as a salted hash](screenshots/member-b-db/admin-11-storekeeper-password-hash.png)

**5.7.5 Automated tests**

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

### 5.8 Choice of database

**Development and tests: SQLite.** It is one file, needs no server and no installation, so every team member and the marker can run the system with `python manage.py migrate`. The test runner builds a fresh SQLite database in memory in a few seconds.

**Production: PostgreSQL**, by setting `POS_DB_ENGINE=django.db.backends.postgresql` and the other `POS_DB_*` variables (`reengineered/README.md`). A shop with more than one till needs several users writing at the same time, which is the limit of SQLite and the reason the legacy system (one user, whole file rewritten) cannot grow. No code changes: the models, migrations and repositories contain no SQLite-specific code. The one database-specific step, moving the id counter past the imported sale numbers, is done through Django's own `sequence_reset_sql` (`SaleRepository.sync_id_sequence`).

One difference to know: SQLite stores a `DECIMAL` as a number and shows `12.5`, while Django always reads it back as `12.50`. PostgreSQL stores `NUMERIC(10,2)` exactly. Money is never handled as a float in our code (Member A's `Money`, refactoring A3).

### 5.9 What the other layers get from this phase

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

### 5.10 Risks touched by this phase

| Risk | Status after Phase 5 |
|---|---|
| R-03 Data corruption during migration | **Mitigated**: migration from `data-sample/`, row counts, control totals and a foreign-key check; rejected rows are reported, never dropped silently |
| R-09 Plain-text passwords carried over | **Mitigated**: hashed at import; a test checks that the hash does not contain the password |
| R-10 Money precision | **Mitigated** in the schema: `DECIMAL` columns, two decimals fixed at import |
| R-13 Encoding of curly apostrophes | **Mitigated**: files read as UTF-8; test compares the stored text |
| New: prices of old sales are an assumption (A-B1) | Low impact (4 lines); stated in the report |
| New: SQLite shows decimals without trailing zeros | Low; display only, see §5.8 |

## 4. Code Restructuring: Refactorings B1–B3

### B1: Extract Class → Repository

| | |
|---|---|
| **Smell** | Duplicated code and a large class with several reasons to change. Each Manager opens its own file, parses it, keeps the rows in a list and one or more maps, validates input, applies business rules, feeds a Swing table and writes the whole file back. |
| **Found in** | `load()` in 7 classes and `store()` in 5: `CategoryManager.java:34, 117`; `MemberManager.java:33, 152`; `DiscountManager.java:32, 144`; `ProductManager.java:47, 236`; `TransactionManager.java:53, 210`; `StoreKeeperManager.java:38`; `VendorManager.java:34` |
| **Traces to** | S-01, S-02, INV-1; defect P1 |
| **Evidence** | `analysis/reverse-engineering/output/3-code-smells.txt` (S-01, S-02): 7 `load()`, 5 `store()`, 7 copies of the "read lines → split → for each" loop. SonarQube: 6 duplicated blocks, 82 duplicated lines. |
| **Why it matters** | To move from files to a database, all 7 classes would have to be edited, and each edit sits next to business rules. A business rule cannot be tested without real files on disk. Because `store()` rewrites the **whole** file from memory, one wrong object in memory damages every row: this is how defect P1 turns all earlier member sales into `PUBLIC`. |

**Before (legacy)**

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

**After**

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
| Commit | `52697d5` |
| Code | `reengineered/core/repository.py`; `repositories.py` in `inventory/`, `members/`, `discounts/`, `vendors/`, `sales/`, `accounts/`; `inventory/services.py`, `members/services.py` |
| Tests | `inventory/tests/test_repositories.py` (16), `members/tests/test_member_repository.py` (6), `vendors/tests/test_vendors.py` (4), `sales/tests/test_sales.py` (14): 40 tests, all passing; the discount repository is tested in `discounts/tests/test_discount_model.py` |

### B2: Replace `toString()` serialisation with an explicit mapper

| | |
|---|---|
| **Smell** | The storage format has no definition. A line in a data file is whatever `toString()` prints, and reading is done by position (`a[0]`, `a[1]`, `a[4]` …) in a different class. Display and storage are the same method. |
| **Found in** | Writing: `Product.java:52-57`, `Category.java:26-30`, `Member.java:40-44`, `Discount.java:45-54`, `TransactionItem.java:39-50`. Reading: `load()` in each Manager, e.g. `ProductManager.java:50-55`. Splitting: `Util.java:47-50`. |
| **Traces to** | DS-1, DS-8; defects P1 and P4; limitation L-02 |
| **Evidence** | Probe P4: storing a product named `Mug, Large` and loading it again gives name `Mug`, description `Large`, quantity 0, price 10.0. `5-data-smells.txt` DS-8: no file has a header or a quote character. |
| **Why it matters** | A comma typed into a name silently shifts every later column. Nobody can change how a product is shown without changing the file format. Conventions such as `ALWAYS`, `-1`, `M`/`A` and `PUBLIC` are scattered over the classes that read and write them. |

**Before (legacy)**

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

**After**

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
| Commit | `eee46cf` (mappers); table definitions in `b3619b9` |
| Code | `reengineered/legacy_import/mappers.py`; `models.py` in `inventory/`, `vendors/`, `discounts/`, `sales/` |
| Tests | `legacy_import/tests/test_mappers.py`: 24 tests, all passing (no database needed) |

### B3: Replace swallowed errors with validated row-level loading

| | |
|---|---|
| **Smell** | Errors are hidden. A problem while loading data has one of three outcomes, and none of them tells the user: the row is skipped without a message; an unreadable value is replaced by 0, `-1` or "no date"; or an exception escapes and the program cannot start. Other failures are printed with `printStackTrace()` to a console the storekeeper never sees. |
| **Found in** | `printStackTrace()`: 16 calls in 7 Managers. Silent skips in `load()`: `CategoryManager.java:41-42`, `MemberManager.java:43`, `DiscountManager.java:45`, `ProductManager.java:62, 64, 71`, `VendorManager.java:44`. Silent defaults: `Util.java:23-36`, used at 21 places. |
| **Traces to** | S-09, S-14; defect P5; limitations L-03, L-15 |
| **Evidence** | SonarQube rule S4507 (16 issues) and S1166 (18 issues). Probe P5: one malformed line gives `ArrayIndexOutOfBoundsException: Index 1 out of bounds for length 1` and the application does not start. `3-code-smells.txt` S-09 and S-14. |
| **Why it matters** | Data can be lost or changed during loading and nobody finds out. The next `store()` then writes the damaged state back over the file. A typing mistake in one line stops the whole shop from opening. |

**Before (legacy)**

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

**After**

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
| Commit | `ea1bab1` |
| Code | `reengineered/legacy_import/importer.py`, `report.py`, `management/commands/import_legacy.py`; `LOGGING` in `pos/settings.py` |
| Tests | `legacy_import/tests/test_import_rejections.py` (18) and `test_import_sample.py` (24): 42 tests, all passing |

### Intentional deviations from legacy behaviour

Each is a place where keeping the legacy behaviour would keep a defect. Each has a test.

| ID | Deviation | Legacy behaviour | Reason | Test |
|---|---|---|---|---|
| D-B1 | A member who appears in a sale is not a first-time buyer | `Ang Lee,R64565FG4,-1` would get `MEMBER_FIRST` although sale 3 is his | The two files contradict each other (DS-11); the sales history is the record of what happened | `test_deviation_d_b1_ang_lee_has_a_sale_so_he_is_not_a_first_time_buyer` |
| D-B2 | A discount percent must be between 0 and 100 | any number accepted | above 100 the total becomes negative | `test_percent_outside_0_to_100_is_rejected` |
| D-B3 | An unreadable number or date in a data file rejects the row | replaced by 0, `-1` or "no date" | a mistyped date made a promotion permanent; a mistyped quantity became 0 | `test_bad_number_is_reported_instead_of_becoming_zero`, `test_a_mistyped_date_is_reported_not_turned_into_always` |
| D-B4 | A missing data file stops the import | program starts with an empty list and later overwrites the file | an empty product list is not a valid starting state | `test_missing_file_stops_the_import_and_changes_nothing` |
| D-B5 | A sale line for an unknown member is rejected | shown as `PUBLIC` | a sale cannot point to a member that does not exist; a person must decide | `test_sale_line_for_unknown_product_or_member_is_reported` |

No sample row is affected by D-B2 to D-B5. D-B1 affects one member.

### Traceability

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

## 5. Testing Evidence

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

## 6. Appendix

### 6.1 Member B commits

| Commit | Content |
| --- | --- |
| `b3619b9` | Data restructuring: add product, vendor, discount and sale tables |
| `52697d5` | Refactoring B1: extract data access into repository classes |
| `eee46cf` | Refactoring B2: replace toString() file format with explicit row mappers |
| `ea1bab1` | Refactoring B3: validated row-level import instead of swallowed errors |
| `5782c59` | SonarQube setup: find the base profile on newer servers |
| `49514b8` | Reverse engineering: add reproducible metrics and smell evidence tool |
| `e2b7986` | Data restructuring: add migration validation tool and ER diagram generator |
| `54c159a` | Reverse engineering: count same-package dependencies and add DS-12 evidence |
| `f0a7972` | Docs: Phase 3 reverse engineering with SonarQube evidence |
| `7fa2527` | Docs: Phase 5 data restructuring with migration evidence |
| `72482d5` | Docs: refactoring log B1-B3 with before/after code and deviations |
| `254efb2` | Docs: Member B report, live demo guide, index and risk register update |
| `4ee8c0f` | Docs: record the commit of each refactoring in the log and report |
| `aaaeaef` | Docs: how to capture the terminal screenshots |
| `54f89b9` | Docs: refresh the commit list in the Member B report |
| `9ae7425` | Merge pull request #1 from NOMI9797/b/data-layer |
| `59c28ce` | Docs: add terminal screenshots of the Phase 3 and Phase 5 tool runs |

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
