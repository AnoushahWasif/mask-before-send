import time

import pytest
from conftest import mask_with_rules as mask

from mask_before_send.general import BirthDateRecognizer
from mask_before_send.pakistan import AccountRecognizer, PassportRecognizer, TaxNumberRecognizer


@pytest.mark.parametrize(
    ("text", "masked"),
    [
        ("sent to A/C 0000-0000-000000-00-0 via IBFT", "sent to A/C [ACCOUNT_1] via IBFT"),
        ("acc no 00001234567890", "acc no [ACCOUNT_1]"),
        ("Account number: 01234567", "Account number: [ACCOUNT_1]"),
        ("ac# 1234567890123456", "ac# [ACCOUNT_1]"),
        ("mera account number yeh hai 0123456789", "mera account number yeh hai [ACCOUNT_1]"),
        ("اکاؤنٹ نمبر ۰۱۲۳۴۵۶۷۸۹۰۱", "اکاؤنٹ نمبر [ACCOUNT_1]"),
        ("Passport AB0000000", "Passport [PASSPORT_1]"),
        ("passport no. ab 0000000", "passport no. [PASSPORT_1]"),
        ("پاسپورٹ نمبر AB0000000", "پاسپورٹ نمبر [PASSPORT_1]"),
        ("NTN 0000000-0", "NTN [NTN_1]"),
        ("NTN: 0000000", "NTN: [NTN_1]"),
        ("STRN 00-00-0000-000-00", "STRN [NTN_1]"),
        ("DOB 01-01-1990", "DOB [DOB_1]"),
        ("D.O.B: 1/1/90", "D.O.B: [DOB_1]"),
        ("date of birth 1990-01-01", "date of birth [DOB_1]"),
        ("I was born on 1st January 1990", "I was born on [DOB_1]"),
        ("born January 1, 1990", "born [DOB_1]"),
        ("tareekh e paidaish 01.01.1990", "tareekh e paidaish [DOB_1]"),
        ("تاریخ پیدائش ۱ جنوری ۱۹۹۰", "تاریخ پیدائش [DOB_1]"),
    ],
)
def test_number_after_its_word(text, masked):
    assert mask(text).text == masked


@pytest.mark.parametrize(
    "text",
    [
        "account opened 30-12-2026",
        "account opened 2026-12-30",
        "account credited with Rs 12,500,000.00",
        "account 2026",
        "TID 123456789012",
        "flight AB0000000",
        "ref 0000000-0",
        "due 01-01-2027",
        "the accountant paid 12345678",
        "my account is old, and in 2019 the ref was 12345678",
    ],
)
def test_ordinary_numbers_stay(text):
    assert mask(text).text == text


def test_a_surer_find_gives_its_name():
    assert mask("account? call 0300-0000000").text == "account? call [PHONE_1]"


@pytest.mark.parametrize("piece", ["1", "account ", "a/c 1-", "01-01-", "AB000", " "])
@pytest.mark.parametrize(
    "recognizer",
    [AccountRecognizer(), PassportRecognizer(), TaxNumberRecognizer(), BirthDateRecognizer()],
)
def test_long_hostile_text_is_quick(recognizer, piece):
    text = piece * (200_000 // len(piece))
    started = time.perf_counter()
    recognizer.analyze(text, recognizer.supported_entities)
    assert time.perf_counter() - started < 5
