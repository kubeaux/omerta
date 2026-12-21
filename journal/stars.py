from decimal import Decimal


def stars(value):
    """3.5 -> '★★★½'. Renvoie '' sans note."""
    if value is None or value == "":
        return ""
    value = Decimal(value)
    full = int(value)
    return "★" * full + ("½" if value - full >= Decimal("0.5") else "")
