# Phase 6 — Forward Engineering (Member C)

## Technology and structure

The replacement uses Python 3.12/3.13 and Django 5.2 with SQLite for local development and PostgreSQL as a deployment option. Django provides the ORM and migrations used by the repository layer, built-in authentication for the storekeeper login, URL routing and templates for MVC/MVT, transaction support for checkout, and an integrated test runner. This replaces a desktop Swing interface coupled to business managers and hand-written text-file persistence.

```mermaid
flowchart TD
  Browser[Storekeeper browser] --> URLs[URL routes / Django auth]
  URLs --> Views[Thin views]
  Views --> Templates[HTML templates]
  Views --> Services[Inventory, discount, checkout, report services]
  Services --> Domain[Models and Money]
  Services --> Repos[Repositories]
  Repos --> ORM[Django ORM]
  ORM --> DB[(SQLite / PostgreSQL)]
  Services -->|sale_completed signal| Observer[Understock alert receiver]
  Settings[Environment settings] --> Loyalty[LoyaltyPolicy singleton]
  Loyalty --> Services
```

Django's MVT maps to MVC: model classes represent data and domain state, view functions are controllers, and templates render the view. Views validate request shape and format responses; services own business decisions; repositories are the only application layer that queries the ORM. Checkout writes the sale, lines, stock, and member balance within a database transaction. The `sale_completed` observer reports sold products that have reached their stock threshold. `loyalty_policy()` caches one immutable policy instance loaded from settings.

## Feature routes

| Feature | Route | Rule-owning service |
|---|---|---|
| Storekeeper login | `/login/` | Django authentication |
| Checkout and receipt | `/checkout/`, `/checkout/receipt/<id>/` | `sales.services.CheckoutService` |
| Categories | `/categories/` | `inventory.services.add_category` |
| Members | `/members/` | `members.services.add_member` |
| Products | `/products/` | `inventory.services.add_product` |
| Low stock / purchase order | `/inventory/understock/` | `understock_products`, `generate_purchase_order` |
| Discounts | `/discounts/` | `discounts.services.add_discount` |
| Reports | `/reports/` | `reports.services.report_data` |

## Legacy and new architecture

| Concern | Legacy POS | Reengineered POS |
|---|---|---|
| Presentation | Swing panels and dialogs mixed into managers | Django views and templates |
| Business rules | Split between dialogs, managers, models and callbacks | App service functions and `CheckoutService` |
| Persistence | Seven managers parse and rewrite `.dat` files | Repository classes over typed relational models |
| Checkout | GUI collects values and coordinates stock/points/payment | One atomic checkout service |
| Discounts | Code-string conditional chain | Small eligibility rule classes and highest eligible rate |
| Alerts | Listener callbacks from business objects | `sale_completed` signal and receiver |
| Settings | Rates and paths embedded in code | Environment-backed Django settings and shared `LoyaltyPolicy` |
| Error handling | Parsing failures and printed stack traces | Validation errors surfaced as page messages; database rollback on checkout failure |
| Platform | Java desktop application | Python/Django web application |
| Verification | Legacy JUnit suite | Django regression and model tests |

## Legacy class to new file mapping

| Legacy class / feature | New location |
|---|---|
| `StoreApplication`, `LoginDialog`, `StorekeeperManager` | `pos/urls.py`, `pos/views.py`, `core/templates/core/login.html`, Django auth |
| `CategoryManager`, `CategoryPanel` | `inventory/repositories.py`, `inventory/services.py`, `pos/views.py`, `core/templates/core/form.html` |
| `MemberManager`, `MemberPanel` | `members/repositories.py`, `members/services.py`, shared form template |
| `ProductManager`, `ProductPanel` | `inventory/repositories.py`, `inventory/services.py`, shared form template |
| `DiscountManager`, `DiscountPanel` | `discounts/repositories.py`, `discounts/rules.py`, `discounts/services.py`, shared form template |
| `Transaction`, `TransactionItem`, `TransactionManager` | `sales/models.py`, `sales/repositories.py`, `sales/services.py` |
| `CheckoutPanel`, `ConfirmPaymentDialog` | `pos/views.py`, checkout and receipt templates, `CheckoutService` |
| `ProductManager` understock/purchase-order operations | `inventory/services.py`, `sales/signals.py`, understock template |
| `ReportPanel` | `reports/services.py`, reports view and template |
| `Util.formatDollar` | `core/money.py` |
| `*PanelListener` low-stock callbacks | `sales/signals.py` |

