"""Postal addresses in Pakistan."""

import re

from .recognizer import LIKELY, TextRecognizer

_NUMBERED = (
    "house|h|flat|apartment|apt|plot|shop|office|floor|street|st|lane|road|block|sector|phase"
    "|makan|ghar|gh?ali|dukaa?n|mohalla"
    "|مکان|گھر|فلیٹ|پلاٹ|دکان|دفتر|منزل|گلی|سڑک|بلاک|سیکٹر|فیز|محلہ|کوٹھی"
)
_CITIES = (
    "karachi|lahore|islamabad|rawalpindi|pindi|faisalabad|multan|peshawar|quetta|hyderabad"
    "|gujranwala|sialkot|sargodha|bahawalpur|sukkur|larkana|abbottabad|mardan|gujrat|jhelum"
    "|sahiwal|okara|kasur|sheikhupura|rahim yar khan|dera ghazi khan|mirpur|muzaffarabad|gilgit"
    "|murree|attock|wah cantt|swat|gwadar|chakwal|mansehra|nawabshah"
    "|کراچی|لاہور|اسلام آباد|راولپنڈی|پنڈی|فیصل آباد|ملتان|پشاور|کوئٹہ|حیدرآباد|حیدر آباد"
    "|گوجرانوالہ|سیالکوٹ|سرگودھا|بہاولپور|سکھر|لاڑکانہ|ایبٹ آباد|مردان|گجرات|جہلم|ساہیوال"
    "|اوکاڑہ|قصور|شیخوپورہ|رحیم یار خان|ڈیرہ غازی خان|میرپور|مظفرآباد|گلگت|مری|اٹک|سوات"
    "|گوادر|چکوال|مانسہرہ|نوابشاہ"
)


class AddressRecognizer(TextRecognizer):
    """Joins parts such as "House 5", "Street 2", "F-8/3" and a city that stand close together.

    One part alone isn't an address: "Block 5" or "Lahore" stays visible.
    """

    ENTITY = "ADDRESS"

    _PART = re.compile(
        rf"(?<!\w)(?:(?:{_NUMBERED})\.? ?(?:(?:no|number)\b\.?|نمبر|#)? ?[-:#]? ?"
        rf"\d\w*(?:[-/]\w+)*(?! ?%)"
        rf"|\d+(?:st|nd|rd|th) (?:floor|street|road|lane)"
        rf"|[a-i]-?\d{{1,2}}/\d"
        rf"|(?P<city>{_CITIES}))(?!\w)",
        re.IGNORECASE,
    )
    # The rest of an address without a known city: ", Green Town, Near Park".
    _TAIL = re.compile(r"(?:, ?[A-Z][\w'-]*(?: [A-Z0-9][\w'-]*){0,3}){1,3}")
    _FAR = 60

    def find(self, text: str) -> list[tuple[int, int, float]]:
        found = []
        chain: list[re.Match[str]] = []
        for part in self._PART.finditer(text):
            if chain and not self._joined(text, chain[-1], part):
                found += self._address(text, chain)
                chain = []
            if chain or not part["city"]:
                chain.append(part)
        return found + self._address(text, chain)

    def _joined(self, text: str, last: re.Match[str], part: re.Match[str]) -> bool:
        between = text[last.end() : part.start()]
        return (
            not last["city"]
            and len(between) <= self._FAR
            and not re.search(r"[.!?۔](?:\s|$)|\n\s*\n", between)
        )

    def _address(self, text: str, chain: list[re.Match[str]]) -> list[tuple[int, int, float]]:
        if len(chain) < 2:
            return []
        end = chain[-1].end()
        if not chain[-1]["city"] and (tail := self._TAIL.match(text, end)):
            end = tail.end()
        return [(chain[0].start(), end, LIKELY)]
