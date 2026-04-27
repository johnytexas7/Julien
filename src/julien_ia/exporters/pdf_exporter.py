"""PDF export, optional through reportlab."""

from __future__ import annotations

from pathlib import Path

from julien_ia.core.exceptions import ExportError
from julien_ia.exporters.txt_exporter import TxtExporter
from julien_ia.models.analysis import JulienAnalysis


class PdfExporter:
    def export(self, analysis: JulienAnalysis, output_path: Path) -> Path:
        try:
            from reportlab.lib.pagesizes import LETTER
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            from reportlab.pdfgen import canvas
        except ImportError as exc:
            raise ExportError("reportlab is required for PDF export.") from exc

        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            c = canvas.Canvas(str(output_path), pagesize=LETTER)
            width, height = LETTER
            font_name = self._register_unicode_font(pdfmetrics, TTFont)
            text = c.beginText(40, height - 40)
            text.setFont(font_name, 10)
            for line in TxtExporter().render(analysis).splitlines():
                if text.getY() < 40:
                    c.drawText(text)
                    c.showPage()
                    text = c.beginText(40, height - 40)
                    text.setFont(font_name, 10)
                text.textLine(line[:110])
            c.drawText(text)
            c.save()
            return output_path
        except OSError as exc:
            raise ExportError(f"Unable to write PDF export: {output_path}") from exc

    @staticmethod
    def _register_unicode_font(pdfmetrics, TTFont) -> str:
        candidates = [
            Path("C:/Windows/Fonts/arial.ttf"),
            Path("C:/Windows/Fonts/segoeui.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/Library/Fonts/Arial.ttf"),
        ]
        for path in candidates:
            if path.exists():
                font_name = "JulienUnicode"
                pdfmetrics.registerFont(TTFont(font_name, str(path)))
                return font_name
        return "Helvetica"
