"""Deterministic Vietnamese spoken number, date, and unit normalizer (luat so)."""

import re
from dataclasses import dataclass

from hopro.models import MeasurementUnit

ONES = {
    "không": 0,
    "một": 1,
    "mốt": 1,
    "hai": 2,
    "ba": 3,
    "bốn": 4,
    "tư": 4,
    "năm": 5,
    "lăm": 5,
    "nhăm": 5,
    "sáu": 6,
    "bảy": 7,
    "tám": 8,
    "chín": 9,
}

DEFAULT_UNIT_MAP: dict[str, str] = {
    "bar": "bar",
    "mpa": "MPa",
    "ppm": "ppm",
    "độ c": "°C",
    "°c": "°C",
    "tấn/ngày": "tấn/ngày",
    "tấn trên ngày": "tấn/ngày",
    "kg": "kg",
    "m3": "m3",
    "mét khối": "m3",
}

NUM_WORDS = (
    "không|một|mốt|hai|ba|bốn|tư|năm|lăm|nhăm|sáu|bảy|tám|chín|"
    "mười|linh|lẻ|mươi|trăm|nghìn|ngàn"
)
NUM_PHRASE = rf"(?:(?:{NUM_WORDS})(?:\s+(?:{NUM_WORDS}))*)"

AMBIGUOUS_PATTERN = re.compile(
    r"\b(?:một|hai|ba|bốn|tư|năm|sáu|bảy|tám|chín|mười)\s+"
    r"(?:tỷ|triệu|nghìn|ngàn)\s+"
    r"(?:mốt|một|hai|ba|tư|bốn|lăm|năm|sáu|bảy|tám|chín|rưỡi|mấy)\b"
    r"|\b(?:một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười)\s+(?:trăm|chục)\s+mấy\b",
    re.IGNORECASE,
)

DATE_PATTERN = re.compile(
    rf"\bngày\s+({NUM_PHRASE})\s+tháng\s+({NUM_PHRASE})\b",
    re.IGNORECASE,
)

PERCENT_PATTERN = re.compile(
    rf"\b({NUM_PHRASE})\s+phần\s+trăm\b",
    re.IGNORECASE,
)


def parse_vietnamese_integer(phrase: str) -> int | None:
    """Parse an unambiguous Vietnamese spoken integer phrase (< 1,000,000)."""
    tokens = phrase.strip().lower().split()
    if not tokens:
        return None

    total = 0
    current = 0
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in ("nghìn", "ngàn"):
            scale_val = current if current > 0 else 1
            total += scale_val * 1000
            current = 0
        elif tok == "trăm":
            digit = current if current > 0 else 1
            current = digit * 100
        elif tok == "mười":
            current += 10
        elif tok == "mươi":
            # previous token was tens digit in `current` (e.g., "chín mươi" -> 9 -> 90)
            tens = current % 10
            if tens == 0:
                return None
            current = (current - tens) + tens * 10
        elif tok in ("linh", "lẻ"):
            pass
        elif tok in ONES:
            current += ONES[tok]
        else:
            return None
        i += 1
    return total + current


def _parse_decimal_digits(phrase: str) -> str | None:
    """Parse decimal fractional part spoken after 'phẩy', preserving leading zeros."""
    tokens = phrase.strip().lower().split()
    if not tokens:
        return None
    leading_zeros = 0
    while leading_zeros < len(tokens) and tokens[leading_zeros] == "không":
        leading_zeros += 1
    if leading_zeros == len(tokens):
        return "0" * leading_zeros
    val = parse_vietnamese_integer(" ".join(tokens[leading_zeros:]))
    if val is None:
        return None
    return ("0" * leading_zeros) + str(val)


@dataclass
class NormalizationEdit:
    """Single deterministic replacement or ambiguous preservation produced by luat so."""

    original_word: str
    replacement_word: str
    char_start: int
    char_end: int
    status: str  # changed | uncertain


@dataclass
class NormalizationResult:
    """Outcome of running deterministic luat so across one text segment."""

    normalized_text: str
    edits: list[NormalizationEdit]


def load_active_unit_map() -> dict[str, str]:
    """Build spoken-form -> canonical symbol mapping from MeasurementUnit table."""
    unit_map = dict(DEFAULT_UNIT_MAP)
    for unit in MeasurementUnit.objects.filter(is_active=True):
        unit_map[unit.symbol.lower()] = unit.symbol
        for spoken in unit.spoken_forms or []:
            if spoken:
                unit_map[str(spoken).strip().lower()] = unit.symbol
    return unit_map


