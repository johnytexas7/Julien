"""Risk enrichment from extraction and missing information."""

from __future__ import annotations

from julien_ia.models.analysis import JulienAnalysis, RiskItem
from julien_ia.models.document import NormalizedDocument


class RiskService:
    def enrich(
        self, analysis: JulienAnalysis, documents: list[NormalizedDocument]
    ) -> JulienAnalysis:
        risks = list(analysis.risks)
        existing = {risk.title.strip().lower() for risk in risks}

        for doc in documents:
            if doc.requires_ocr and "ocr requis" not in existing:
                risks.append(
                    RiskItem(
                        title="OCR requis",
                        description=(
                            "Un ou plusieurs PDF ne contiennent pas de texte extractible. "
                            "Certaines exigences peuvent donc être absentes de l’analyse."
                        ),
                        severity="high",
                        mitigation="Exécuter une extraction OCR et relancer l’analyse.",
                        source_document=doc.file_name,
                    )
                )
                existing.add("ocr requis")
            if doc.extraction_status == "failed":
                key = f"extraction echouee {doc.file_name}".lower()
                if key not in existing:
                    risks.append(
                        RiskItem(
                        title=f"Extraction echouee - {doc.file_name}",
                        description="Le document n’a pas pu être extrait correctement.",
                        severity="high",
                        mitigation="Vérifier le fichier source ou fournir une version lisible.",
                        source_document=doc.file_name,
                    )
                    )
                    existing.add(key)

        for missing in analysis.missing_information:
            key = f"information manquante {missing.item}".lower()
            if key not in existing:
                risks.append(
                    RiskItem(
                        title=f"Information manquante - {missing.item}",
                        description=missing.impact or missing.reason,
                        severity="medium",
                        mitigation=missing.recommended_action,
                    )
                )
                existing.add(key)

        analysis.risks = risks
        return analysis
