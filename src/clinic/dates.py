"""Parse a spoken date of birth into a date.

Callers say dates in several ways ("பன்னிரண்டு மார்ச் ஆயிரத்து தொள்ளாயிரத்து
ஐம்பத்தி எட்டு", "12 March 1958", "12-3-1958", "1958-03-12"). The model is asked
for YYYY-MM-DD, but this parser is the safety net so a reasonable spelling still
verifies instead of failing the caller.

Numeric dates are read **day-first** (the Indian convention) when the day and
month are both 12 or below and therefore ambiguous.
"""

from __future__ import annotations

import re
from datetime import date

_MONTHS: dict[str, int] = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
    # Tamil-transliterated Gregorian months, as commonly spoken.
    "ஜனவரி": 1,
    "பிப்ரவரி": 2,
    "மார்ச்": 3,
    "ஏப்ரல்": 4,
    "மே": 5,
    "ஜூன்": 6,
    "ஜூலை": 7,
    "ஆகஸ்ட்": 8,
    "செப்டம்பர்": 9,
    "அக்டோபர்": 10,
    "நவம்பர்": 11,
    "டிசம்பர்": 12,
}

_EARLIEST = date(1900, 1, 1)


def parse_spoken_date(raw: str, *, today: date | None = None) -> date:
    """Parse a spoken date of birth.

    Raises ``ValueError`` when the value cannot be read as a plausible date.
    """
    today = today or date.today()
    text = (raw or "").strip()
    if not text:
        raise ValueError("empty date")

    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        parsed = _parse_tokens(text)

    if not (_EARLIEST <= parsed <= today):
        raise ValueError("date out of range")
    return parsed


def _parse_tokens(text: str) -> date:
    tokens = [token for token in re.split(r"[\s\-/.,]+", text) if token]
    if len(tokens) != 3:
        raise ValueError(f"expected day, month and year: {text!r}")

    month: int | None = None
    numbers: list[int] = []
    for token in tokens:
        key = token.casefold()
        if key in _MONTHS:
            month = _MONTHS[key]
        else:
            numbers.append(_to_int(token))

    if month is None and numbers and numbers[0] >= 1000:
        # Year first: YYYY MM DD
        year, month, day = numbers
        return date(_year(year), month, day)

    if month is not None:
        if len(numbers) != 2:
            raise ValueError(f"expected a day and a year: {text!r}")
        day, year = numbers
        if day > year:  # put the year second
            day, year = year, day
        return date(_year(year), month, day)

    if len(numbers) != 3:
        raise ValueError(f"expected day, month and year: {text!r}")
    year_index = next(
        (i for i, value in enumerate(numbers) if value > 31), len(numbers) - 1
    )
    year = numbers.pop(year_index)
    first, second = numbers
    if first > 12 >= second:
        day, month = first, second
    elif second > 12 >= first:
        day, month = second, first
    else:
        day, month = first, second  # day-first when ambiguous (India)
    return date(_year(year), month, day)


def _to_int(token: str) -> int:
    digits = re.sub(r"\D", "", token)
    if not digits:
        raise ValueError(f"not a number: {token!r}")
    return int(digits)


def _year(value: int) -> int:
    if value >= 100:
        return value
    return 1900 + value if value >= 30 else 2000 + value
