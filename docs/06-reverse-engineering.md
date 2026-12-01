# Phase 3: Reverse Engineering

**Owner:** Member B (Suleman Ahmadzai)
**Legacy system:** University Souvenir Store POS (`legacy-pos/`, unmodified copy of `yangzai/unit1-ca` @ `87bee5f`)
**Analysed on:** 1 Dec 2026
**Builds on:** Phase 1 inventory (`01-inventory-analysis.md`) and Phase 2 legacy documentation (`02-legacy-system-documentation.md`)

Phase 2 already recovered the architecture, the class diagram and the checkout sequence (docs/02 §2.2). This phase does not repeat them. It goes one level deeper:

* it **measures** every class with tools,
* it **recovers three algorithms** and the **data model** from the code and the files,
* it turns the smell list handed over by Member A (docs/05 §2.1 and §2.3) into a **catalogue with evidence**: location, code, a number from a tool, the consequence and the refactoring that removes it.

Every number in this document comes from a tool run on the unmodified legacy code. The commands and their saved output are in `analysis/reverse-engineering/`.

---

## 3.1 Method and tools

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

![Quality profile used for the scan](screenshots/member-b-sonar/sonar-b10-quality-profile.png)
*SonarQube: the "POS Inventory" quality profile that the scan used.*

**How to reproduce** (from the repository root, SonarQube running):

```bash
./analysis/sonarqube/run-sonar-scan.sh                          # scan the legacy code
./analysis/reverse-engineering/reverse-engineering.sh           # all six sections
./analysis/reverse-engineering/reverse-engineering.sh 3         # or one section only
```

![Terminal: SonarScanner analyses the unmodified legacy code](screenshots/member-b/b01-sonar-scan.png)
*Terminal: `run-sonar-scan.sh` compiles the legacy code and sends it to SonarQube (ANALYSIS SUCCESSFUL).*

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

![SonarQube overview of the legacy project](screenshots/member-b-sonar/sonar-b01-overview.png)
*SonarQube: overview of project `legacy-pos`.*

---

## 3.2 Code metrics per class

### 3.2.1 What each column means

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

* **219 or 255 methods.** SonarQube counts 219 methods. It does not count the methods written inside anonymous inner classes. The bytecode holds 13 anonymous classes with 36 such methods, so the real total is 255. For `ProductManager` this gives 11 + 8 = 19, the figure used in Phase 1.
* **100 or 109 issues.** The table adds up to 100 issues because it lists production files only. The other 9 issues are in the test files (`output/2-sonar-issues.txt`: 7 × S1186, 1 × S2699, 1 × S1135).
* **Out and In.** By default jdeps hides dependencies between classes of the same package. The script switches this off (`-filter:none`), so Out and In count every other class of the application, inside and outside the package. Inner and anonymous classes are counted with the class that contains them.

### 3.2.2 The table (sorted by cognitive complexity)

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

![Terminal: metrics per class from SonarQube, javap and jdeps](screenshots/member-b/b02-class-metrics.png)
*Terminal: section 1 of the script. The table above is this output plus the responsibilities column. The lower part lists the six business classes that need the GUI toolkit and the five highest classes per measure.*

![Cyclomatic complexity per file in SonarQube](screenshots/member-b-sonar/sonar-b02-complexity-by-file.png)
*SonarQube, Measures → Complexity → Cyclomatic complexity, shown per file.*

### 3.2.3 What the table shows

| Observation | Numbers |
|---|---|
| The business layer is harder to follow than the GUI, although it is smaller. | 21 business classes: 1,268 code lines, cognitive complexity 212. 18 GUI classes: 1,485 code lines, cognitive complexity 138. |
| The seven Manager classes hold a large share of the problems. | 790 of 2,848 code lines (28 %), but 147 of 351 cognitive complexity (42 %) and 46 of 100 issues. |
| Six business classes cannot be compiled without the GUI toolkit. | `ProductManager`, `Transaction`, `DiscountManager`, `TransactionManager`, `MemberManager`, `CategoryManager`. Together they contain 7 anonymous Swing table models. |
| Complexity is concentrated. | 13 of 40 classes have cognitive complexity 0. The five worst classes below hold 176 of 351 (50 %). |
| `StoreApplication` is the only place that knows every part. | Fan-out 29. This is expected for a start-up class, so it is not counted as a problem. |
| `Util` is used from everywhere. | Fan-in 16. A change to one of its parsers affects every loader (see S-14). |

### 3.2.4 The five worst classes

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

![Cognitive complexity per file in SonarQube](screenshots/member-b-sonar/sonar-b03-cognitive-complexity-by-file.png)
*SonarQube, Measures → Complexity → Cognitive Complexity, shown per file.*

---

## 3.3 Recovered algorithms

The source lines of the three algorithms are printed with line numbers by section 4 of the script (`output/4-algorithms.txt`). The pseudocode below was written from those lines.

