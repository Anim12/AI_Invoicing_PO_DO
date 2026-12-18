from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def calculate_totals(lines: list[tuple[int, Decimal, str]]) -> tuple[Decimal, Decimal, Decimal]:
    """lines: (quantity, unit_price, tax_code). Money is calculated server-side."""
    subtotal = Decimal("0")
    tax_total = Decimal("0")
    for quantity, unit_price, tax_code in lines:
        line_subtotal = money(Decimal(quantity) * unit_price)
        tax_rate = Decimal("0.18") if tax_code.upper() == "STANDARD" else Decimal("0")
        subtotal += line_subtotal
        tax_total += money(line_subtotal * tax_rate)
    subtotal = money(subtotal)
    tax_total = money(tax_total)
    return subtotal, tax_total, money(subtotal + tax_total)
