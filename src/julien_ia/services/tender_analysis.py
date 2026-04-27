"""Tender analysis orchestration."""

from __future__ import annotations

import re

from pydantic import ValidationError

from julien_ia.ai.base import AIProvider, AIRequest
from julien_ia.ai.prompt_builder import TenderPromptBuilder
from julien_ia.ai.response_parser import AIResponseParser, ParsedAIResponse
from julien_ia.models.analysis import (
    AnalysisStatus,
    ConfidenceLevel,
    ConfidenceScore,
    Deadline,
    DocumentClassification,
    TenderGatekeeperResult,
    GoNoGoRecommendation,
    JulienAnalysis,
    ProjectSummary,
    Requirement,
    TenderAnalysisReport,
    TenderIdentification,
)
from julien_ia.models.document import NormalizedDocument
from julien_ia.services.display_blocks import DisplayBlockService
from julien_ia.services.output_composition import OutputCompositionService


class TenderAnalysisService:
    def __init__(
        self,
        provider: AIProvider,
        temperature: float = 0.2,
        max_tokens: int | None = 6000,
    ) -> None:
        self.provider = provider
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.prompt_builder = TenderPromptBuilder()
        self.response_parser = AIResponseParser()
        self.output_composition = OutputCompositionService()
        self.display_blocks = DisplayBlockService()
        self.last_parsed_response: ParsedAIResponse | None = None
        self.last_validation_error: str | None = None

    def analyze(
        self,
        documents: list[NormalizedDocument],
        classification: DocumentClassification | None = None,
        gatekeeper: TenderGatekeeperResult | None = None,
    ) -> JulienAnalysis:
        if gatekeeper is not None and not gatekeeper.can_analyze:
            from julien_ia.services.tender_gatekeeper import TenderGatekeeper

            stopped = TenderGatekeeper().build_stopped_analysis(
                documents,
                classification or DocumentClassification(),
                gatekeeper,
            )
            self.display_blocks.compose(stopped)
            return stopped

        request = AIRequest(
            system_prompt=self.prompt_builder.build_system_prompt(),
            user_prompt=self.prompt_builder.build_user_prompt(documents),
            response_format="json",
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )
        response = self.provider.complete(request)
        parsed = self.response_parser.parse(response.content)
        self.last_parsed_response = parsed
        if parsed.payload is None:
            fallback = self._fallback_analysis(
                documents,
                parsed.error or "AI response could not be parsed as JSON.",
                classification=classification,
                gatekeeper=gatekeeper,
            )
            return fallback
        payload = parsed.payload
        payload.pop("generated_outputs", None)
        payload.pop("proposal_draft", None)
        if classification is not None:
            payload["classification"] = classification.model_dump(mode="json")
        if gatekeeper is not None:
            payload["gatekeeper"] = gatekeeper.model_dump(mode="json")
            payload["analysis_status"] = gatekeeper.analysis_status.value
        if not payload.get("document_inventory"):
            payload["document_inventory"] = self._inventory(documents)
        try:
            analysis = JulienAnalysis.model_validate(payload)
            self._enrich_from_documents(analysis, documents)
            self.output_composition.compose(analysis)
            self.display_blocks.compose(analysis)
            return analysis
        except ValidationError as exc:
            self.last_validation_error = str(exc)
            fallback = self._fallback_analysis(
                documents,
                str(exc),
                classification=classification,
                gatekeeper=gatekeeper,
            )
            self.display_blocks.compose(fallback)
            return fallback

    def _inventory(self, documents: list[NormalizedDocument]) -> list[dict]:
        return [
            {
                "file_name": doc.file_name,
                "file_path": doc.file_path,
                "file_type": doc.file_type.value,
                "extraction_status": doc.extraction_status,
                "confidence": doc.confidence_score,
                "approximate_pages": doc.approximate_pages,
                "approximate_lines": doc.approximate_lines,
                "requires_ocr": doc.requires_ocr,
                "warnings": doc.warnings,
                "errors": doc.errors,
                "extraction_errors": [issue.model_dump() for issue in doc.extraction_errors],
            }
            for doc in documents
        ]

    def _fallback_analysis(
        self,
        documents: list[NormalizedDocument],
        validation_error: str,
        classification: DocumentClassification | None = None,
        gatekeeper: TenderGatekeeperResult | None = None,
    ) -> JulienAnalysis:
        combined_text = "\n\n".join(doc.extracted_text for doc in documents)
        analysis = JulienAnalysis(
            classification=classification,
            gatekeeper=gatekeeper,
            analysis_status=AnalysisStatus.DOCUMENT_A_VALIDER,
            project_summary=ProjectSummary(
                title=None,
                contracting_authority=None,
                dossier_type="unknown",
                short_summary="Analyse incomplète: la réponse IA n’a pas respecté le schéma attendu.",
                executive_summary=(
                    "Les documents ont été extraits, mais l’analyse structurée doit être "
                    "revue car le JSON IA était incomplet."
                ),
                detailed_summary=combined_text[:1200] or "Aucun texte exploitable extrait.",
                critical_points=["Validation humaine requise"],
            ),
            document_inventory=self._inventory(documents),
            missing_information=[
                {
                    "item": "Analyse IA structurée complète",
                    "reason": validation_error[:500],
                    "impact": "Les livrables doivent être vérifiés avant usage.",
                    "recommended_action": "Relancer avec un fournisseur IA valide ou corriger le schéma.",
                }
            ],
            go_no_go_recommendation=GoNoGoRecommendation(
                decision="Analyse impossible parce que les informations sont insuffisantes",
                justification="Analyse impossible: la réponse IA n’a pas respecté le schéma attendu.",
                missing_information=["Analyse structurée valide"],
                confidence=ConfidenceLevel.LOW,
            ),
            confidence_score=ConfidenceScore(
                global_score=0.2,
                level=ConfidenceLevel.LOW,
                rationale="Schéma IA invalide ou incomplet.",
            ),
            errors=[validation_error],
        )
        self.display_blocks.compose(analysis)
        return analysis

    def _enrich_from_documents(
        self,
        analysis: JulienAnalysis,
        documents: list[NormalizedDocument],
    ) -> None:
        text = "\n\n".join(
            (doc.extracted_text or doc.text_content or "").strip()
            for doc in documents
            if (doc.extracted_text or doc.text_content or "").strip()
        )
        if not text:
            return

        if not analysis.project_summary.title:
            analysis.project_summary.title = self._extract_title(text)
        if not analysis.project_summary.scope:
            analysis.project_summary.scope = self._extract_scope(text)

        date_candidates = self._extract_dates(text)
        existing_dates = {
            (deadline.label.lower(), (deadline.date or "").lower())
            for deadline in analysis.deadlines
        }
        for label, date in date_candidates:
            key = (label.lower(), date.lower())
            if key not in existing_dates:
                analysis.deadlines.append(
                    Deadline(label=label, date=date, confidence=ConfidenceLevel.MEDIUM)
                )
                existing_dates.add(key)

        requirements = self._extract_requirements(text)
        self._append_requirements(analysis.mandatory_requirements, requirements)
        self._append_requirements(analysis.key_requirements, requirements[:4])

        deliverables = self._extract_required_documents(text)
        self._append_requirements(analysis.deliverables, deliverables)

        found_keywords = {
            "date": bool(date_candidates or analysis.deadlines),
            "assurance": "assurance" in text.lower(),
            "documents": bool(deliverables or analysis.deliverables),
            "proposition financière": bool(
                re.search(r"proposition\s+financi[eè]re|soumission\s+financi[eè]re|prix", text, flags=re.IGNORECASE)
            ),
        }
        if any(found_keywords.values()):
            if analysis.classification:
                analysis.classification.missing_signals = [
                    signal
                    for signal in analysis.classification.missing_signals
                    if not self._is_resolved_missing_item(signal, found_keywords)
                ]
            analysis.missing_information = [
                item
                for item in analysis.missing_information
                if not self._is_resolved_missing_item(item.item, found_keywords)
            ]
            analysis.go_no_go_recommendation.missing_information = [
                item
                for item in analysis.go_no_go_recommendation.missing_information
                if not self._is_resolved_missing_item(item, found_keywords)
            ]
            analysis.go_no_go_recommendation.weaknesses = [
                item
                for item in analysis.go_no_go_recommendation.weaknesses
                if not self._is_resolved_missing_item(item, found_keywords)
            ]
        analysis.tender_analysis = self._build_tender_analysis(analysis)

    def _extract_dates(self, text: str) -> list[tuple[str, str]]:
        patterns = [
            ("Date de publication", r"Date\s+de\s+publication\s*:\s*([^\n\r]+)"),
            ("Réponse souhaitée", r"R[eé]ponse\s+souhait[eé]e\s*:\s*([^\n\r]+)"),
            (
                "Date limite de dépôt",
                r"Date\s+(?:limite\s+)?(?:de\s+)?d[eé]p[oô]t\s*:\s*([^\n\r]+)",
            ),
            (
                "Date limite de remise",
                r"Date\s+(?:limite\s+)?(?:de\s+)?remise\s*:\s*([^\n\r]+)",
            ),
        ]
        dates: list[tuple[str, str]] = []
        for label, pattern in patterns:
            for match in re.finditer(pattern, text, flags=re.IGNORECASE):
                value = self._clean_snippet(match.group(1), limit=100)
                if value:
                    dates.append((label, value))

        for match in re.finditer(
            r"(?:avant|au\s+plus\s+tard)\s+le\s+(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}\s+[a-zA-Zéèêàùûîôç]+\s+\d{4})",
            text,
            flags=re.IGNORECASE,
        ):
            value = self._clean_snippet(match.group(0), limit=100)
            if value:
                dates.append(("Date limite de réponse", value))
        return self._dedupe_pairs(dates)

    def _extract_requirements(self, text: str) -> list[str]:
        items = self._labeled_bullets(
            text,
            (
                "Exigences obligatoires",
                "Exigences administratives",
                "Conditions de participation",
            ),
        )
        items.extend(
            self._sentences_with_keywords(
                text,
                (
                    "doit",
                    "doivent",
                    "devra",
                    "devront",
                    "obligatoire",
                    "requise",
                    "requis",
                    "soumissionnaire",
                    "attestation",
                    "conformité",
                ),
                limit=8,
            )
        )
        return self._dedupe_strings(items)[:10]

    def _extract_required_documents(self, text: str) -> list[str]:
        items = self._labeled_bullets(
            text,
            (
                "Documents à fournir",
                "Documents a fournir",
                "Pièces à fournir",
                "Pieces a fournir",
                "Dossier de soumission",
                "Contenu de l'offre",
            ),
        )
        items.extend(
            self._sentences_with_keywords(
                text,
                (
                    "document",
                    "pièce",
                    "piece",
                    "attestation",
                    "formulaire",
                    "mémoire",
                    "memoire",
                    "proposition financière",
                    "proposition financiere",
                    "offre financière",
                    "references",
                    "références",
                    "cv",
                ),
                limit=8,
            )
        )
        return self._dedupe_strings(items)[:10]

    def _append_requirements(self, target: list[Requirement], items: list[str]) -> None:
        existing = {item.description.strip().lower() for item in target}
        for item in items:
            clean = self._clean_snippet(item, limit=320)
            if not clean or clean.lower() in existing:
                continue
            target.append(
                Requirement(
                    title=clean[:80],
                    description=clean,
                    mandatory=True,
                    risk_if_missing="Soumission potentiellement non recevable.",
                    confidence=ConfidenceLevel.MEDIUM,
                )
            )
            existing.add(clean.lower())

    def _extract_title(self, text: str) -> str | None:
        for pattern in (
            r"(?:APPEL D['’]OFFRES|Appel d['’]offres)\s*[-:]\s*([^\n\r]+)",
            r"(Consultation commerciale[^\n\r]*)",
        ):
            match = re.search(pattern, text, flags=re.IGNORECASE)
            if match:
                return self._clean_snippet(match.group(1), limit=180)

        lines = [
            self._clean_snippet(line, limit=120)
            for line in text.splitlines()
            if line.strip()
            and not line.strip().startswith("#")
            and "page " not in line.lower()
            and ":" not in line[:28]
        ]
        return " - ".join(lines[:2])[:180] if lines else None

    def _extract_scope(self, text: str) -> str | None:
        match = re.search(
            r"(?:Objet|Objectif|Port[eé]e\s+des\s+travaux)\s*:?\s*(.*?)(?:\n\s*\n|\n\d+\.|\n[A-Z][^\n]{2,80}:|$)",
            text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if match:
            return self._clean_snippet(match.group(1), limit=420)
        return None

    def _build_tender_analysis(self, analysis: JulienAnalysis) -> TenderAnalysisReport:
        summary = analysis.project_summary
        dates = self._analysis_dates_as_text(analysis)
        mandatory = self._requirement_descriptions(analysis.mandatory_requirements)
        technical = self._requirement_descriptions(analysis.key_requirements)
        administrative = self._requirement_descriptions(
            [
                item
                for item in analysis.mandatory_requirements
                if any(
                    keyword in item.description.lower()
                    for keyword in ("attestation", "formulaire", "administratif", "assurance")
                )
            ]
        )
        financial = self._requirement_descriptions(
            [
                item
                for item in analysis.deliverables + analysis.key_requirements
                if any(
                    keyword in item.description.lower()
                    for keyword in ("prix", "financier", "financiere", "financière", "bordereau")
                )
            ]
        )
        required_documents = self._requirement_descriptions(analysis.deliverables)
        criteria = self._requirement_descriptions(analysis.evaluation_criteria)
        risks = [f"{item.title}: {item.description}" for item in analysis.risks]
        missing = [f"{item.item}: {item.reason}" for item in analysis.missing_information]
        questions = [
            item.recommended_action or f"Clarifier: {item.item}"
            for item in analysis.missing_information
        ]
        return TenderAnalysisReport(
            executive_summary=summary.executive_summary,
            tender_identification=TenderIdentification(
                title=summary.title or "Non trouvé dans les documents soumis.",
                buyer_or_client=summary.contracting_authority
                or "Non trouvé dans les documents soumis.",
                response_deadline=dates[0] if dates else "Non trouvé dans les documents soumis.",
            ),
            mandate_object=summary.scope or summary.short_summary,
            scope=summary.scope or "Non trouvé dans les documents soumis.",
            important_dates=dates or ["Non trouvé dans les documents soumis."],
            mandatory_requirements=mandatory or ["Non trouvé dans les documents soumis."],
            technical_requirements=technical or ["Non trouvé dans les documents soumis."],
            administrative_requirements=administrative
            or ["Non trouvé dans les documents soumis."],
            financial_requirements=financial or ["Non trouvé dans les documents soumis."],
            required_documents=required_documents or ["Non trouvé dans les documents soumis."],
            evaluation_criteria=criteria or ["Non trouvé dans les documents soumis."],
            deliverables=required_documents or ["Non trouvé dans les documents soumis."],
            risks=risks or ["Non trouvé dans les documents soumis."],
            missing_information=missing or ["Non trouvé dans les documents soumis."],
            questions_to_ask=questions or ["Non trouvé dans les documents soumis."],
            detailed_explanation=[
                summary.detailed_summary or summary.executive_summary,
                analysis.go_no_go_recommendation.justification,
            ],
        )

    @staticmethod
    def _requirement_descriptions(requirements: list[Requirement]) -> list[str]:
        return [item.description for item in requirements if item.description.strip()]

    @staticmethod
    def _analysis_dates_as_text(analysis: JulienAnalysis) -> list[str]:
        dates = []
        for deadline in analysis.deadlines:
            value = " ".join(
                part for part in [deadline.date, deadline.time] if part and part.strip()
            )
            dates.append(f"{deadline.label}: {value or 'Non trouvé dans les documents soumis.'}")
        return dates

    def _labeled_bullets(self, text: str, labels: tuple[str, ...]) -> list[str]:
        items: list[str] = []
        for label in labels:
            match = re.search(
                rf"{re.escape(label)}\s*:?\s*(.*?)(?:\n\s*\n|\n[A-Z][^\n]{{2,80}}\s*:|\n\d+\.\s+[A-Z]|$)",
                text,
                flags=re.IGNORECASE | re.DOTALL,
            )
            if not match:
                continue
            block = match.group(1)
            bullet_items = [
                self._clean_snippet(line.strip(" -\t•"), limit=320)
                for line in block.splitlines()
                if line.strip().startswith(("-", "•"))
            ]
            if bullet_items:
                items.extend(item for item in bullet_items if item)
            else:
                items.extend(self._sentences(block, limit=4))
        return items

    def _sentences_with_keywords(
        self,
        text: str,
        keywords: tuple[str, ...],
        limit: int,
    ) -> list[str]:
        matches = []
        lowered_keywords = tuple(keyword.lower() for keyword in keywords)
        for sentence in self._sentences(text, limit=120):
            lower = sentence.lower()
            if any(keyword in lower for keyword in lowered_keywords):
                matches.append(sentence)
            if len(matches) >= limit:
                break
        return matches

    def _sentences(self, text: str, limit: int) -> list[str]:
        normalized = re.sub(r"\s+", " ", text)
        parts = re.split(r"(?<=[.!?])\s+|\n+", normalized)
        sentences = [
            self._clean_snippet(part, limit=320)
            for part in parts
            if 18 <= len(part.strip()) <= 520
        ]
        return [item for item in sentences if item][:limit]

    @staticmethod
    def _clean_snippet(value: str | None, limit: int = 240) -> str:
        if not value:
            return ""
        clean = re.sub(r"\s+", " ", value).strip(" -:\t\r\n")
        return clean[:limit].rstrip() if len(clean) > limit else clean

    @staticmethod
    def _dedupe_pairs(items: list[tuple[str, str]]) -> list[tuple[str, str]]:
        seen = set()
        result: list[tuple[str, str]] = []
        for label, value in items:
            key = (label.lower(), value.lower())
            if value and key not in seen:
                result.append((label, value))
                seen.add(key)
        return result

    @staticmethod
    def _dedupe_strings(items: list[str]) -> list[str]:
        seen = set()
        result = []
        for item in items:
            clean = item.strip()
            key = clean.lower()
            if clean and key not in seen:
                result.append(clean)
                seen.add(key)
        return result

    @staticmethod
    def _is_resolved_missing_item(item: str, found_keywords: dict[str, bool]) -> bool:
        lower = item.lower()
        if found_keywords["date"] and "date" in lower:
            return True
        if found_keywords["assurance"] and "assurance" in lower:
            return True
        if found_keywords["documents"] and (
            "document" in lower or "pièce" in lower or "piece" in lower
        ):
            return True
        if found_keywords["proposition financière"] and (
            "financi" in lower or "prix" in lower
        ):
            return True
        return False