### 3.3.1 Best-discount selection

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

### 3.3.2 Completing a sale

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

### 3.3.3 Product id generation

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

---

## 3.4 Recovered legacy data model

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

---

## 3.5 Code smell catalogue

Smells S-01 to S-13 keep the numbers given by Member A in docs/05 §2.1. **S-14 is new** and was found in this phase. Refactorings: A1–A3 are done by Member A (docs/04), B1–B3 by Member B (docs/08), C1–C3 are assigned to Member C (docs/05 §3.1).

### 3.5.1 Summary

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

![SonarQube issues grouped by rule](screenshots/member-b-sonar/sonar-b05-issues-by-rule.png)
*SonarQube, Issues, grouped by rule: the counts used in the "Evidence" column.*

![Terminal: SonarQube issues by rule read through the Web API](screenshots/member-b/b03-sonar-issues.png)
*Terminal: section 2 of the script. The same counts with the rule keys, the classes they are in, the long and complex methods, and the duplicated blocks.*

![Terminal: grep evidence for code smells S-01 to S-05](screenshots/member-b/b04-code-smells.png)
*Terminal: section 3 of the script, first part (S-01 to S-05). The full output for S-01 to S-14 is in `output/3-code-smells.txt`.*

### 3.5.2 S-01 Large class with mixed responsibilities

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

*(file I/O = `Files.lines/write/list` calls; validation = `IllegalArgumentException` mentions; table model = `new AbstractTableModel`; GUI updates = `fireTable…` calls.)*

### 3.5.3 S-02 Duplicated code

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

![Duplicated lines per file in SonarQube](screenshots/member-b-sonar/sonar-b04-duplications-by-file.png)
*SonarQube, Measures → Duplications, per file.*

![The two identical table models in ProductManager](screenshots/member-b-sonar/sonar-b09-duplicated-code-productmanager.png)
*SonarQube code view of `ProductManager`: the duplicated block is marked in the margin.*

### 3.5.4 S-03 Long method

| | |
|---|---|
| **Fowler** | Long Method |
| **Where** | `ConfirmPaymentDialog.getPaymentPanel` (41–242), `ReceiptDialog.getAdditionalInfo` (81–223), `DiscountPanel.newDiscountPanel` (99–230), `ProductPanel.newProductPanel` (75–195) |
| **Evidence** | SonarQube rule S138 (limit 75 code lines): 165, 124, 96 and 87 code lines. Rule S3776 (limit 15): `getPaymentPanel` has cognitive complexity 36, `Transaction.addTransactionItem` (138) has 17. |
| **Consequence** | Layout code, input checks and a business rule are in one method. The copy-paste error S-12 is inside the longest one and was not noticed. |
| **Removed by** | **C1** (screens become templates and views) and **C2** (rules move to a service). |

The handoff (docs/05) gives about 200 and 140 lines for the first two methods. That is the distance from the first to the last line (202 and 143). SonarQube counts only lines with code, which gives 165 and 124.

![SonarQube issues for long methods](screenshots/member-b-sonar/sonar-b07-issues-long-methods.png)
*SonarQube, rule S138 "Methods should not have too many lines": 4 issues.*

![SonarQube issues for cognitive complexity](screenshots/member-b-sonar/sonar-b08-issues-cognitive-complexity.png)
*SonarQube, rule S3776 "Cognitive Complexity of methods should not be too high": 2 issues.*

### 3.5.5 S-04 Business rule repeated in three classes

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

### 3.5.6 S-05 Layer violation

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

### 3.5.7 S-06 Magic numbers and strings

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

### 3.5.8 S-07 Primitive obsession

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

### 3.5.9 S-08 Dead code

| | |
|---|---|
| **Fowler** | Dead Code, Speculative Generality (a printer class hierarchy that is never used as one) |
| **Where** | `AdhesiveLabelPrinter` (never referenced); `Printer.id` (written, never read; `count` exists only to fill it) and `getTag()` (returns `null` in both subclasses, never called); `VendorManager` (created at `StoreApplication.java:43`, never asked for anything); 2 of the 4 `FeaturePanel` constructors (lines 11 and 19); commented-out methods in `Member.java:70–107` and `PublicCustomer.java:21–39` |
| **Evidence** | grep: 62 commented-out code lines, 12 TODO comments, 1 class with 0 references. SonarQube: 6 × S125 (commented-out code), 6 × S1128 (unused imports), 1 × S1068 (unused private field in `Printer`). |
| **Consequence** | Readers cannot tell what is in use. The vendor files are read at every start for nothing. |
| **Removed by** | Not carried into the new system. Vendors are kept as **data** (tables `vendors_vendor`, `vendors_vendorcategory`), because data must not be lost. |

### 3.5.10 S-09 Swallowed exceptions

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

