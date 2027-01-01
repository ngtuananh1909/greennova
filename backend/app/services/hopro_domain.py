"""HopRo domain services: enrollment prompts, doc extraction, luat so, cross-check & export."""

import io
import json
import re
import shutil
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

from fastapi import status
from redis.asyncio import Redis

try:
    import docx
except ImportError:  # pragma: no cover - optional runtime fallback
    docx = None  # type: ignore[assignment]

try:
    import openpyxl
except ImportError:  # pragma: no cover
    openpyxl = None  # type: ignore[assignment]

try:
    from pypdf import PdfReader
except ImportError:  # pragma: no cover
    PdfReader = None  # type: ignore[assignment,misc]

from app.core.exceptions import HoproAPIException
from app.models.hopro import (
    MeasurementUnit,
    MeetingMinutes,
    MeetingTermOverride,
    TermCategory,
    TerminologyEntry,
)
from app.services.hopro_constants import (
    AI_DRAFT_WATERMARK,
    ALLOWED_DOCUMENT_EXTENSIONS,
    MAX_MEETING_DOCUMENT_BYTES,
    REQUIRED_TEMPLATE_PLACEHOLDERS,
)

FIXTURE_PATH = Path(__file__).resolve().parent.parent / "fixtures" / "enrollment_sentences.json"

ACRONYM_PATTERN = re.compile(r"\b[A-Z0-9]{2,12}(?:[-/][A-Z0-9]{1,8})?\b")
LATIN_CAP_PATTERN = re.compile(r"\b[A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})*\b")
STOP_ACRONYMS = frozenset({"PDF", "DOCX", "XLSX", "BSR", "STT", "VND", "USD", "UTC"})
MAX_DECOMPRESSED_XML_BYTES = 50 * 1024 * 1024

GROUP_EXPANSION_RULES: dict[int, list[tuple[str, str]]] = {
    1: [("uôi", "ui"), ("ươi", "ưi"), ("uối", "úi"), ("ười", "ừi")],
    2: [("iêu", "iu"), ("ươu", "ưu"), ("iêm", "im"), ("iêp", "ip")],
    3: [("âu", "au"), ("ây", "ay")],
    4: [("ong", "ang"), ("oc", "ac"), ("ọc", "ạc"), ("ông", "ang")],
    5: [("âm", "ăm"), ("âp", "ăp"), ("ân", "ăn"), ("ât", "ăt"), ("âng", "ăng"), ("âc", "ăc")],
    6: [("am", "ôm"), ("ap", "ôp"), ("om", "ôm"), ("op", "ôp")],
    7: [("ăn", "en"), ("ăng", "eng"), ("ăt", "et"), ("ăc", "ec")],
    8: [("ươm", "ưm"), ("ươp", "ưp"), ("uôm", "um")],
    9: [("ã", "ả"), ("ẽ", "ẻ"), ("ĩ", "ỉ"), ("õ", "ỏ"), ("ũ", "ủ"), ("ỹ", "ỷ")],
    10: [("ôn", "ông"), ("ơn", "ơng"), ("ân", "âng"), ("un", "ung")],
    11: [("át", "ác"), ("ớt", "ớc"), ("ứt", "ức"), ("ướt", "ước")],
    12: [("v", "d")],
    13: [("ép", "ếp"), ("ep", "êp"), ("ém", "ếm"), ("em", "êm"), ("ắp", "ệp"), ("ăm", "êm")],
}


def meeting_ws_channel(meeting_id: str) -> str:
    """Return Redis Pub/Sub channel name for live transcript broadcasts."""
    return f"hopro:meeting:{meeting_id}"


async def broadcast_meeting_event(
    redis: Redis,
    meeting_id: str,
    event_type: str,
    payload: dict[str, Any],
) -> None:
    """Publish a HopRo live event to Redis Pub/Sub for WebSocket listeners."""
    message = json.dumps({"type": event_type, "payload": payload}, ensure_ascii=False)
    await redis.publish(meeting_ws_channel(meeting_id), message)


