# Refactoring Log: Member C (Service and Presentation Layer)

**Scope owned by Member C (Muhammad Hanzala Usman):** the services that hold the business rules of a sale, and the pages the storekeeper uses.
**Rule followed:** each refactoring traces to a finding of Phases 1–3, keeps the business rules of `02-legacy-system-documentation.md §2.4`, and is covered by tests.

"Before" is the unmodified legacy Java code in `legacy-pos/`. "After" is the Django code in `reengineered/`. All three refactorings are in commit `58a00a7`.

| # | Refactoring (catalogue name) | Smell removed | Legacy classes |
|---|---|---|---|
| C1 | **Move Method: presentation out of the business classes** (MVC + Observer) | Layer violation: business classes build Swing table models and call the GUI | 5 Manager classes, `Transaction` |
| C2 | **Extract Class: one checkout service** | Checkout rules spread over a dialog, an entity and a manager; no all-or-nothing | `ConfirmPaymentDialog`, `Transaction`, `TransactionManager`, `CheckoutPanel` |
| C3 | **Replace Conditional with Polymorphism** (Strategy) | Discount codes and the `-1` value hard-coded in one nested condition | `DiscountManager`, `Discount` |

---

## C1: Move presentation out of the business classes

| | |
|---|---|
| **Smell** | Layer violation. A business class creates Swing table models and tells the screen to redraw from inside a business method. |
| **Found in** | `ProductManager.java:132-153, 174-234`; `TransactionManager.java:106-148, 201-204`; `Transaction.java:88-120`; `CategoryManager`, `MemberManager`, `DiscountManager` (`getTableModel()`) |
| **Traces to** | S-05, S-12, L-12, defect P2 |
| **Evidence** | 12 `javax.swing` imports and 27 lines with `javax.swing` or `fireTable…` in the 6 business classes (grep); jdeps: 6 business classes need the GUI toolkit (`06-reverse-engineering.md` §3.2) |
| **Why it matters** | The business code cannot run without a window. A stock deduction crashes when the low-stock table was never opened (P2). |

### Before (legacy)

```java
// ProductManager.java:132 - a stock rule that updates two screen tables and can crash (P2)
public void deductQuantity(String id, int quantity) {
    Product product = productMap.get(id);
    ...
    if (index > -1 && tableModel != null)
        tableModel.fireTableCellUpdated(index, 3);
    index = understockProductList.indexOf(product);
    if (index > -1 && understockTableModel != null)
        understockTableModel.fireTableCellUpdated(index, 3);
    else if (index == -1 && product.isUnderstock()){
        understockProductList.add(product);
        int rowIndex = understockProductList.size() - 1;
        understockTableModel.fireTableRowsInserted(rowIndex, rowIndex);   // null if the table was never opened
    }
    store();
}
```

### After

A view only reads the request, calls a service and renders a template (`reengineered/pos/views.py`):

```python
@login_required
def categories(request):
    return _run_form(request,
                     lambda: add_category(request.POST.get("code", ""), request.POST.get("name", "")),
                     "core/form.html",
                     {"title": "Categories", "fields": ("code", "name"), "rows": CategoryRepository().all()})
```

The low-stock alert is an observer of the "sale completed" signal, not a call from the stock code to a screen (`reengineered/sales/signals.py`):

```python
sale_completed = Signal()

@receiver(sale_completed)
def find_newly_understock(sender, *, products, **kwargs):
    """Observer: return currently understock sold items for the receipt alert."""
    return [product for product in products if product.is_understock]
```

| Measure | Legacy | Reengineered |
|---|---|---|
| Business classes that import the GUI toolkit | 6 | 0 (no service or repository imports a template or view) |
| Lines with `javax.swing` / `fireTable…` in business classes | 27 | 0 |
| Table models built inside business classes | 7 | 0 |

**Behaviour preserved (tests):** `test_after_sale_understock_alert_observes_product_stock` (BR-15: sold products now at or below the threshold are listed), `test_understock_includes_quantity_equal_to_threshold` (BR-05). Screenshot: `screenshots/member-c/ui-03b-receipt-low-stock-alert.png`.

---

## C2: Extract one checkout service

