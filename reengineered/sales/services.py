from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_FLOOR

from django.core.exceptions import ValidationError
from django.db import transaction

from core.money import Money
from discounts.services import best_discount
from inventory.repositories import ProductRepository
from members.repositories import MemberRepository
from sales.loyalty import loyalty_policy
from sales.models import Sale, SaleLine
from sales.repositories import SaleRepository
from sales.signals import sale_completed


class CheckoutService:
    def __init__(self, products=None, members=None, sales=None):
        self.products = products or ProductRepository()
        self.members = members or MemberRepository()
        self.sales = sales or SaleRepository()

    def complete(self, items, member_id=None, payment="0", redeem_points=0, on=None):
        on = on or date.today()
        try:
            payment = Decimal(str(payment))
        except InvalidOperation as exc:
            raise ValidationError("Payment must be a valid amount") from exc
        if not payment.is_finite():
            raise ValidationError("Payment must be a valid amount")
        if payment < 0 or payment.as_tuple().exponent < -2:
            raise ValidationError("Payment must be non-negative with at most 2 decimals")
        if not isinstance(redeem_points, int) or redeem_points < 0:
            raise ValidationError("Loyalty Point is not enough")

        with transaction.atomic():
            member = self.members.get(member_id) if member_id else None
            if member_id and member is None:
                raise ValidationError("Member not found")
            merged = {}
            entries = items.items() if hasattr(items, "items") else items
            for code, quantity in entries:
                if not isinstance(quantity, int) or quantity < 1 or quantity > 9999:
                    raise ValidationError("Quantity must be between 1 and 9999")
                merged[code] = merged.get(code, 0) + quantity
                if merged[code] > 9999:
                    raise ValidationError("Quantity must be between 1 and 9999")
                product = self.products.get(code)
                if product is None:
                    raise ValidationError(f"Product '{code}' was not found. Check the product code.")
                if merged[code] > product.quantity:
                    raise ValidationError("Exceeded inventory quantity.")
            products = {code: self.products.get(code) for code in merged}
            subtotal = sum((Money(products[code].price).times(qty) for code, qty in merged.items()), Money.ZERO)
            discount = best_discount(member, on)
            percent = Decimal(str(discount.percent)) if discount else Decimal("0")
            discount_amount = subtotal.percent_of(percent).amount
            total = subtotal.amount - discount_amount
            policy = loyalty_policy()
            cap = min(member.loyalty_points, int((total / policy.redemption_value).to_integral_value(rounding=ROUND_FLOOR))) if member else 0
            if redeem_points > cap:
                raise ValidationError("Loyalty Point is not enough")
            if payment + policy.redemption_value * redeem_points < total:
                raise ValidationError("Insufficient Amount")
            earned = int((subtotal.amount / policy.dollars_per_point).to_integral_value(rounding=ROUND_FLOOR)) if member else 0
            if member:
                member.redeem(redeem_points)
                member.record_purchase(earned)
                member.save()
            lines = [SaleLine(product=products[code], quantity=qty, unit_price=products[code].price)
                     for code, qty in merged.items()]
            sale = Sale(id=self.sales.next_id(), date=on, member=member, discount=discount,
                        discount_percent=percent, discount_amount=discount_amount,
                        points_redeemed=redeem_points, points_earned=earned, amount_paid=payment)
            self.sales.add(sale, lines)
            for code, qty in merged.items():
                product = products[code]
                product.quantity -= qty
                self.products.save(product)
        responses = sale_completed.send(sender=CheckoutService, sale=sale, products=list(products.values()))
        alerts = next((response for _, response in responses if response is not None), [])
        return {"sale": sale, "subtotal": subtotal.amount, "discount": discount,
                "discount_amount": discount_amount, "total": total, "change": payment + policy.redemption_value * redeem_points - total,
                "earned": earned, "redeem_cap": cap, "understock": alerts}
