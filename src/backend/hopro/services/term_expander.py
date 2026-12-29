"""Join-time in-memory personalized terminology expansion (BR-013, FR-015)."""

from hopro.models import TerminologyEntry, VoiceProfileGroup

# Deterministic phonetic substitution pairs per Quảng Ngãi merger group (1..13).
# Applied strictly in-memory at meeting join time when user's group p >= 0.6.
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


def _apply_group_rules(reading: str, active_groups: set[int]) -> list[str]:
    """Generate in-memory phonetic variants of a base reading for p >= 0.6 groups."""
    variants: list[str] = []
    for gid in sorted(active_groups):
        for std_form, merged_form in GROUP_EXPANSION_RULES.get(gid, []):
            if std_form in reading:
                variant = reading.replace(std_form, merged_form)
                if variant != reading and variant not in variants:
                    variants.append(variant)
    return variants


class TermExpanderService:
    """In-memory per-speaker terminology expansion without mutating thuat_ngu."""

    THRESHOLD = 0.6

    @classmethod
    def expand_for_speaker(cls, meeting, user) -> list[dict]:
        """Compute merged + dialect-expanded readings for one participant's track."""
        active_groups = set(
            VoiceProfileGroup.objects.filter(
                user=user,
                probability__gte=cls.THRESHOLD,
            ).values_list("group_id", flat=True)
        )

        combined: dict[str, dict] = {}
        for entry in TerminologyEntry.objects.filter(deleted_at__isnull=True):
            base_readings = list(
                dict.fromkeys(
                    [r for r in (entry.vi_readings + entry.en_readings + entry.learned_readings) if r]
                )
            )
            combined[entry.canonical_text.lower()] = {
                "canonical_text": entry.canonical_text,
                "category": entry.category,
                "base_readings": base_readings,
            }

        for override in meeting.term_overrides.all():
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

        expanded_list: list[dict] = []
        for item in combined.values():
            base = item["base_readings"]
            variants: list[str] = []
            if active_groups:
                for reading in base:
                    for v in _apply_group_rules(reading, active_groups):
                        if v not in base and v not in variants:
                            variants.append(v)
            expanded_list.append(
                {
                    "canonical_text": item["canonical_text"],
                    "category": item["category"],
                    "readings": base,
                    "expanded_readings": base + variants,
                }
            )
        return expanded_list
