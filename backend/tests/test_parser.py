from datetime import date
from decimal import Decimal

from app.services.parser import parse_message, rules_parse

TODAY = date(2026, 12, 5)


def _types(result):
    return [(entry.entry_type, entry.item, entry.amount) for entry in result.entries]


def test_english_sale_and_expense():
    result = rules_parse("sold tomatoes 450, bought stock 200", TODAY)
    assert _types(result) == [
        ("sale", "tomatoes", Decimal("450.00")),
        ("expense", "stock", Decimal("200.00")),
    ]
    assert result.parser == "rules"
    assert result.entries[0].confidence >= Decimal("0.9")


def test_bemba_nagulisha():
    result = rules_parse("nagulisha tomato 450", TODAY)
    assert _types(result) == [("sale", "tomato", Decimal("450.00"))]


def test_nyanja_buy_and_sell():
    result = rules_parse("ndagulitsa cabbage 320, ndagula ufa 120", TODAY)
    assert _types(result) == [
        ("sale", "cabbage", Decimal("320.00")),
        ("expense", "ufa", Decimal("120.00")),
    ]


def test_mixed_without_comma():
    result = rules_parse("nagulisha tomato 450 and bought stock 200", TODAY)
    assert [entry.entry_type for entry in result.entries] == ["sale", "expense"]
    assert result.entries[0].amount == Decimal("450.00")
    assert result.entries[1].amount == Decimal("200.00")


def test_thousands_and_kwacha_word():
    result = rules_parse("sold onions 1,200 kwacha", TODAY)
    assert result.entries[0].amount == Decimal("1200.00")
    assert result.entries[0].item == "onions"


def test_yesterday_word():
    result = rules_parse("sold rape 80 yesterday", TODAY)
    assert result.entries[0].occurred_on == date(2026, 12, 4)


def test_no_amount():
    result = parse_message("hello from the market", TODAY)
    assert result.entries == []


def test_assumed_sale_lower_confidence():
    result = rules_parse("cabbage 90", TODAY)
    assert result.entries[0].entry_type == "sale"
    assert result.entries[0].confidence <= Decimal("0.55")
