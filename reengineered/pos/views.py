from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render

from discounts.repositories import DiscountRepository
from discounts.services import add_discount
from inventory.repositories import CategoryRepository, ProductRepository
from inventory.services import add_category, add_product, generate_purchase_order, understock_products
from members.repositories import MemberRepository
from members.services import add_member
from reports.services import report_data
from sales.services import CheckoutService


def _message(exc):
    """Show the text of a validation error, not its list form ("['...']")."""
    return "; ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)


def _run_form(request, operation, template, context=None):
    if request.method == "POST":
        try:
            result = operation()
            messages.success(request, "Saved successfully")
            return redirect(request.path)
        except (ValidationError, ValueError, InvalidOperation) as exc:
            messages.error(request, _message(exc))
    return render(request, template, context or {})


@login_required
def home(request):
    return redirect("checkout")


@login_required
def categories(request):
    return _run_form(request, lambda: add_category(request.POST.get("code", ""), request.POST.get("name", "")),
                     "core/form.html", {"title": "Categories", "fields": ("code", "name"), "rows": CategoryRepository().all()})


@login_required
def members(request):
    return _run_form(request, lambda: add_member(request.POST.get("member_id", ""), request.POST.get("name", "")),
                     "core/form.html", {"title": "Members", "fields": ("member_id", "name"), "rows": MemberRepository().all()})


@login_required
def products(request):
    return _run_form(request, lambda: add_product(request.POST.get("category", ""), request.POST.get("name", ""),
                     request.POST.get("description", ""), request.POST.get("price", "0"), int(request.POST.get("barcode", "0")),
                     int(request.POST.get("quantity", "0")), int(request.POST.get("threshold", "0")), int(request.POST.get("order_quantity", "0"))),
                     "core/form.html", {"title": "Products", "fields": ("category", "name", "description", "price", "barcode", "quantity", "threshold", "order_quantity"),
                     "rows": ProductRepository().all()})


@login_required
def understock(request):
    if request.method == "POST":
        try:
            generate_purchase_order(request.POST.getlist("product"))
            messages.success(request, "Purchase order received; stock updated.")
        except ValidationError as exc:
            messages.error(request, _message(exc))
        return redirect("understock")
    return render(request, "core/understock.html", {"products": understock_products()})


@login_required
def discounts(request):
    def create():
        start = request.POST.get("start_date") or None
        period = request.POST.get("period_days") or None
        if period is not None:
            try:
                number = Decimal(period)
            except InvalidOperation:
                number = None  # BR-16: invalid period means ALWAYS
            if number is not None:
                if number != number.to_integral_value():
                    raise ValidationError("Period must be a whole number")
                period = int(number)
            else:
                period = None
        percent = request.POST.get("percent", "0")
        try:
            Decimal(percent)
        except InvalidOperation:
            percent = "0"  # BR-16: invalid percent is treated as zero
        add_discount(request.POST.get("code", ""), request.POST.get("description", ""),
                     date.fromisoformat(start) if start else None, period,
                     percent, request.POST.get("applies_to", "ALL"))
    return _run_form(request, create, "core/form.html", {"title": "Discounts", "fields": ("code", "description", "start_date", "period_days", "percent", "applies_to"), "rows": DiscountRepository().all()})


@login_required
def checkout(request):
    if request.method == "POST":
        try:
            items = []
            for line_number, line in enumerate(request.POST.get("items", "").splitlines(), start=1):
                line = line.strip()
                if not line:
                    continue
                parts = line.split(",")
                if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
                    raise ValidationError(
                        f"Item on line {line_number} is incomplete. Use PRODUCT-CODE,quantity (for example, CLO/1,2).")
                code, quantity_text = (part.strip() for part in parts)
                try:
                    quantity = int(quantity_text)
                except ValueError as exc:
                    raise ValidationError(f"Quantity on line {line_number} must be a whole number.") from exc
                items.append((code, quantity))
            if not items:
                raise ValidationError("Enter at least one product as PRODUCT-CODE,quantity.")
            try:
                redeem_points = int(request.POST.get("redeem_points", "0"))
            except ValueError as exc:
                raise ValidationError("Points to redeem must be a whole number.") from exc
            result = CheckoutService().complete(items, request.POST.get("member_id") or None,
                            request.POST.get("payment", "0"), redeem_points)
            request.session["receipt"] = {"sale_id": result["sale"].pk, "subtotal": str(result["subtotal"]),
                 "discount_amount": str(result["discount_amount"]), "total": str(result["total"]),
                 "change": str(result["change"]), "earned": result["earned"],
                 "understock": [p.code for p in result["understock"]]}
            return redirect("receipt", sale_id=result["sale"].pk)
        except (ValidationError, ValueError, InvalidOperation) as exc:
            messages.error(request, _message(exc))
    return render(request, "core/checkout.html")


@login_required
def receipt(request, sale_id):
    receipt_data = request.session.pop("receipt", None)
    if not receipt_data or receipt_data["sale_id"] != sale_id:
        return redirect("checkout")
    return render(request, "core/receipt.html", {"receipt": receipt_data})


@login_required
def reports(request):
    def parse(key):
        value = request.GET.get(key)
        return date.fromisoformat(value) if value else None
    return render(request, "core/reports.html", report_data(parse("start"), parse("end")))
