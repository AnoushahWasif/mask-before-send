"""Write the benchmark messages: python bench/make.py

Every detail is made up. Phones, CNICs, IBANs, passports, emails and cards come from ranges that
aren't handed out as far as we know: mobile codes 036, 038 and 039, landlines and CNICs starting
with 0, a bank called ZZZZ, passports starting with ZZ, example.com and the card networks' test
numbers. Account numbers and NTNs have no such range, so they are random digits with no bank named.
"""

import json
import random
import re
from pathlib import Path

HERE = Path(__file__).parent
COPIES = 6
URDU_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

# The test names don't appear in the tuning set.
FIRST = {
    "tune": [
        "Ahmed",
        "Fatima",
        "Bilal",
        "Ayesha",
        "Usman",
        "Zainab",
        "Hamza",
        "Maryam",
        "Imran",
        "Sana",
        "Kashif",
        "Nadia",
    ],
    "test": [
        "Tariq",
        "Rabia",
        "Faisal",
        "Hina",
        "Junaid",
        "Mehwish",
        "Shahid",
        "Bushra",
        "Waqas",
        "Iqra",
        "Noman",
        "Samina",
    ],
}
LAST = {
    "tune": ["Khan", "Malik", "Qureshi", "Butt", "Hussain", "Raza", "Siddiqui", "Awan"],
    "test": ["Chaudhry", "Sheikh", "Mirza", "Abbasi", "Baloch", "Durrani", "Farooqi", "Gillani"],
}
FIRST_UR = {
    "tune": [
        "احمد",
        "فاطمہ",
        "بلال",
        "عائشہ",
        "عثمان",
        "زینب",
        "حمزہ",
        "مریم",
        "عمران",
        "ثنا",
        "کاشف",
        "نادیہ",
    ],
    "test": [
        "طارق",
        "رابعہ",
        "فیصل",
        "حنا",
        "جنید",
        "مہوش",
        "شاہد",
        "بشریٰ",
        "وقاص",
        "اقرا",
        "نعمان",
        "ثمینہ",
    ],
}
LAST_UR = {
    "tune": ["خان", "ملک", "قریشی", "بٹ", "حسین", "رضا", "صدیقی", "اعوان"],
    "test": ["چوہدری", "شیخ", "مرزا", "عباسی", "بلوچ", "درانی", "فاروقی", "گیلانی"],
}
PLACES = {
    "tune": ["Gulberg III, Lahore", "F-8/3, Islamabad", "Saddar, Rawalpindi"],
    "test": ["Clifton Block 5, Karachi", "G-11/2, Islamabad", "Cantt, Multan"],
}
PLACES_UR = {
    "tune": ["گلبرگ، لاہور", "ایف ایٹ، اسلام آباد", "صدر، راولپنڈی"],
    "test": ["کلفٹن، کراچی", "جی الیون، اسلام آباد", "کینٹ، ملتان"],
}
CARDS = ["4242424242424242", "5555555555554444", "4000056655665556", "5105105105105100"]
MONTHS = "January February March April May June July August September October November December"


