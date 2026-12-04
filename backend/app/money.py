from decimal import Decimal, ROUND_HALF_UP

TWOPLACES = Decimal("0.01")
SIXPLACES = Decimal("0.000001")


def q2(value: Decimal | int | str | float) -> Decimal:
    return Decimal(str(value)).quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def money_str(value: Decimal | int | str | float | None) -> str:
    if value is None:
        return "0.00"
    return f"{q2(value):.2f}"


def format_kwacha(value: Decimal | int | str | float | None) -> str:
    amount = q2(0 if value is None else value)
    sign = "-" if amount < 0 else ""
    return f"K{sign}{abs(amount):,.2f}"


def parse_amount(raw: str) -> Decimal | None:
    text = raw.strip().lower().replace("k", "").replace("zmw", "").replace("kwacha", "").strip()
    text = text.replace(" ", "")
    if not text:
        return None
    if "," in text and "." not in text and text.count(",") == 1 and len(text.split(",")[1]) == 3:
        text = text.replace(",", "")
    elif "," in text and "." in text:
        text = text.replace(",", "")
    else:
        text = text.replace(",", ".")
    try:
        amount = q2(text)
    except Exception:
        return None
    if amount <= 0 or amount > Decimal("1000000"):
        return None
    return amount