@lru_cache(maxsize=1)
def load_enrollment_sentences() -> list[dict[str, Any]]:
    """Load and cache the 39 static enrollment prompt sentences."""
    with FIXTURE_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def get_sentence_by_id(sentence_id: int) -> dict[str, Any] | None:
    """Return enrollment sentence dict by integer ID (1..39)."""
    for row in load_enrollment_sentences():
        if row["id"] == sentence_id:
            return row
    return None


def public_sentence_payload(sentence: dict[str, Any], index: int, total: int) -> dict[str, Any]:
    """Serialize sentence prompt without exposing target words or group IDs."""
    return {
        "sentence_id": sentence["id"],
        "code": sentence["code"],
        "text": sentence["text"],
        "round": sentence["round"],
        "index": index,
        "total": total,
    }


def round2_sentences_for_groups(group_ids: list[int]) -> list[int]:
    """Return Round 2 sentence IDs (2 per group) for groups showing >= 1 merger."""
    sentences = load_enrollment_sentences()
    selected: list[int] = []
    for gid in sorted(set(group_ids)):
        for row in sentences:
            if row["round"] == 2 and row.get("group_id") == gid:
                selected.append(row["id"])
    return selected[:26]


def _apply_group_rules(reading: str, active_groups: set[int]) -> list[str]:
    variants: list[str] = []
    for gid in sorted(active_groups):
        for std_form, merged_form in GROUP_EXPANSION_RULES.get(gid, []):
            if std_form in reading:
                variant = reading.replace(std_form, merged_form)
                if variant != reading and variant not in variants:
                    variants.append(variant)
    return variants


def expand_terms_for_speaker(
    *,
    active_groups: set[int],
    global_entries: list[TerminologyEntry],
    meeting_overrides: list[MeetingTermOverride],
) -> list[dict[str, Any]]:
    """Compute in-memory per-speaker expanded readings without mutating `hopro_thuat_ngu`."""
    combined: dict[str, dict[str, Any]] = {}
    for entry in global_entries:
        base_readings = list(
            dict.fromkeys(
                [
                    r
                    for r in (
                        list(entry.vi_readings or [])
                        + list(entry.en_readings or [])
                        + list(entry.learned_readings or [])
                    )
                    if r
                ]
            )
        )
        combined[entry.canonical_text.lower()] = {
            "canonical_text": entry.canonical_text,
            "category": entry.category,
            "base_readings": base_readings,
        }

    for override in meeting_overrides:
        key = override.canonical_text.lower()
        existing = combined.get(key)
        override_readings = [r for r in (override.readings or []) if r]
        if existing:
            existing["base_readings"] = list(
                dict.fromkeys(existing["base_readings"] + override_readings)
            )
        else:
            combined[key] = {
                "canonical_text": override.canonical_text,
                "category": override.category,
                "base_readings": override_readings,
            }

    expanded_list: list[dict[str, Any]] = []
    for item in combined.values():
        base = item["base_readings"]
        variants: list[str] = []
        if active_groups:
            for reading in base:
                for variant in _apply_group_rules(reading, active_groups):
                    if variant not in base and variant not in variants:
                        variants.append(variant)
        expanded_list.append(
            {
                "canonical_text": item["canonical_text"],
                "category": item["category"],
                "readings": base,
                "expanded_readings": base + variants,
            }
        )
    return expanded_list