| | |
|---|---|
| **Smell** | Duplicated business rule and feature envy. The redemption limit is computed in three classes, and two versions compare points with dollars. Completing a sale writes three files one after the other with nothing that keeps them together. |
| **Found in** | `ConfirmPaymentDialog.java:158-161, 183-184`; `Transaction.java:206-207`; `TransactionManager.java:150-208` |
| **Traces to** | S-04, S-11, L-11, L-13; weaknesses of the recovered algorithm in `06-reverse-engineering.md` §3.3.2 |
| **Why it matters** | The three versions give different limits. If a step fails half-way, points are already changed but the sale is not stored. The loyalty rates are constants read by GUI classes. |

### Before (legacy)

```java
// TransactionManager.java:160 - dollars with dollars
if (debitPointDollarValue > subtotalAfterDiscount) {
    debitPoint = (int) (subtotalAfterDiscount / POINT_TO_DOLLAR);

// Transaction.java:206 - points with dollars
double total = getSubtotalAfterDiscount();
if (redeemPoint > total) redeemPoint = (int) total;

// ConfirmPaymentDialog.java:158 - the same limit again, in the GUI
int maxPoint = (int) (transaction.getSubtotalAfterDiscount() / TransactionManager.POINT_TO_DOLLAR);

// TransactionManager.java:173-207 - three separate file rewrites, no rollback
memberManager.debitLoyaltyPoint(memberId, debitPoint);     // rewrites Members.dat
memberManager.creditLoyaltyPoint(memberId, creditPoint);   // rewrites Members.dat
productManager.deductQuantity(p.getId(), i.getQuantity()); // rewrites Products.dat
store();                                                   // rewrites Transactions.dat
```

### After

One method owns the whole use case, inside one database transaction (`reengineered/sales/services.py`):

```python
class CheckoutService:
    def complete(self, items, member_id=None, payment="0", redeem_points=0, on=None):
        ...
        with transaction.atomic():                       # all of it or none of it
            ...
            subtotal = sum((Money(products[code].price).times(qty) for code, qty in merged.items()), Money.ZERO)
            discount = best_discount(member, on)                         # C3
            discount_amount = subtotal.percent_of(percent).amount        # Money, refactoring A3
            total = subtotal.amount - discount_amount
            policy = loyalty_policy()                                    # one shared policy
            cap = min(member.loyalty_points, int(total / policy.redemption_value)) if member else 0
            if redeem_points > cap:
                raise ValidationError("Loyalty Point is not enough")
            if payment + policy.redemption_value * redeem_points < total:
                raise ValidationError("Insufficient Amount")
            earned = int(subtotal.amount / policy.dollars_per_point) if member else 0
            if member:
                member.redeem(redeem_points)                             # refactoring A1
                member.record_purchase(earned)
                member.save()
            self.sales.add(sale, lines)                                  # repository, refactoring B1
            ...
        sale_completed.send(sender=CheckoutService, sale=sale, products=list(products.values()))
```

The rates live in one object read from the settings (`reengineered/sales/loyalty.py`, Singleton):

```python
@dataclass(frozen=True)
class LoyaltyPolicy:
    redemption_value: Decimal = Decimal("5.00")      # 1 point = $5   (BR-12)
    dollars_per_point: Decimal = Decimal("10.00")    # $10 = 1 point  (BR-13)
```

(The two `int(...)` lines are shortened here; the code rounds down with `ROUND_FLOOR`.)

**Behaviour preserved (tests in `sales/tests/test_checkout_service.py`):**

| Case | Legacy result | New result | Test |
|---|---|---|---|
| Member `F42563743156` buys 2 × CLO/1 and 3 × MUG/1 | subtotal $73.65, 10 % discount, 7 points earned | $73.65, $7.37, total $66.28, 7 points | `test_subtotal_discount_payment_earned_and_stock_are_orchestrated` |
| Payment + redemption below the total | "Insufficient Amount" | same message | `test_payment_plus_redemption_must_cover_total_and_points_are_capped` |
| Quantity above stock (cumulative) | "Exceeded inventory quantity." | same message | `test_stock_limit_is_checked_before_sale`, `test_repeated_scans_merge_into_one_sale_line_and_check_cumulative_stock` |
| New member earns points | `-1` replaced by the earned points | 0 → earned, `has_purchased = True` | `test_new_member_earns_points_and_redeems_balance` |