def normalize_spoken_numbers(text: str, unit_map: dict[str, str] | None = None) -> NormalizationResult:
    """Apply deterministic luat so normalization while flagging ambiguous shorthand."""
    if not text:
        return NormalizationResult(normalized_text=text, edits=[])

    active_units = unit_map if unit_map is not None else load_active_unit_map()
    edits: list[NormalizationEdit] = []
    protected_spans: list[tuple[int, int]] = []

    # 1. Detect and preserve ambiguous shorthand first
    for match in AMBIGUOUS_PATTERN.finditer(text):
        protected_spans.append((match.start(), match.end()))
        edits.append(
            NormalizationEdit(
                original_word=match.group(0),
                replacement_word="",
                char_start=match.start(),
                char_end=match.end(),
                status="uncertain",
            )
        )

    def _overlaps_protected(start: int, end: int) -> bool:
        return any(not (end <= p_start or start >= p_end) for p_start, p_end in protected_spans)

    replacements: list[tuple[int, int, str, str]] = []

    # 2. Percentages: "chín mươi lăm phần trăm" -> "95%"
    for match in PERCENT_PATTERN.finditer(text):
        if _overlaps_protected(match.start(), match.end()):
            continue
        num = parse_vietnamese_integer(match.group(1))
        if num is not None:
            replacements.append((match.start(), match.end(), match.group(0), f"{num}%"))

    # 3. Dates: "ngày mười lăm tháng ba" -> "ngày 15/3"
    for match in DATE_PATTERN.finditer(text):
        if _overlaps_protected(match.start(), match.end()):
            continue
        day = parse_vietnamese_integer(match.group(1))
        month = parse_vietnamese_integer(match.group(2))
        if day is not None and month is not None and 1 <= day <= 31 and 1 <= month <= 12:
            replacements.append((match.start(), match.end(), match.group(0), f"ngày {day}/{month}"))

    # 4. Decimals (+ optional unit): "mười hai phẩy năm bar" -> "12,5 bar"
    unit_alts = "|".join(re.escape(k) for k in sorted(active_units.keys(), key=len, reverse=True))
    decimal_pattern = re.compile(
        rf"\b({NUM_PHRASE})\s+phẩy\s+({NUM_PHRASE})(?:\s+({unit_alts}))?(?=\s|$|[.,!?;:])",
        re.IGNORECASE,
    )
    for match in decimal_pattern.finditer(text):
        if _overlaps_protected(match.start(), match.end()):
            continue
        int_part = parse_vietnamese_integer(match.group(1))
        dec_part = _parse_decimal_digits(match.group(2))
        if int_part is not None and dec_part is not None:
            unit_raw = match.group(3)
            rendered = f"{int_part},{dec_part}"
            if unit_raw:
                canonical_unit = active_units.get(unit_raw.lower(), unit_raw)
                rendered = f"{rendered} {canonical_unit}"
            replacements.append((match.start(), match.end(), match.group(0), rendered))

    # 5. Integer + explicit measurement unit: "ba trăm năm mươi độ C" -> "350 °C"
    if unit_alts:
        int_unit_pattern = re.compile(
            rf"\b({NUM_PHRASE})\s+({unit_alts})(?=\s|$|[.,!?;:])",
            re.IGNORECASE,
        )
        for match in int_unit_pattern.finditer(text):
            if _overlaps_protected(match.start(), match.end()):
                continue
            # Skip if already covered by decimal or percent or date replacement
            if any(not (match.end() <= r[0] or match.start() >= r[1]) for r in replacements):
                continue
            num = parse_vietnamese_integer(match.group(1))
            if num is not None:
                unit_raw = match.group(2)
                canonical_unit = active_units.get(unit_raw.lower(), unit_raw)
                replacements.append(
                    (match.start(), match.end(), match.group(0), f"{num} {canonical_unit}")
                )

    # Apply non-overlapping replacements from right to left to keep offsets valid
    replacements.sort(key=lambda r: r[0])
    filtered: list[tuple[int, int, str, str]] = []
    for rep in replacements:
        if filtered and rep[0] < filtered[-1][1]:
            continue
        filtered.append(rep)

    result_text = text
    for start, end, orig, new_val in reversed(filtered):
        result_text = result_text[:start] + new_val + result_text[end:]
        edits.append(
            NormalizationEdit(
                original_word=orig,
                replacement_word=new_val,
                char_start=start,
                char_end=end,
                status="changed",
            )
        )

    edits.sort(key=lambda e: e.char_start)
    return NormalizationResult(normalized_text=result_text, edits=edits)