def _verify_zip_decompressed_cap(
    raw_bytes: bytes, max_bytes: int = MAX_DECOMPRESSED_XML_BYTES
) -> None:
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        total_declared = 0
        for info in zf.infolist():
            total_declared += info.file_size
            if info.file_size > max_bytes or total_declared > max_bytes:
                raise HoproAPIException(
                    code="INVALID_FILE_TYPE_OR_SIZE",
                    message="Tệp giải nén vượt quá giới hạn dung lượng cho phép.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )


def validate_meeting_document(
    filename: str, content_type: str | None, raw_bytes: bytes
) -> tuple[str, str, bytes]:
    """Validate extension, <=20MB size limit, and magic bytes."""
    ext = Path(filename or "").suffix.lower()
    size_bytes = len(raw_bytes)

    if (
        ext not in ALLOWED_DOCUMENT_EXTENSIONS
        or size_bytes <= 0
        or size_bytes > MAX_MEETING_DOCUMENT_BYTES
    ):
        raise HoproAPIException(
            code="INVALID_FILE_TYPE_OR_SIZE",
            message=(
                "Tài liệu phải có định dạng .docx, .xlsx hoặc .pdf và dung lượng tối đa 20 MB."
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"extension": ext, "size_bytes": size_bytes},
        )
    if ext in {".docx", ".xlsx"} and not raw_bytes.startswith(b"PK"):
        raise HoproAPIException(
            code="INVALID_FILE_TYPE_OR_SIZE",
            message="Tệp Office không hợp lệ hoặc bị hỏng.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if ext == ".pdf" and not raw_bytes.startswith(b"%PDF"):
        raise HoproAPIException(
            code="INVALID_FILE_TYPE_OR_SIZE",
            message="Tệp PDF không hợp lệ hoặc bị hỏng.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    mime_type = content_type or {
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".pdf": "application/pdf",
    }[ext]
    return ext, mime_type, raw_bytes


def _extract_docx_text(raw_bytes: bytes) -> str:
    if docx is None:
        return ""
    _verify_zip_decompressed_cap(raw_bytes)
    doc = docx.Document(io.BytesIO(raw_bytes))
    parts = [p.text for p in doc.paragraphs if p.text]
    for table in doc.tables:
        for row in table.rows:
            parts.extend(cell.text for cell in row.cells if cell.text)
    return "\n".join(parts)


def _extract_xlsx_text(raw_bytes: bytes) -> str:
    if openpyxl is None:
        return ""
    _verify_zip_decompressed_cap(raw_bytes)
    wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
    lines: list[str] = []
    for sheet in wb.worksheets:
        for row in sheet.iter_rows(values_only=True):
            vals = [str(v) for v in row if v is not None]
            if vals:
                lines.append(" ".join(vals))
    return "\n".join(lines)


def _extract_pdf_text(raw_bytes: bytes) -> str:
    if PdfReader is None:
        return raw_bytes.decode("utf-8", errors="ignore")
    reader = PdfReader(io.BytesIO(raw_bytes))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_text_from_document(ext: str, raw_bytes: bytes) -> str:
    """Extract plain text from .docx, .xlsx, or .pdf bytes safely."""
    extractors = {
        ".docx": _extract_docx_text,
        ".xlsx": _extract_xlsx_text,
        ".pdf": _extract_pdf_text,
    }
    extractor = extractors.get(ext)
    if extractor is None:
        return ""
    try:
        return extractor(raw_bytes)
    except Exception:
        return raw_bytes.decode("utf-8", errors="ignore") if ext == ".pdf" else ""


def extract_terms_from_text(
    text: str, global_entries: list[TerminologyEntry]
) -> list[dict[str, Any]]:
    """Extract technical acronyms and match global dictionary terms."""
    global_map = {e.canonical_text.lower(): e for e in global_entries}
    extracted: dict[str, dict[str, Any]] = {}
    lower_text = text.lower()

    for key, entry in global_map.items():
        if key in lower_text:
            readings = list(
                dict.fromkeys(
                    list(entry.vi_readings or [])
                    + list(entry.en_readings or [])
                    + list(entry.learned_readings or [])
                )
            )
            extracted[key] = {
                "canonical_text": entry.canonical_text,
                "category": entry.category,
                "readings": readings,
                "source": "global",
            }

    for match in ACRONYM_PATTERN.findall(text):
        if match in STOP_ACRONYMS or match.isdigit():
            continue
        key = match.lower()
        if key not in extracted:
            extracted[key] = {
                "canonical_text": match,
                "category": TermCategory.LETTER_ACRONYM.value,
                "readings": [],
                "source": "extracted",
            }

    for match in LATIN_CAP_PATTERN.findall(text):
        key = match.lower()
        if key in global_map and key not in extracted:
            entry = global_map[key]
            extracted[key] = {
                "canonical_text": entry.canonical_text,
                "category": entry.category,
                "readings": list(
                    dict.fromkeys(list(entry.vi_readings or []) + list(entry.en_readings or []))
                ),
                "source": "global",
            }

    return list(extracted.values())[:50]


# ---------------------------------------------------------------------------
# Deterministic Luat So Normalizer & Cross-Checker
# ---------------------------------------------------------------------------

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
    rf"\bngày\s+({NUM_PHRASE})\s+tháng\s+({NUM_PHRASE})\b", re.IGNORECASE
)
PERCENT_PATTERN = re.compile(rf"\b({NUM_PHRASE})\s+phần\s+trăm\b", re.IGNORECASE)
VALUE_TOKEN_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?(?:%|\s*(?:bar|MPa|ppm|°C|kg|m3|tấn/ngày))?(?=\s|$|[.,!?;:])"
    r"|\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b",
    re.IGNORECASE,
)


