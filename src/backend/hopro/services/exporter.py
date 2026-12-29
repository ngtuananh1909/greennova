"""Word (.docx) template validator and .docx/.pdf minutes exporter."""

import io
import shutil
import subprocess  # noqa: S404
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

from django.conf import settings
from django.core.files.storage import default_storage
from rest_framework import status

from hopro.constants import AI_DRAFT_WATERMARK, REQUIRED_TEMPLATE_PLACEHOLDERS
from hopro.exceptions import HoproAPIException


def validate_docx_template(raw_bytes: bytes) -> tuple[bool, dict]:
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
            xml_bytes = zf.read("word/document.xml")
            root = ET.fromstring(xml_bytes)
            full_text = "".join(t.text or "" for t in root.iter())
            # Also collect text from headers/footers if any
            for name in zf.namelist():
                if name.startswith("word/header") or name.startswith("word/footer"):
                    sub_root = ET.fromstring(zf.read(name))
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


def _build_minimal_docx_bytes(lines: list[str]) -> bytes:
    """Build a valid OOXML .docx archive without requiring external tools."""
    try:
        import docx

        doc = docx.Document()
        for line in lines:
            doc.add_paragraph(line)
        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()
    except ImportError:
        pass

    paragraphs_xml = "".join(
        f"<w:p><w:r><w:t xml:space=\"preserve\">{escape(line)}</w:t></w:r></w:p>"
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
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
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


def _build_minimal_pdf_bytes(lines: list[str]) -> bytes:
    """Build a minimal single-page PDF 1.4 document for DEBUG/Test fallback only.

    Note: Uses PDF Type1 Helvetica with Latin-1 encoding (UTF-8 diacritics beyond
    Latin-1 are replaced with '?'); production deployments require LibreOffice (`soffice`).
    """
    safe_lines = []
    for line in lines[:40]:
        ascii_safe = line.encode("latin-1", errors="replace").decode("latin-1")
        escaped = ascii_safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        safe_lines.append(escaped)

    stream_cmds = ["BT", "/F1 11 Tf", "50 760 Td", "14 TL"]
    for idx, text_line in enumerate(safe_lines):
        if idx == 0:
            stream_cmds.append(f"({text_line}) Tj")
        else:
            stream_cmds.append(f"T* ({text_line}) Tj")
    stream_cmds.append("ET")
    stream_data = "\n".join(stream_cmds).encode("latin-1")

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


def _minutes_lines(minutes) -> list[str]:
    """Flatten minutes structured JSON into ordered document lines."""
    content = minutes.content_json or {}
    lines: list[str] = []
    if minutes.has_watermark:
        lines.append(f"[{AI_DRAFT_WATERMARK.upper()}]")
    lines.append(f"BIÊN BẢN CUỘC HỌP: {content.get('title') or minutes.meeting.title}")
    lines.append(f"Thời gian: {content.get('date') or minutes.meeting.scheduled_at.isoformat()}")
    lines.append(f"Chủ trì: {content.get('chair', '')}")
    lines.append(f"Thư ký: {content.get('secretary', '')}")
    participants = content.get("participants") or []
    if participants:
        lines.append("Thành phần tham dự: " + ", ".join(str(p) for p in participants))
    if content.get("summary"):
        lines.append("")
        lines.append("Tóm tắt:")
        lines.append(str(content["summary"]))
    for sec in content.get("sections") or []:
        if isinstance(sec, dict):
            lines.append("")
            lines.append(str(sec.get("heading", "")))
            lines.append(str(sec.get("body", "")))
    conclusions = content.get("conclusions") or []
    lines.append("")
    lines.append("Kết luận cuộc họp:")
    for idx, conc in enumerate(conclusions, start=1):
        if isinstance(conc, dict):
            lines.append(f"{idx}. {conc.get('content', '')}")
    if minutes.status == "signed" and minutes.signed_at:
        lines.append("")
        lines.append(f"Đã ký xác nhận lúc: {minutes.signed_at.isoformat()}")
        lines.append(f"Mã kiểm chứng SHA-256: {minutes.content_sha256}")
    return lines


def render_minutes_docx(minutes) -> bytes:
    """Render MeetingMinutes to .docx bytes, applying active template if present."""
    lines = _minutes_lines(minutes)
    template = minutes.template
    if template and template.placeholders_valid and template.file_key:
        try:
            with default_storage.open(template.file_key, "rb") as fh:
                tpl_bytes = fh.read()
            if tpl_bytes.startswith(b"PK"):
                content = minutes.content_json or {}
                replacements = {
                    "{{title}}": str(content.get("title") or minutes.meeting.title),
                    "{{date}}": str(content.get("date") or minutes.meeting.scheduled_at.isoformat()),
                    "{{chair}}": str(content.get("chair", "")),
                    "{{secretary}}": str(content.get("secretary", "")),
                    "{{participants}}": ", ".join(str(p) for p in (content.get("participants") or [])),
                    "{{conclusions}}": "\n".join(
                        f"- {c.get('content', '')}" for c in (content.get("conclusions") or []) if isinstance(c, dict)
                    ),
                    "{{signature}}": (
                        f"Signed ({minutes.content_sha256[:12]})"
                        if minutes.status == "signed"
                        else AI_DRAFT_WATERMARK
                    ),
                }
                in_buf = io.BytesIO(tpl_bytes)
                out_buf = io.BytesIO()
                with zipfile.ZipFile(in_buf, "r") as zin, zipfile.ZipFile(out_buf, "w", zipfile.ZIP_DEFLATED) as zout:
                    for item in zin.infolist():
                        data = zin.read(item.filename)
                        if item.filename == "word/document.xml":
                            text_xml = data.decode("utf-8", errors="ignore")
                            for key, val in replacements.items():
                                text_xml = text_xml.replace(key, escape(val))
                            data = text_xml.encode("utf-8")
                        zout.writestr(item, data)
                return out_buf.getvalue()
        except OSError:
            pass

    return _build_minimal_docx_bytes(lines)


def render_minutes_pdf(minutes) -> bytes:
    """Render MeetingMinutes to .pdf bytes via LibreOffice headless (DEBUG/Test fallback only)."""
    docx_bytes = render_minutes_docx(minutes)
    soffice = shutil.which("soffice")
    if soffice:
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_path = Path(tmpdir)
                docx_file = tmp_path / "minutes.docx"
                docx_file.write_bytes(docx_bytes)
                subprocess.run(  # noqa: S603
                    [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(tmp_path), str(docx_file)],
                    check=True,
                    capture_output=True,
                    timeout=30,
                )
                pdf_file = tmp_path / "minutes.pdf"
                if pdf_file.exists():
                    return pdf_file.read_bytes()
        except (subprocess.SubprocessError, OSError):
            pass

    if settings.DEBUG or getattr(settings, "HOPRO_TEST_MODE", False):
        return _build_minimal_pdf_bytes(_minutes_lines(minutes))
    raise HoproAPIException(
        code="PDF_EXPORT_UNAVAILABLE",
        message="Dịch vụ xuất PDF (LibreOffice) hiện không khả dụng.",
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
    )
