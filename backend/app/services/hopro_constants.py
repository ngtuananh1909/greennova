"""Domain constants for HopRo: 13 phonetic groups, watermarks, templates, and limits."""

PHONETIC_GROUPS: dict[int, dict[str, object]] = {
    1: {
        "id": 1,
        "name": "uôi, ươi → ui, ưi",
        "standard": ["uôi", "ươi"],
        "merged": ["ui", "ưi"],
        "examples": "chuối → chúi; cười → cừi",
    },
    2: {
        "id": 2,
        "name": "iêu, ươu, iêm, iêp → iu, ưu, im, ip",
        "standard": ["iêu", "ươu", "iêm", "iêp"],
        "merged": ["iu", "ưu", "im", "ip"],
        "examples": "chiêm → chim; hươu → hưu",
    },
    3: {
        "id": 3,
        "name": "âu, ây → au, ay",
        "standard": ["âu", "ây"],
        "merged": ["au", "ay"],
        "examples": "sâu → sau; đây → đay",
    },
    4: {
        "id": 4,
        "name": "ong, oc → ang, ac",
        "standard": ["ong", "oc", "ông", "ôc"],
        "merged": ["ang", "ac"],
        "examples": "trong → trang; học → hạc",
    },
    5: {
        "id": 5,
        "name": "âm, âp, ân, ât, âng, âc → ăm, ăp, ăn, ăt, ăng, ăc",
        "standard": ["âm", "âp", "ân", "ât", "âng", "âc"],
        "merged": ["ăm", "ăp", "ăn", "ăt", "ăng", "ăc"],
        "examples": "lâm → lăm; tập → tặp",
    },
    6: {
        "id": 6,
        "name": "am, ap, om, op → ôm, ôp",
        "standard": ["am", "ap", "om", "op"],
        "merged": ["ôm", "ôp"],
        "examples": "nam → nôm; ngáp → ngốp",
    },
    7: {
        "id": 7,
        "name": "ăn, ăng, ăt, ăc → en, eng, et, ec",
        "standard": ["ăn", "ăng", "ăt", "ăc"],
        "merged": ["en", "eng", "et", "ec"],
        "examples": "ăn → eng; mắc → méc",
    },
    8: {
        "id": 8,
        "name": "ươm, ươp, uôm → ưm, ưp, um",
        "standard": ["ươm", "ươp", "uôm"],
        "merged": ["ưm", "ưp", "um"],
        "examples": "mướp → mứp; buồm → bùm",
    },
    9: {
        "id": 9,
        "name": "thanh ngã → thanh hỏi",
        "standard": ["ngã"],
        "merged": ["hỏi"],
        "examples": "nghĩ → nghỉ",
    },
    10: {
        "id": 10,
        "name": "âm cuối n → ng",
        "standard": ["n"],
        "merged": ["ng"],
        "examples": "muốn → muống",
    },
    11: {
        "id": 11,
        "name": "âm cuối t → c",
        "standard": ["t"],
        "merged": ["c"],
        "examples": "cát → các",
    },
    12: {
        "id": 12,
        "name": "âm đầu v → d",
        "standard": ["v"],
        "merged": ["d"],
        "examples": "vui → dui",
    },
    13: {
        "id": 13,
        "name": "ăm, ăp, em, ep → êm, êp",
        "standard": ["ăm", "ăp", "em", "ep"],
        "merged": ["êm", "êp"],
        "examples": "gặp → gệp; đẹp → đệp; ép → ếp",
    },
}

AI_DRAFT_WATERMARK = "bản gỡ tự động, chưa kiểm tra"

REQUIRED_TEMPLATE_PLACEHOLDERS = (
    "{{title}}",
    "{{date}}",
    "{{chair}}",
    "{{secretary}}",
    "{{participants}}",
    "{{conclusions}}",
    "{{signature}}",
)

MAX_MEETING_DOCUMENT_BYTES = 20 * 1024 * 1024  # 20 MB
ALLOWED_DOCUMENT_EXTENSIONS = frozenset({".docx", ".xlsx", ".pdf"})

LOCKOUT_MAX_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 15

PENDING_WORDS_MAX_PER_MEETING = 10
PENDING_WORDS_TTL_HOURS = 24