## Measured architecture changes

The source-level count for this design is six legacy manager/business classes with presentation responsibilities (the four manager screens, transaction/checkout, and reports); the new business services have no template or GUI imports: **6 → 0**. Persistence calls are confined to the repository layer, and the seven repeated legacy file loaders/storers are replaced by the one-off import plus repositories. Checkout's discount, points, payment, stock update and sale persistence are coordinated by one service. The suite ran **189 tests, all passing**.

## C1 — Separate presentation from business classes

**Finding:** S-05, S-12, L-12 and P2. Legacy manager and transaction code generated table models and fired Swing table callbacks, coupling business state to open windows. The new URL/view/template layer handles display, app services handle rules, and a Django signal observes completed sales. Business modules do not import Swing or templates. This is the Move Method / MVC separation refactoring. Validation: the service and repository tests, and the full suite of 189 tests, all pass.

## C2 — Extract a single checkout service

**Finding:** S-04, S-11, L-11 and L-13. The legacy UI and transaction managers duplicated redemption caps and read rate constants directly. `CheckoutService.complete()` validates quantities and stock, picks the best eligible discount, calculates money and points, checks payment, updates member and stock, and saves header and lines atomically. Rates come from one cached `LoyaltyPolicy`. A representative regression case is 2 × CLO/1 and 3 × MUG/1: $73.65 subtotal, $7.37 discount, $66.28 due, 7 points earned. Focused service tests cover these values and rollback conditions.

## C3 — Replace discount condition chain with rules

**Finding:** S-06 and BR-07–BR-09. Eligibility is represented by `AllCustomersRule`, `FirstPurchaseRule`, and `SubsequentPurchaseRule` in `discounts/rules.py`. The service filters active/eligible promotions and selects the greatest percentage. Passing the business date into the rule keeps date-boundary checks deterministic. Focused tests cover member/public eligibility and the inclusive end date.

## Test plan and result

Tests map the service rules to concrete examples in `sales/tests/test_checkout_service.py` and inventory/discount service tests; the existing repository/model suite covers persistence invariants and B's import tests cover migrated sample data. The sample case above is asserted exactly. Verification: `python manage.py check` reported no issues and `python manage.py test` ran **189 tests, OK**. The supported Python versions are 3.12 and 3.13 (`reengineered/README.md`); the run saved in `analysis/forward-engineering/test-output.txt` used Python 3.12.13 and Django 5.2.19.

![Terminal: the combined Django test suite run on the merged main branch (189 tests, OK)](screenshots/member-c/ui-10-tests.png)

## Application screenshots

The pages below were captured from the running application (`python manage.py runserver`) on a database filled by `python manage.py import_legacy ../legacy-pos/data-sample`, logged in as the migrated storekeeper `Stacy`.

![Storekeeper login page (Django authentication)](screenshots/member-c/ui-01-login.png)

![Checkout: member F42563743156 buys 2 x CLO/1 and 3 x MUG/1](screenshots/member-c/ui-02-checkout.png)

![Receipt of that sale: subtotal $73.65, discount $7.37, total $66.28, 7 points earned](screenshots/member-c/ui-03-receipt.png)

![Receipt of a sale that brings a product down to its threshold: the low-stock alert from the sale_completed observer](screenshots/member-c/ui-03b-receipt-low-stock-alert.png)

![Categories: BKS added; a second CLO is refused with the legacy message](screenshots/member-c/ui-04-add-category.png)

![Members: new member A0001 saved](screenshots/member-c/ui-05-add-member.png)

![Products: a new product in category MUG receives the id MUG/3](screenshots/member-c/ui-06-add-product.png)

![Discounts: DEMO_DAY saved (code stored in upper case)](screenshots/member-c/ui-07-add-discount.png)

![Low stock and purchase order: products at their threshold after the sales](screenshots/member-c/ui-08-understock.png)

![Reports: transactions, inventory and members](screenshots/member-c/ui-09-reports.png)

The sample sale gives the values of the regression case: subtotal $73.65, 10 % discount $7.37, total $66.28 and 7 points earned. Payment was $70.00, so the change is $3.72.
