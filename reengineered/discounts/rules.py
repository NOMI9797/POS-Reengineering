from datetime import date


class DiscountRule:
    def eligible(self, discount, member, on: date) -> bool:
        if discount.start_date and (on < discount.start_date or
                (discount.period_days is not None and (on - discount.start_date).days > discount.period_days)):
            return False
        return self.customer_eligible(discount, member)

    def customer_eligible(self, discount, member) -> bool:
        return True


class AllCustomersRule(DiscountRule):
    def customer_eligible(self, discount, member) -> bool:
        return discount.applies_to == discount.AppliesTo.ALL


class MemberOnlyRule(DiscountRule):
    def customer_eligible(self, discount, member) -> bool:
        return discount.applies_to == discount.AppliesTo.MEMBER and member is not None


class FirstPurchaseRule(MemberOnlyRule):
    def customer_eligible(self, discount, member) -> bool:
        return super().customer_eligible(discount, member) and discount.code == "MEMBER_FIRST" and member.is_first_purchase


class SubsequentPurchaseRule(MemberOnlyRule):
    def customer_eligible(self, discount, member) -> bool:
        return super().customer_eligible(discount, member) and discount.code == "MEMBER_SUBSEQ" and not member.is_first_purchase
