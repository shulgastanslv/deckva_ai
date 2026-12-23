from __future__ import annotations

import base64
import io
import sys
import unittest
from pathlib import Path

from docx import Document
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import documents
import files


def _data_url(mime: str, raw: bytes) -> str:
    return f"data:{mime};base64," + base64.b64encode(raw).decode("ascii")


def _pdf_bytes(text: str) -> bytes:
    safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 40 100 Td ({safe}) Tj ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.1\n")
    offsets = [0]
    for index, body in enumerate(objects, 1):
        offsets.append(len(out))
        out.extend(f"{index} 0 obj\n".encode("ascii"))
        out.extend(body)
        out.extend(b"\nendobj\n")
    xref = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def _docx_bytes() -> bytes:
    document = Document()
    document.add_heading("Запуск курса", level=1)
    document.add_paragraph("Курс стартует в марте.")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Город"
    table.cell(0, 1).text = "Места"
    table.cell(1, 0).text = "Минск"
    table.cell(1, 1).text = "12"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


class DocumentExtractTests(unittest.TestCase):
    def test_pdf_text_becomes_facts(self) -> None:
        raw = _pdf_bytes("Course starts in March")
        extracted = documents.extract("brief.pdf", raw, "application/pdf")
        self.assertEqual(extracted["kind"], "pdf")
        self.assertEqual(extracted["pages"], 1)
        self.assertIn("Course starts in March", extracted["text"])

        digest = files.read_files([
            {"name": "brief.pdf", "dataUrl": _data_url("application/pdf", raw)}
        ])
        self.assertEqual(digest["files"][0]["kind"], "pdf")
        self.assertEqual(digest["files"][0]["pages"], 1)
        self.assertTrue(any("March" in fact for fact in digest["facts"]))
        formats = files.suggest_formats(digest, "сделай дизайн по этому файлу")
        self.assertEqual(formats[0]["format"], "presentation")

    def test_docx_keeps_heading_and_table(self) -> None:
        digest = files.read_files([
            {
                "name": "offer.docx",
                "dataUrl": _data_url(
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    _docx_bytes(),
                ),
            }
        ])
        self.assertEqual(digest["files"][0]["kind"], "docx")
        self.assertIn("Запуск курса", digest["files"][0]["headings"])
        self.assertTrue(any("марте" in fact for fact in digest["facts"]))
        self.assertTrue(any("Минск" in fact for fact in digest["facts"]))

    def test_old_doc_is_rejected(self) -> None:
        with self.assertRaises(HTTPException) as raised:
            documents.extract("old.doc", b"\xd0\xcf\x11\xe0" + b"\x00" * 16, "application/msword")
        self.assertEqual(raised.exception.status_code, 400)
        self.assertIn(".docx", str(raised.exception.detail))

    def test_pdf_without_text_is_rejected(self) -> None:
        raw = _pdf_bytes("")
        with self.assertRaises(HTTPException) as raised:
            documents.extract("scan.pdf", raw, "application/pdf")
        self.assertEqual(raised.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
