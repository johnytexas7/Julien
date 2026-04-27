from __future__ import annotations

import pytest

from julien_ia.extractors.csv import CsvExtractor
from julien_ia.extractors.docx import DocxExtractor
from julien_ia.extractors.pdf import PdfExtractor
from julien_ia.extractors.text import TextExtractor
from julien_ia.extractors.xlsx import XlsxExtractor
from julien_ia.models.document import DocumentKind, IngestedDocument


def test_extracts_raw_text():
    document = IngestedDocument(
        source_name="manual_input.txt",
        kind=DocumentKind.RAW_TEXT,
        raw_text="ligne 1\nligne 2",
    )

    extracted = TextExtractor().extract(document)

    assert extracted.text == "ligne 1\nligne 2"
    assert extracted.approximate_lines == 2


def test_extracts_csv(tmp_path):
    source = tmp_path / "table.csv"
    source.write_text("A,B\n1,2\n", encoding="utf-8")
    document = IngestedDocument(
        source_name="table.csv", kind=DocumentKind.CSV, path=source
    )

    extracted = CsvExtractor().extract(document)

    assert "A | B" in extracted.text
    assert extracted.metadata["rows"] == 2
    assert extracted.structured_content["rows"][0] == ["A", "B"]


def test_extracts_csv_cp1252_accents(tmp_path):
    source = tmp_path / "table.csv"
    source.write_bytes("Critère;Échéancier\nPrix;Évaluation financière\n".encode("cp1252"))
    document = IngestedDocument(
        source_name="table.csv", kind=DocumentKind.CSV, path=source
    )

    extracted = CsvExtractor().extract(document)

    assert "Critère | Échéancier" in extracted.text
    assert "Évaluation financière" in extracted.text
    assert extracted.metadata["encoding"] == "cp1252"


def test_extracts_xlsx(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    source = tmp_path / "table.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Criteres"
    ws.append(["Critere", "Points"])
    ws.append(["Prix", 40])
    wb.save(source)
    document = IngestedDocument(
        source_name="table.xlsx", kind=DocumentKind.XLSX, path=source
    )

    extracted = XlsxExtractor().extract(document)

    assert "# Sheet: Criteres" in extracted.text
    assert "Prix | 40" in extracted.text
    assert extracted.structured_content["sheets"]["Criteres"][1] == ["Prix", "40"]


def test_extracts_docx(tmp_path):
    docx = pytest.importorskip("docx")
    source = tmp_path / "ao.docx"
    doc = docx.Document()
    doc.add_paragraph("APPEL D'OFFRES - Test")
    doc.add_paragraph("Exigences obligatoires:")
    doc.save(source)
    document = IngestedDocument(
        source_name="ao.docx", kind=DocumentKind.DOCX, path=source
    )

    extracted = DocxExtractor().extract(document)

    assert "APPEL D'OFFRES - Test" in extracted.text
    assert extracted.metadata["paragraphs"] == 2
    assert extracted.structured_content["paragraphs"][0] == "APPEL D'OFFRES - Test"


def test_extracts_pdf_text(tmp_path):
    source = tmp_path / "ao.pdf"
    _write_minimal_pdf(source, "Appel d'offres électrique")
    document = IngestedDocument(
        source_name="ao.pdf", kind=DocumentKind.PDF, path=source
    )

    extracted = PdfExtractor().extract(document)

    assert "Appel d'offres électrique" in extracted.text
    assert extracted.requires_ocr is False
    assert extracted.metadata["pages"] == 1


def test_blank_pdf_requires_ocr(tmp_path):
    source = tmp_path / "scan.pdf"
    _write_minimal_pdf(source, "")
    document = IngestedDocument(
        source_name="scan.pdf", kind=DocumentKind.PDF, path=source
    )

    extracted = PdfExtractor().extract(document)

    assert extracted.text == ""
    assert extracted.requires_ocr is True
    assert extracted.issues[0].code == "pdf_requires_ocr"


def _write_minimal_pdf(path, text: str) -> None:
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("cp1252")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    content = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(content))
        content.extend(f"{index} 0 obj\n".encode("ascii"))
        content.extend(obj)
        content.extend(b"\nendobj\n")
    xref_offset = len(content)
    content.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    content.extend(b"0000000000 65535 f \n")
    for offset in offsets:
        content.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    content.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    path.write_bytes(bytes(content))