@dataclass
class NormalizationEdit:
    original_word: str
    replacement_word: str
    char_start: int
    char_end: int
    status: str


@dataclass
class NormalizationResult:
    normalized_text: str
    edits: list[NormalizationEdit]


def build_unit_map(units: list[MeasurementUnit]) -> dict[str, str]:
    unit_map = dict(DEFAULT_UNIT_MAP)
    for unit in units:
        if not unit.is_active:
            continue
        unit_map[unit.symbol.lower()] = unit.symbol
        for spoken in unit.spoken_forms or []:
            if spoken:
                unit_map[str(spoken).strip().lower()] = unit.symbol
    return unit_map


def parse_vietnamese_integer(phrase: str) -> int | None:
    tokens = phrase.strip().lower().split()
    if not tokens:
        return None
    total = 0
    current = 0
    for tok in tokens:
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
    return total + current


def _parse_decimal_digits(phrase: str) -> str | None:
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


def _collect_unit_replacements(
    text: str,
    active_units: dict[str, str],
    protected_spans: list[tuple[int, int]],
    replacements: list[tuple[int, int, str, str]],
) -> None:
    def _overlaps(start: int, end: int) -> bool:
        return any(not (end <= p_s or start >= p_e) for p_s, p_e in protected_spans)

    unit_alts = "|".join(re.escape(k) for k in sorted(active_units.keys(), key=len, reverse=True))
    decimal_pattern = re.compile(
        rf"\b({NUM_PHRASE})\s+phẩy\s+({NUM_PHRASE})(?:\s+({unit_alts}))?(?=\s|$|[.,!?;:])",
        re.IGNORECASE,
    )
    for match in decimal_pattern.finditer(text):
        if _overlaps(match.start(), match.end()):
            continue
        int_part = parse_vietnamese_integer(match.group(1))
        dec_part = _parse_decimal_digits(match.group(2))
        if int_part is not None and dec_part is not None:
            unit_raw = match.group(3)
            rendered = f"{int_part},{dec_part}"
            if unit_raw:
                rendered = f"{rendered} {active_units.get(unit_raw.lower(), unit_raw)}"
            replacements.append((match.start(), match.end(), match.group(0), rendered))

    if not unit_alts:
        return
    int_unit_pattern = re.compile(
        rf"\b({NUM_PHRASE})\s+({unit_alts})(?=\s|$|[.,!?;:])", re.IGNORECASE
    )
    for match in int_unit_pattern.finditer(text):
        if _overlaps(match.start(), match.end()):
            continue
        if any(not (match.end() <= r[0] or match.start() >= r[1]) for r in replacements):
            continue
        num = parse_vietnamese_integer(match.group(1))
        if num is not None:
            unit_raw = match.group(2)
            canonical_unit = active_units.get(unit_raw.lower(), unit_raw)
            replacements.append(
                (match.start(), match.end(), match.group(0), f"{num} {canonical_unit}")
            )


