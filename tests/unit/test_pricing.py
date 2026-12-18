from decimal import Decimal
from app.services.pricing_service import calculate_totals


def test_standard_tax_calculation():
    subtotal, tax, grand = calculate_totals([(2, Decimal("100.00"), "STANDARD")])
    assert subtotal == Decimal("200.00")
    assert tax == Decimal("36.00")
    assert grand == Decimal("236.00")
