"""Deterministic local AI provider for tests and offline development."""

from __future__ import annotations

import json
import re

from julien_ia.ai.base import AIProvider, AIRequest, AIResponse


class MockAIProvider(AIProvider):
    name = "mock"

    def complete(self, request: AIRequest) -> AIResponse:
        if "classificateur documentaire" in request.system_prompt.lower():
            return self._classification_response(request)

        text = self._extract_document_text(request.user_prompt)
        title = self._detect_title(text)
        authority = self._match(text, r"Donneur d[’']ouvrage\s*:\s*(.+)")
        location = self._match(text, r"Lieu\s*:\s*(.+)")
        deadline = self._detect_deadline(text)
        requirements = self._detect_requirements(text)
        deliverables = self._detect_deliverables(text)
        criteria = self._bullet_block(text, "Critères d'évaluation") + self._bullet_block(text, "Criteres d'evaluation")
        missing = self._missing_information(deadline, requirements, deliverables)
        decision = "Répondre sous condition" if missing else "Répondre"
        justification = (
            "Le document contient des signaux explicites d’appel d’offres; les éléments manquants doivent être validés avant dépôt."
            if missing
            else "Le document contient les principaux signaux nécessaires à une analyse d’appel d’offres."
        )

        payload = {
            "project_summary": {
                "title": title,
                "contracting_authority": authority,
                "dossier_type": "appel_offres",
                "location": location,
                "scope": self._after_label(text, "Portee des travaux"),
                "short_summary": f"Analyse préliminaire du dossier {title or 'sans titre'}.",
                "executive_summary": (
                    "Le dossier présente une demande avec des exigences et documents "
                    "à valider. Les informations absentes sont indiquées sans invention."
                ),
                "detailed_summary": text[:1200],
                "critical_points": requirements[:5],
            },
            "document_inventory": [],
            "key_requirements": [
                {
                    "title": req[:80],
                    "description": req,
                    "mandatory": True,
                    "risk_if_missing": "Risque de non-conformité ou disqualification.",
                    "confidence": "medium",
                }
                for req in requirements
            ],
            "mandatory_requirements": [
                {
                    "title": req[:80],
                    "description": req,
                    "mandatory": True,
                    "risk_if_missing": "Soumission potentiellement non recevable.",
                    "confidence": "medium",
                }
                for req in requirements
            ],
            "evaluation_criteria": [
                {
                    "title": item[:80],
                    "description": item,
                    "mandatory": False,
                    "confidence": "medium",
                }
                for item in criteria
            ],
            "deadlines": [
                {
                    "label": "Date limite de depot",
                    "date": deadline,
                    "confidence": "medium",
                }
            ]
            if deadline
            else [],
            "deliverables": [
                {
                    "title": item[:80],
                    "description": item,
                    "mandatory": True,
                    "risk_if_missing": "Pièce requise absente du dépôt.",
                    "confidence": "medium",
                }
                for item in deliverables
            ],
            "risks": [
                {
                    "title": "Validation humaine requise",
                    "description": "Certaines clauses contractuelles peuvent exiger une interprétation juridique ou opérationnelle.",
                    "severity": "medium",
                    "mitigation": "Faire valider les exigences et les engagements avant toute réponse.",
                }
            ],
            "missing_information": missing,
            "compliance_matrix": [
                {
                    "requirement": req,
                    "response": "À confirmer et documenter dans le rapport d’analyse.",
                    "compliant": None,
                    "evidence": None,
                }
                for req in requirements + deliverables
            ],
            "go_no_go_recommendation": {
                "decision": decision,
                "justification": justification,
                "strengths": ["Signaux d’appel d’offres identifiés dans le document."],
                "weaknesses": [item["item"] for item in missing],
                "risks": ["Éléments à confirmer avant dépôt."] if missing else [],
                "missing_information": [item["item"] for item in missing],
                "confidence": "medium",
            },
            "confidence_score": {
                "global_score": 0.72,
                "level": "medium",
                "rationale": "Analyse basée sur le texte extrait et des heuristiques locales.",
            },
        }
        return AIResponse(
            content=json.dumps(payload, ensure_ascii=False),
            provider=self.name,
            model="mock-heuristic",
        )

    def _classification_response(self, request: AIRequest) -> AIResponse:
        from julien_ia.models.document import DocumentKind, NormalizedDocument
        from julien_ia.services.document_classifier import DocumentClassifier

        text = self._extract_document_text(request.user_prompt)
        document = NormalizedDocument(
            file_name="classification_input.txt",
            file_type=DocumentKind.TXT,
            extracted_text=text,
            text_content=text,
        )
        classification = DocumentClassifier().classify([document])
        return AIResponse(
            content=json.dumps(classification.model_dump(mode="json"), ensure_ascii=False),
            provider=self.name,
            model="mock-classifier",
        )

    def _detect_title(self, text: str) -> str | None:
        title = self._match(text, r"(?:APPEL D[’']OFFRES|Appel d[’']offres)\s*[-:]\s*(.+)")
        if title:
            return title
        title = self._match(text, r"Appel d[’']offres pour\s+(.+?)(?:\.|\n|$)")
        return title

    def _detect_deadline(self, text: str) -> str | None:
        return self._match(
            text,
            r"(?:Date limite de d[ée]p[oô]t|Date de d[ée]p[oô]t)\s*:\s*(.+)",
        )

    def _detect_requirements(self, text: str) -> list[str]:
        requirements = self._bullet_block(text, "Exigences obligatoires")
        if re.search(r"assurance[^.\n]*(?:obligatoire|requise)", text, flags=re.IGNORECASE):
            requirements.append("Assurance responsabilité obligatoire")
        return self._dedupe(requirements)

    def _detect_deliverables(self, text: str) -> list[str]:
        deliverables = self._bullet_block(text, "Documents à fournir")
        deliverables.extend(self._bullet_block(text, "Documents a fournir"))
        if re.search(r"soumission financi[eè]re requise", text, flags=re.IGNORECASE):
            deliverables.append("Soumission financière requise")
        if re.search(r"proposition financi[eè]re requise", text, flags=re.IGNORECASE):
            deliverables.append("Proposition financière requise")
        return self._dedupe(deliverables)

    def _missing_information(
        self,
        deadline: str | None,
        requirements: list[str],
        deliverables: list[str],
    ) -> list[dict]:
        missing = []
        if not deadline:
            missing.append(
                {
                    "item": "Date de dépôt",
                    "reason": "Non trouvé dans les documents soumis.",
                    "impact": "Impossible de confirmer l’échéance de dépôt.",
                    "recommended_action": "Demander ou valider la date officielle de dépôt.",
                }
            )
        if not any("assurance" in item.lower() for item in requirements):
            missing.append(
                {
                    "item": "Assurance obligatoire",
                    "reason": "Non trouvé dans les documents soumis.",
                    "impact": "Impossible de confirmer l’exigence d’assurance.",
                    "recommended_action": "Valider les exigences administratives du dossier.",
                }
            )
        if not any("financi" in item.lower() or "prix" in item.lower() for item in deliverables):
            missing.append(
                {
                    "item": "Proposition financière",
                    "reason": "Non trouvé dans les documents soumis.",
                    "impact": "Impossible de confirmer la structure financière attendue.",
                    "recommended_action": "Valider si une proposition financière ou un bordereau de prix est requis.",
                }
            )
        return missing

    @staticmethod
    def _extract_document_text(user_prompt: str) -> str:
        marker = next(
            (
                candidate
                for candidate in ("Documents normalisés:", "Documents normalises:")
                if candidate in user_prompt
            ),
            None,
        )
        if marker is None:
            return user_prompt.replace("\\n", "\n")
        raw_json = user_prompt.split(marker, 1)[1].strip()
        try:
            documents = json.loads(raw_json)
        except json.JSONDecodeError:
            return user_prompt.replace("\\n", "\n")
        if not isinstance(documents, list):
            return user_prompt.replace("\\n", "\n")
        text_parts = []
        for item in documents:
            if isinstance(item, dict):
                file_name = str(item.get("file_name") or "document")
                text_content = str(item.get("text_content") or "")
                if text_content.strip():
                    text_parts.append(f"# {file_name}\n{text_content}")
        return "\n\n".join(text_parts) if text_parts else user_prompt.replace("\\n", "\n")

    @staticmethod
    def _match(text: str, pattern: str) -> str | None:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        return match.group(1).strip() if match else None

    @staticmethod
    def _bullet_block(text: str, label: str) -> list[str]:
        match = re.search(
            rf"{re.escape(label)}\s*:\s*(.*?)(?:\n\s*\n|[A-Z][A-Za-z ]+\s*:|$)",
            text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if not match:
            return []
        block = match.group(1)
        items = [
            line.strip(" -\t")
            for line in block.splitlines()
            if line.strip().startswith("-")
        ]
        return [item for item in items if item]

    @staticmethod
    def _after_label(text: str, label: str) -> str | None:
        match = re.search(
            rf"{re.escape(label)}\s*:\s*(.*?)(?:\n\s*\n|[A-Z][A-Za-z ]+\s*:|$)",
            text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        return match.group(1).strip() if match else None

    @staticmethod
    def _dedupe(items: list[str]) -> list[str]:
        seen = set()
        result = []
        for item in items:
            clean = item.strip()
            key = clean.lower()
            if clean and key not in seen:
                result.append(clean)
                seen.add(key)
        return result