def normalize_spoken_numbers(
    text: str, unit_map: dict[str, str] | None = None
) -> NormalizationResult:
    """Apply deterministic luat so normalization while flagging ambiguous shorthand."""
    if not text:
        return NormalizationResult(normalized_text=text, edits=[])

    active_units = unit_map if unit_map is not None else dict(DEFAULT_UNIT_MAP)
    edits: list[NormalizationEdit] = []
    protected_spans: list[tuple[int, int]] = []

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

    def _overlaps(start: int, end: int) -> bool:
        return any(not (end <= p_s or start >= p_e) for p_s, p_e in protected_spans)

    replacements: list[tuple[int, int, str, str]] = []
    for match in PERCENT_PATTERN.finditer(text):
        if not _overlaps(match.start(), match.end()):
            num = parse_vietnamese_integer(match.group(1))
            if num is not None:
                replacements.append((match.start(), match.end(), match.group(0), f"{num}%"))

    for match in DATE_PATTERN.finditer(text):
        if not _overlaps(match.start(), match.end()):
            day = parse_vietnamese_integer(match.group(1))
            month = parse_vietnamese_integer(match.group(2))
            if day is not None and month is not None and 1 <= day <= 31 and 1 <= month <= 12:
                replacements.append(
                    (match.start(), match.end(), match.group(0), f"ngày {day}/{month}")
                )

    _collect_unit_replacements(text, active_units, protected_spans, replacements)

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


def cross_check_minutes(
    content_json: dict[str, Any], transcript_texts: list[str]
) -> list[dict[str, Any]]:
    """Flag numeric/date tokens in draft minutes absent from normalized transcript."""
    joined = "\n".join(transcript_texts or [])
    transcript_tokens = {m.group(0).strip().lower() for m in VALUE_TOKEN_RE.finditer(joined)}

    items: list[tuple[str, str]] = []
    if content_json.get("summary"):
        items.append(("summary", str(content_json["summary"])))
    for idx, sec in enumerate(content_json.get("sections") or []):
        body = sec.get("body", "") if isinstance(sec, dict) else str(sec)
        items.append((f"sections[{idx}]", str(body)))
    for idx, conc in enumerate(content_json.get("conclusions") or []):
        text = conc.get("content", "") if isinstance(conc, dict) else str(conc)
        items.append((f"conclusions[{idx}]", str(text)))

    mismatches: list[dict[str, Any]] = []
    for field_name, text in items:
        for m in VALUE_TOKEN_RE.finditer(text or ""):
            tok = m.group(0).strip()
            if tok.lower() not in transcript_tokens:
                mismatches.append(
                    {
                        "field": field_name,
                        "found_text": tok,
                        "transcript_values": sorted(transcript_tokens)[:10],
                        "severity": "lech",
                        "label": "Khác với lời nói",
                    }
                )
    return mismatches


# ---------------------------------------------------------------------------
# Template validation & .docx / .pdf export
# ---------------------------------------------------------------------------


def validate_docx_template(raw_bytes: bytes) -> tuple[bool, dict[str, Any]]:
    """Inspect .docx archive integrity and verify all required placeholders."""
    if not raw_bytes or not raw_bytes.startswith(b"PK"):
        return False, {
            "corrupt": True,
            "missing_placeholders": list(REQUIRED_TEMPLATE_PLACEHOLDERS),
            "found_placeholders": [],
        }
    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            if "word/document.xml" not in zf.namelist():
                return False, {
                    "corrupt": True,
                    "missing_placeholders": list(REQUIRED_TEMPLATE_PLACEHOLDERS),
                    "found_placeholders": [],
                }
            root = ET.fromstring(zf.read("word/document.xml"))  # noqa: S314 - zip bomb checked above
            full_text = "".join(t.text or "" for t in root.iter())
            for name in zf.namelist():
                if name.startswith(("word/header", "word/footer")):
                    sub_root = ET.fromstring(zf.read(name))  # noqa: S314 - zip bomb checked above
                    full_text += " " + "".join(t.text or "" for t in sub_root.iter())
    except (zipfile.BadZipFile, ET.ParseError):
        return False, {
            "corrupt": True,
            "missing_placeholders": list(REQUIRED_TEMPLATE_PLACEHOLDERS),
            "found_placeholders": [],
        }

    found = [ph for ph in REQUIRED_TEMPLATE_PLACEHOLDERS if ph in full_text]
    missing = [ph for ph in REQUIRED_TEMPLATE_PLACEHOLDERS if ph not in full_text]
    return len(missing) == 0, {
        "corrupt": False,
        "missing_placeholders": missing,
        "found_placeholders": found,
    }