class Details:
    def __init__(self, rng: random.Random, split: str, language: str):
        self.rng, self.split, self.language = rng, split, language

    def digits(self, count: int) -> str:
        return "".join(self.rng.choices("0123456789", k=count))

    def make(self, kind: str) -> str:
        value = getattr(self, kind)()
        if self.language == "ur" and kind not in ("email", "iban") and self.rng.random() < 0.5:
            value = value.translate(URDU_DIGITS)
        return value

    def first(self) -> str:
        if self.language == "ur":
            return self.rng.choice(FIRST_UR[self.split])
        name = self.rng.choice(FIRST[self.split])
        return name.lower() if self.language == "roman" and self.rng.random() < 0.5 else name

    def person(self) -> str:
        first = self.first()
        last = self.rng.choice((LAST_UR if self.language == "ur" else LAST)[self.split])
        return f"{first} {last.lower() if first.islower() else last}"

    def cnic(self) -> str:
        area, serial, last = "0" + self.digits(4), self.digits(7), self.digits(1)
        gap = self.rng.choice(["-", "-", "-", "", " "])
        return f"{area}{gap}{serial}{gap}{last}"

    def phone(self) -> str:
        if self.rng.random() < 0.15:
            return f"042{self.rng.choice(['-', ' '])}0{self.digits(7)}"
        code, rest = self.rng.choice(["36", "38", "39"]) + self.digits(1), self.digits(7)
        gap = self.rng.choice(["", "-", " "])
        return self.rng.choice(["0", "0", "+92", "+92 ", "0092"]) + f"{code}{gap}{rest}"

    def iban(self) -> str:
        account = self.digits(16)
        check = 98 - int("".join(str(int(c, 36)) for c in f"ZZZZ{account}PK00")) % 97
        value = f"PK{check:02}ZZZZ{account}"
        if self.rng.random() < 0.4:
            value = " ".join(re.findall("....", value))
        return value

    def account(self) -> str:
        return self.rng.choice(
            [
                self.digits(14),
                self.digits(11),
                f"{self.digits(4)}-{self.digits(4)}-{self.digits(6)}-{self.digits(2)}-1",
            ]
        )

    def passport(self) -> str:
        return "ZZ" + self.digits(7)

    def ntn(self) -> str:
        return f"{self.digits(7)}-{self.digits(1)}"

    def dob(self) -> str:
        day, month, year = (
            self.rng.randint(1, 28),
            self.rng.randint(1, 12),
            self.rng.randint(1950, 2008),
        )
        shapes = [f"{day:02}-{month:02}-{year}", f"{day}/{month}/{year}"]
        if self.language != "ur":
            shapes.append(f"{day} {MONTHS.split()[month - 1]} {year}")
        return self.rng.choice(shapes)

    def card(self) -> str:
        number = self.rng.choice(CARDS)
        return self.rng.choice([number, " ".join(re.findall("....", number))])

    def email(self) -> str:
        first = self.rng.choice(FIRST[self.split]).lower()
        last = self.rng.choice(LAST[self.split]).lower()
        return f"{first}{self.rng.choice(['.', '_', ''])}{last}@example.com"

    def address(self) -> str:
        house, street = self.rng.randint(1, 400), self.rng.randint(1, 60)
        if self.language == "ur":
            return f"مکان نمبر {house}، گلی نمبر {street}، {self.rng.choice(PLACES_UR[self.split])}"
        place = self.rng.choice(PLACES[self.split])
        text = self.rng.choice(
            [f"House {house}, Street {street}, {place}", f"H# {house}, St {street}, {place}"]
        )
        return text.lower() if self.language == "roman" and self.rng.random() < 0.5 else text


def fill(template: str, details: Details) -> dict:
    text, spans, chosen, position = "", [], {}, 0
    for slot in re.finditer(r"\{([a-z]+)(\d?)\}", template):
        text += template[position : slot.start()]
        value = details.make(slot[1])
        while value in chosen.values():
            value = details.make(slot[1])
        chosen[slot[0]] = value
        kind = "person" if slot[1] == "first" else slot[1]
        spans.append([len(text), len(text) + len(value), kind])
        text += value
        position = slot.end()
    return {"text": text + template[position:], "spans": spans}


def build(split: str) -> list[dict]:
    rows = []
    for language in ("en", "roman", "ur"):
        lines = (HERE / f"templates/{split}.{language}.txt").read_text("utf-8").splitlines()
        for number, line in enumerate(lines, 1):
            for copy in range(COPIES if "{" in line else 1):
                name = f"{split}-{language}-{number}-{copy + 1}"
                filled = fill(
                    line.replace("\\n", "\n"), Details(random.Random(name), split, language)
                )
                rows.append({"id": name, "language": language, **filled})
    return rows


def write(split: str) -> str:
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in build(split))


if __name__ == "__main__":
    for split in ("tune", "test"):
        (HERE / f"data/{split}.jsonl").write_text(write(split), "utf-8", newline="\n")
