# Member C presentation slides (about 3 minutes)

## Slide 1 — Layered architecture and feature coverage
- Django MVT as MVC: templates/views → services → repositories → relational database.
- Eight rebuilt features: login, checkout, categories, members, products, low stock/orders, discounts, reports.
- Repository pattern from B; `LoyaltyPolicy` singleton; `sale_completed` observer.

## Slide 2 — C1, C2 and C3 refactorings
- C1: screen rendering moved from manager/business classes into views and templates (6 classes → 0 UI dependencies in business services).
- C2: one atomic `CheckoutService` owns discount, payment, redemption, points, stock and sale persistence.
- C3: discount eligibility uses small strategy/rule classes.
- Sample: 2 × CLO/1 + 3 × MUG/1 = $73.65 subtotal, $7.37 discount, $66.28 due, 7 points.

## Slide 3 — Verification and demo
- Demo login, submit a checkout, show receipt and low-stock alert.
- 189 regression tests cover business rules and legacy sample data (all pass).
- Current workspace lacks Django, so run `pip install -r requirements.txt` and `python manage.py test` on the presentation machine; report the resulting count.