def _minutes_lines(minutes: MeetingMinutes, meeting_title: str, scheduled_iso: str) -> list[str]:
    content = minutes.content_json or {}
    lines: list[str] = []
    if minutes.has_watermark:
        lines.append(f"[{AI_DRAFT_WATERMARK.upper()}]")
    lines.append(f"BIÊN BẢN CUỘC HỌP: {content.get('title') or meeting_title}")
    lines.append(f"Thời gian: {content.get('date') or scheduled_iso}")
    lines.append(f"Chủ trì: {content.get('chair', '')}")
    lines.append(f"Thư ký: {content.get('secretary', '')}")
    participants = content.get("participants") or []
    if participants:
        lines.append("Thành phần tham dự: " + ", ".join(str(p) for p in participants))
    if content.get("summary"):
        lines.extend(["", "Tóm tắt:", str(content["summary"])])
    for sec in content.get("sections") or []:
        if isinstance(sec, dict):
            lines.extend(["", str(sec.get("heading", "")), str(sec.get("body", ""))])
    lines.extend(["", "Kết luận cuộc họp:"])
    for idx, conc in enumerate(content.get("conclusions") or [], start=1):
        if isinstance(conc, dict):
            lines.append(f"{idx}. {conc.get('content', '')}")
    if minutes.status == "signed" and minutes.signed_at:
        lines.extend(
            [
                "",
                f"Đã ký xác nhận lúc: {minutes.signed_at.isoformat()}",
                f"Mã kiểm chứng SHA-256: {minutes.content_sha256}",
            ]
        )
    return lines


def render_minutes_docx(minutes: MeetingMinutes, meeting_title: str, scheduled_iso: str) -> bytes:
    """Render MeetingMinutes to `.docx` bytes."""
    lines = _minutes_lines(minutes, meeting_title, scheduled_iso)
    if docx is not None:
        doc = docx.Document()
        for line in lines:
            doc.add_paragraph(line)
        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()

    paragraphs_xml = "".join(
        f'<w:p><w:r><w:t xml:space="preserve">{escape(line)}</w:t></w:r></w:p>'
        for line in lines
    )
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{paragraphs_xml}<w:sectPr/></w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.'
        'wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("word/document.xml", document_xml)
    return buf.getvalue()


def render_minutes_pdf(
    minutes: MeetingMinutes,
    meeting_title: str,
    scheduled_iso: str,
    *,
    allow_fallback: bool = True,
) -> bytes:
    """Render MeetingMinutes to `.pdf` via LibreOffice headless or minimal PDF fallback."""
    docx_bytes = render_minutes_docx(minutes, meeting_title, scheduled_iso)
    soffice = shutil.which("soffice")
    if soffice:
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_path = Path(tmpdir)
                docx_file = tmp_path / "minutes.docx"
                docx_file.write_bytes(docx_bytes)
                subprocess.run(  # noqa: S603
                    [
                        soffice,
                        "--headless",
                        "--convert-to",
                        "pdf",
                        "--outdir",
                        str(tmp_path),
                        str(docx_file),
                    ],
                    check=True,
                    capture_output=True,
                    timeout=30,
                )
                pdf_file = tmp_path / "minutes.pdf"
                if pdf_file.exists():
                    return pdf_file.read_bytes()
        except (subprocess.SubprocessError, OSError):
            pass

    if not allow_fallback:
        raise HoproAPIException(
            code="PDF_EXPORT_UNAVAILABLE",
            message="Dịch vụ xuất PDF (LibreOffice) hiện không khả dụng.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    lines = _minutes_lines(minutes, meeting_title, scheduled_iso)
    safe_lines = [
        line.encode("latin-1", errors="replace")
        .decode("latin-1")
        .replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
        for line in lines[:40]
    ]
    cmds = ["BT", "/F1 11 Tf", "50 760 Td", "14 TL"]
    for idx, text_line in enumerate(safe_lines):
        cmds.append(f"({text_line}) Tj" if idx == 0 else f"T* ({text_line}) Tj")
    cmds.append("ET")
    stream_data = "\n".join(cmds).encode("latin-1")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        (
            f"4 0 obj << /Length {len(stream_data)} >>\nstream\n".encode("ascii")
            + stream_data
            + b"\nendstream\nendobj\n"
        ),
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(output))
        output.extend(obj)
    xref_pos = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        output.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    output.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return bytes(output)