Screenshots: `screenshots/member-c/ui-02-checkout.png`, `ui-03-receipt.png` (the sample sale: $73.65 / $7.37 / $66.28 / 7 points).

---

## C3: Replace the discount condition with rule classes

| | |
|---|---|
| **Smell** | Magic strings and a nested conditional. Two discount codes and the `-1` loyalty value are written into one lambda. The date is read from the system clock inside the entity, so the result cannot be tested for a fixed day. |
| **Found in** | `DiscountManager.java:57-75`; `Discount.java:56-66` |
| **Traces to** | S-06, BR-07, BR-08, BR-09, risk R-11 |

### Before (legacy)

```java
// DiscountManager.java:57
public Discount getMaxDiscount(Customer customer) {
    Optional<Discount> discountOptional = discountList.stream()
            .filter(d -> {
                if (!d.isDiscountAvailable()) return false;          // reads new Date() inside
                if (!d.isMemberOnly()) return true;
                if (customer instanceof Member) {
                    int loyaltyPoint = ((Member) customer).getLoyaltyPoint();
                    String code = d.getCode().toUpperCase();
                    if (code.equals("MEMBER_FIRST") && loyaltyPoint != -1) return false;
                    if (code.equals("MEMBER_SUBSEQ") && loyaltyPoint == -1) return false;
                    return true;
                }
                return false;
            }).max(Comparator.comparing(Discount::getPercent));
    return discountOptional.isPresent() ? discountOptional.get() : null;
}
```

### After

Each kind of eligibility is one small class; the date is passed in (`reengineered/discounts/rules.py`):

```python
class DiscountRule:
    def eligible(self, discount, member, on: date) -> bool:
        if discount.start_date and (on < discount.start_date or
                (discount.period_days is not None and (on - discount.start_date).days > discount.period_days)):
            return False
        return self.customer_eligible(discount, member)

class AllCustomersRule(DiscountRule):
    def customer_eligible(self, discount, member) -> bool:
        return discount.applies_to == discount.AppliesTo.ALL

class FirstPurchaseRule(MemberOnlyRule):
    def customer_eligible(self, discount, member) -> bool:
        return super().customer_eligible(discount, member) and discount.code == "MEMBER_FIRST" and member.is_first_purchase

class SubsequentPurchaseRule(MemberOnlyRule):
    def customer_eligible(self, discount, member) -> bool:
        return super().customer_eligible(discount, member) and discount.code == "MEMBER_SUBSEQ" and not member.is_first_purchase
```

The service keeps only rule BR-08, "the highest eligible percent wins" (`reengineered/discounts/services.py`):

```python
RULES = (AllCustomersRule(), FirstPurchaseRule(), SubsequentPurchaseRule())

def best_discount(member, on, repository=None):
    choices = [d for d in (repository or DiscountRepository()).all()
               if any(rule.eligible(d, member, on) for rule in RULES)]
    return max(choices, key=lambda d: d.percent, default=None)
```

**Behaviour preserved (tests):**

| Case | Legacy result (probe P7) | New result | Test |
|---|---|---|---|
| New member | `MEMBER_FIRST` (20 %) | same | `test_first_purchase_gets_member_first_discount` |
| Existing member | `MEMBER_SUBSEQ` (10 %) | same | `test_member_subsequent_rule_excludes_first_purchase_only_offer` |
| Public customer | no member discount | same | `test_public_customer_does_not_get_member_discount` |
| Several eligible discounts | highest percent | same | `test_best_discount_selects_highest_eligible_percentage` |
| `PRESIDENT_BDAY` (start 2014-02-01, 7 days) | active until 2014-02-08 | active on 2014-02-08 | `test_discount_period_includes_last_day` |

Because the date is a parameter, the last-day case runs with a fixed date. In the legacy code it depended on the day the program was started (risk R-11).

---

## Traceability

| Finding | Refactoring | Verified by |
|---|---|---|
| S-05 layer violation, P2 | C1 | 6 → 0 business classes with GUI code; observer test |
| S-04, S-11 redemption rule in three places | C2 | one `CheckoutService`, one `LoyaltyPolicy`; checkout tests |
| No all-or-nothing sale (`06` §3.3.2) | C2 | `transaction.atomic()` in `CheckoutService.complete` |
| S-06 hard-coded discount codes, R-11 clock | C3 | rule classes; date passed in; discount tests |
