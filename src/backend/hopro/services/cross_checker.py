"""Automated cross-checker comparing draft minutes against normalized transcript."""

import re

VALUE_TOKEN_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?(?:%|\s*(?:bar|MPa|ppm|°C|kg|m3|tấn/ngày))?(?=\s|$|[.,!?;:])"
    r"|\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b",
    re.IGNORECASE,
)


def _extract_value_tokens(text: str) -> list[str]:
    """Extract normalized numeric, percentage, unit, and date tokens."""
    return [m.group(0).strip() for m in VALUE_TOKEN_RE.finditer(text or "")]


def _collect_minutes_texts(content_json: dict) -> list[tuple[str, str]]:
    """Collect (section_field, text) pairs from structured minutes JSON."""
    items: list[tuple[str, str]] = []
    if content_json.get("summary"):
        items.append(("summary", str(content_json["summary"])))
    for idx, sec in enumerate(content_json.get("sections") or []):
        body = sec.get("body", "") if isinstance(sec, dict) else str(sec)
        items.append((f"sections[{idx}]", str(body)))
    for idx, conc in enumerate(content_json.get("conclusions") or []):
        text = conc.get("content", "") if isinstance(conc, dict) else str(conc)
        items.append((f"conclusions[{idx}]", str(text)))
    return items


def cross_check_minutes(content_json: dict, transcript_texts: list[str]) -> list[dict]:
    """Flag numeric/date values in draft minutes absent from normalized transcript."""
    joined_transcript = "\n".join(transcript_texts or [])
    transcript_tokens = {tok.lower() for tok in _extract_value_tokens(joined_transcript)}

    mismatches: list[dict] = []
    for field_name, text in _collect_minutes_texts(content_json):
        for token in _extract_value_tokens(text):
            if token.lower() not in transcript_tokens:
                mismatches.append(
                    {
                        "field": field_name,
                        "found_text": token,
                        "transcript_values": sorted(transcript_tokens)[:10],
                        "severity": "lech",
                        "label": "Khác với lời nói",
                    }
                )
    return mismatches
