from datetime import date
from discounts.repositories import DiscountRepository
from inventory.repositories import CategoryRepository, ProductRepository
from members.repositories import MemberRepository
from sales.repositories import SaleRepository


def report_data(start=None, end=None):
    sales = SaleRepository()
    first, last = sales.first_and_last_dates()
    start = start or first
    end = end or last
    transactions = sales.between(start, end) if start and end else []
    return {"categories": CategoryRepository().all(), "products": ProductRepository().all(),
            "members": MemberRepository().all(), "discounts": DiscountRepository().all(),
            "transactions": transactions, "start": start, "end": end}