![SonarQube issues for printStackTrace](screenshots/member-b-sonar/sonar-b06-issues-printstacktrace.png)
*SonarQube, rule S4507: the 16 `printStackTrace()` calls.*

### 3.5.11 S-10 Temporal coupling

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

### 3.5.12 S-11 Inappropriate intimacy

| | |
|---|---|
| **Fowler** | Inappropriate Intimacy |
| **Where** | `ConfirmPaymentDialog.java:94, 158`; `ReceiptDialog.java:158, 175, 245, 247`; also the entity `Transaction.java:83` |
| **Evidence** | grep: 6 uses of `TransactionManager.POINT_TO_DOLLAR` / `DOLLAR_TO_POINT` in 2 GUI classes, 1 in `Transaction` |
| **Consequence** | GUI classes and an entity depend on the constants of one manager. The loyalty rates cannot move or become settings without editing the screens. |
| **Removed by** | **C2**. |

### 3.5.13 S-12 Copy-paste error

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

### 3.5.14 S-13 Global mutable data

| | |
|---|---|
| **Fowler** | Global Data, Mutable Data |
| **Where** | `Util.java:9`; used at `Util.java:34, 40` and handed to GUI fields at `ReportPanel.java:80, 89` |
| **Evidence** | SonarQube rule S2885 "Non-thread-safe fields should not be static": 1 issue, the only issue of type "bug" |
| **Consequence** | One `SimpleDateFormat` object is shared by the loaders and by two GUI fields. The class is not safe for use from two threads. |
| **Removed by** | Not carried over. In **B2** the mapper parses dates with `datetime.strptime` and a constant pattern (`legacy_import/mappers.py`); nothing is shared. |

### 3.5.15 S-14 Error-hiding defaults (new)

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

---

## 3.6 Data smell catalogue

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

![Terminal: data smell evidence from the legacy sample data](screenshots/member-b/b05-data-smells.png)
*Terminal: section 5 of the script, first part (DS-1 to DS-8). The full output is in `output/5-data-smells.txt`.*

**What is consistent.** The same script checks the links that do hold in the sample data: all 10 product prefixes are categories, all product ids on sale lines exist in `Products.dat`, and all member ids on sale lines exist in `Members.dat` (0 missing in each check). It also records the control totals that Phase 5 uses to prove the migration: 10 products, 3,912 units in stock, stock value 30,244.00; 11 members, 20,698 loyalty points.

**Note on DS-11 for Member C.** Probe P7 shows that the legacy program gives `R64565FG4` the discount `MEMBER_FIRST`, because it only looks at the `-1`. After deviation D-B1 this member counts as a returning customer. The regression case for `R64565FG4` in docs/05 §3.2 has to follow the decision recorded in docs/07.

---

## 3.7 Defect confirmation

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

![[landscape] Terminal: defect probes P1 to P8 re-run on the legacy code](screenshots/member-b/b06-defect-probes.png)
*Terminal: section 6 of the script. All eight probes reproduce on 1 Dec 2026.*

**Found by code reading in this phase (not executed)**

| # | Finding | Where |
|---|---|---|
| 1 | A product id without a slash or number stops start-up in the same way as P5. | `ProductManager.java:66, 73` |
| 2 | A sale line with an unknown product leaves an empty sale in memory; the next rewrite drops the line. | `TransactionManager.java:60–61, 86–97` |
| 3 | When stock is too low at confirmation, the remaining stock is deducted and the sale keeps the larger quantity. | `TransactionManager.java:185–191` |
| 4 | A failure after the points are saved leaves points changed and no sale stored. | `TransactionManager.java:173–207` |
| 5 | `Util.addDate` uses the 12-hour field `Calendar.HOUR`; correct only for start dates at midnight. | `Util.java:16` |

---

## 3.8 Summary and traceability

### 3.8.1 From finding to refactoring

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

### 3.8.2 Conclusions

1. **The problems are concentrated.** Five classes hold half of the cognitive complexity. All five take part in the checkout (stock, best discount, payment, saving the sale), so that is where the new design needs the most care.
2. **The Manager classes are the main cause.** Each one mixes file handling, rules and screen code. This one fact explains S-01, S-02, S-05, S-09 and the defects P1, P2 and P5.
3. **The data has no protection.** Seven conventions (hidden keys, `PUBLIC`, `-1`, `ALWAYS`) hold the files together and no code enforces them. Bad lines are dropped or replaced by defaults without a message (S-14). A relational schema with constraints is therefore needed, not optional.
4. **A sale is not safe.** Completing a sale writes up to three files in sequence with no way back, and the final rewrite destroys member history (P1). The new system must store a sale as one database transaction.
5. **Two findings are new in this phase:** the error-hiding defaults (S-14) and the contradiction between the member file and the sales file (DS-11). Both change what the migration has to do, and both are handled in Phase 5.
