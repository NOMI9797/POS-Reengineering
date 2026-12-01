# Member C Report Section

## Phase 6: Forward Engineering

Member C delivered the presentation, service, and regression-test layer for the POS rebuild. Django MVT provides the MVC structure: authenticated routes lead to thin views and templates, views call services, services use repositories, and repositories are the only application code that queries the Django ORM. This keeps business decisions independent of screen rendering and storage.

The system provides routes for login, checkout/receipt, category and member registration, product entry, low-stock purchase orders, discount entry, and reports. `CheckoutService` coordinates discount selection, payment and redemption validation, loyalty updates, stock deduction, sale header/line persistence, and the completion signal inside a database transaction. Discount strategies isolate customer and first/subsequent purchase eligibility. A shared `LoyaltyPolicy` reads configurable point rates once; the sale-completed observer calculates the low-stock alert.

We selected Django because its authentication, ORM, migrations, request routing, templates, transaction management, and test runner fit the required layered web application directly. SQLite supports local development; Django's database configuration allows PostgreSQL for deployment. The architecture and legacy mapping are in `09-forward-engineering-member-C.md`.

## Refactoring and test evidence

C1 separates UI rendering from business logic, C2 centralizes the full checkout use case, and C3 replaces discount branching with rule objects. Regression coverage includes the legacy sample total ($66.28) and 7 earned points, discount eligibility/date boundaries, inventory limits, payment and redemption, stock updates, and alert conditions. `python manage.py check` reported no issues; `python manage.py test` ran 189 tests successfully.
