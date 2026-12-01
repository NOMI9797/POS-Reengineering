from django.dispatch import Signal, receiver

sale_completed = Signal()


@receiver(sale_completed)
def find_newly_understock(sender, *, products, **kwargs):
    """Observer: return currently understock sold items for the receipt alert."""
    return [product for product in products if product.is_understock]
