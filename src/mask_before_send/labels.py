"""Labels such as [CNIC_1]: writing them, and recognising them in what an AI sends back."""

import regex

# What each kind of find is called in the text the AI sees.
NAMES = {
    "PERSON": "PERSON",
    "PK_CNIC": "CNIC",
    "PK_IBAN": "IBAN",
    "PK_PHONE": "PHONE",
    "PK_ACCOUNT": "ACCOUNT",
    "PK_PASSPORT": "PASSPORT",
    "PK_NTN": "NTN",
    "BIRTH_DATE": "DOB",
    "ADDRESS": "ADDRESS",
    "CARD": "CARD",
    "EMAIL": "EMAIL",
    # Something a person marked that isn't any of the above.
    "OTHER": "DETAIL",
    "LABEL_LOOKALIKE": "TEXT",
}

# AI answers don't always copy a label exactly: [cnic_1], [CNIC 1], \[CNIC\_1\] and Urdu digits
# all turn up.
_NAME = rf"(?P<name>{'|'.join(NAMES.values())})(?:\\?_| ) ?(?P<number>\d{{1,6}})"
# Both brackets escaped or neither, so a backslash that belongs to the text is left alone.
LABEL = regex.compile(rf"\\\[ ?{_NAME} ?\\\]|\[ ?{_NAME} ?\]", regex.IGNORECASE)
_LONGEST = max(map(len, NAMES.values())) + len(r"\[ \_ 123456 \]")


def unfinished_from(text: str) -> int:
    """Where a label that isn't complete yet starts, or the end of the text."""
    match = LABEL.search(text, max(0, len(text) - _LONGEST), partial=True)
    while match and not match.partial:
        match = LABEL.search(text, match.end(), partial=True)
    return match.start() if match else len(text)


def write(kind: str, number: int) -> str:
    return f"[{NAMES[kind]}_{number}]"


def tidy(match) -> str:
    return f"[{match['name'].upper()}_{int(match['number'])}]"
