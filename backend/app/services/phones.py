import re

from fastapi import HTTPException


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value or "")
    if digits.startswith("260") and len(digits) == 12:
        digits = "0" + digits[3:]
    if len(digits) == 9:
        digits = "0" + digits
    if len(digits) != 10 or not digits.startswith("0"):
        raise HTTPException(status_code=422, detail="Enter a Zambian phone number, for example 0977001001.")
    return digits
