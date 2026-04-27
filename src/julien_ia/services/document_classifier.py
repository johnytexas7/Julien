"""Document classification before tender analysis."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from pydantic import ValidationError

from julien_ia.ai.base import AIProvider, AIRequest
from julien_ia.ai.prompt_builder import TenderPromptBuilder
from julien_ia.ai.response_parser import AIResponseParser
from julien_ia.models.analysis import DocumentClassification, DocumentType
from julien_ia.models.document import NormalizedDocument


@dataclass(frozen=True)
class Signal:
    label: str
    patterns: tuple[str, ...]
    weight: float = 1.0


class DocumentClassifier:
    """Classify documents before the tender analysis pipeline can run."""

    TENDER_SIGNALS = (
        Signal("appel d’offres", ("appel d'offres", "appel d’offres", "avis d'appel d'offres"), 3.0),
        Signal("soumission", ("soumission", "soumissionnaire", "soumissionnaires"), 2.0),
        Signal("demande de prix", ("demande de prix", "demande de proposition", "demande de propositions"), 1.8),
        Signal("devis", ("devis", "cahier des charges"), 1.4),
        Signal("bordereau", ("bordereau", "grille de prix"), 1.4),
        Signal("donneur d’ouvrage", ("donneur d'ouvrage", "donneur d’ouvrage", "maitre d'ouvrage", "maître d’ouvrage"), 1.5),
        Signal("entrepreneur", ("entrepreneur", "fournisseur retenu", "adjudicataire"), 1.0),
        Signal("adjudication", ("adjudication", "octroi du contrat"), 1.2),
        Signal("conformité", ("conformite", "conformité", "non-conformite", "non-conformité"), 1.2),
        Signal("exigences obligatoires", ("exigences obligatoires", "exigence obligatoire", "obligatoire"), 1.5),
        Signal("date de dépôt", ("date de depot", "date de dépôt", "date limite de depot", "date limite de dépôt"), 1.8),
        Signal("visite obligatoire", ("visite obligatoire",), 1.2),
        Signal("addenda", ("addenda", "addendum"), 1.5),
        Signal("garantie de soumission", ("garantie de soumission",), 1.5),
        Signal("assurance", ("assurance", "responsabilite civile", "responsabilité civile"), 1.2),
        Signal("documents à fournir", ("documents a fournir", "documents à fournir", "pieces a fournir", "pièces à fournir"), 1.5),
        Signal("critères d’évaluation", ("criteres d'evaluation", "critères d’évaluation", "criteres d’évaluation"), 1.5),
        Signal("prix forfaitaire", ("prix forfaitaire",), 1.2),
        Signal("prix unitaire", ("prix unitaire",), 1.2),
        Signal("proposition technique", ("proposition technique",), 1.3),
        Signal("proposition financière", ("proposition financiere", "proposition financière", "soumission financiere", "soumission financière"), 1.4),
        Signal("instructions aux soumissionnaires", ("instructions aux soumissionnaires",), 2.0),
        Signal("clauses contractuelles", ("clauses contractuelles", "conditions contractuelles"), 1.3),
        Signal("portée des travaux", ("portee des travaux", "portée des travaux", "travaux"), 1.2),
        Signal("livrables", ("livrables", "livrable"), 0.9),
        Signal("échéancier", ("echeancier", "échéancier", "calendrier d'execution", "calendrier d’exécution"), 1.0),
        Signal("pénalités", ("penalites", "pénalités"), 1.0),
        Signal("cautionnement", ("cautionnement",), 1.4),
        Signal("attestation", ("attestation",), 1.0),
    )

    NON_RELEVANT_SIGNALS = (
        Signal("tutoriel logiciel", ("tutoriel", "tutorial", "guide d'utilisation", "guide d’utilisation"), 1.5),
        Signal("documentation de programmation", ("documentation de programmation", "code execution", "sdk", "repository", "github"), 1.5),
        Signal("guide d’utilisation IA", ("claude", "openai", "skills", "skill", "agents", "prompt", "mcp", "configuration ia", "api"), 2.0),
        Signal("article général", ("article", "blog", "ressources et references", "resources and references"), 1.0),
        Signal("document de formation", ("formation", "training", "planning and design", "testing and iteration"), 1.2),
        Signal("exercice pédagogique", ("exercice", "pedagogique", "pédagogique", "fictif", "simulation", "cas pratique"), 1.6),
    )

    CORE_TENDER_LABELS = {
        "appel d’offres",
        "soumission",
        "demande de prix",
        "date de dépôt",
        "instructions aux soumissionnaires",
        "documents à fournir",
        "critères d’évaluation",
    }

    OPERATIONAL_TENDER_LABELS = {
        "soumission",
        "demande de prix",
        "date de dépôt",
        "instructions aux soumissionnaires",
        "documents à fournir",
        "critères d’évaluation",
        "exigences obligatoires",
        "garantie de soumission",
        "assurance",
        "proposition financière",
    }

    HIGH_CONFIDENCE_TENDER_LABELS = {
        "date de dépôt",
        "donneur d’ouvrage",
        "instructions aux soumissionnaires",
        "garantie de soumission",
        "assurance",
        "proposition financière",
        "clauses contractuelles",
        "prix forfaitaire",
        "prix unitaire",
        "visite obligatoire",
        "cautionnement",
    }

    def __init__(
        self,
        provider: AIProvider | None = None,
        temperature: float = 0.0,
        max_tokens: int | None = 1200,
    ) -> None:
        self.provider = provider
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.prompt_builder = TenderPromptBuilder()
        self.response_parser = AIResponseParser()

    def classify(self, documents: list[NormalizedDocument]) -> DocumentClassification:
        heuristic = self._classify_heuristically(documents)
        if (
            self.provider is None
            or self.provider.name == "mock"
            or heuristic.confidence >= 0.85
        ):
            return heuristic

        ai_result = self._classify_with_ai(documents)
        if ai_result and ai_result.confidence >= heuristic.confidence:
            return ai_result
        return heuristic

    def _classify_with_ai(
        self, documents: list[NormalizedDocument]
    ) -> DocumentClassification | None:
        request = AIRequest(
            system_prompt=self.prompt_builder.build_classification_system_prompt(),
            user_prompt=self.prompt_builder.build_classification_user_prompt(documents),
            response_format="json",
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )
        try:
            response = self.provider.complete(request) if self.provider else None
        except Exception:
            return None
        if response is None:
            return None
        parsed = self.response_parser.parse(response.content)
        if parsed.payload is None:
            return None
        try:
            return DocumentClassification.model_validate(parsed.payload)
        except ValidationError:
            return None

    def _classify_heuristically(
        self, documents: list[NormalizedDocument]
    ) -> DocumentClassification:
        text = "\n\n".join(doc.extracted_text or doc.text_content for doc in documents)
        folded = self._fold(text)
        tender_matches = self._matched_signals(folded, self.TENDER_SIGNALS)
        non_relevant_matches = self._matched_signals(folded, self.NON_RELEVANT_SIGNALS)
        detected = [signal.label for signal in tender_matches]
        non_relevant = [signal.label for signal in non_relevant_matches]
        tender_score = sum(signal.weight for signal in tender_matches)
        non_relevant_score = sum(signal.weight for signal in non_relevant_matches)
        core_count = len(set(detected) & self.CORE_TENDER_LABELS)
        operational_count = len(set(detected) & self.OPERATIONAL_TENDER_LABELS)
        high_confidence_count = len(set(detected) & self.HIGH_CONFIDENCE_TENDER_LABELS)

        document_type = self._document_type(
            folded,
            detected,
            tender_score,
            non_relevant_score,
            operational_count,
            high_confidence_count,
        )
        missing = self._missing_core_signals(detected)
        is_related = self._is_tender_related(document_type, tender_score, core_count)
        confidence = self._confidence(
            document_type,
            tender_score=tender_score,
            non_relevant_score=non_relevant_score,
            core_count=core_count,
        )

        if document_type == DocumentType.DOCUMENT_NON_PERTINENT:
            reason = (
                "Le contenu ressemble à un tutoriel ou à une documentation technique, "
                "sans signaux suffisants d’appel d’offres, de soumission ou de contrat."
            )
            detected_signals = non_relevant or detected
        elif document_type == DocumentType.DOCUMENT_SUPPORT_PERTINENT:
            reason = (
                "Le contenu contient des éléments techniques potentiellement utiles, "
                "mais pas assez de signaux contractuels pour lancer une analyse d’appel d’offres automatiquement."
            )
            detected_signals = detected
        elif document_type == DocumentType.INCONNU:
            reason = (
                "Le type documentaire ne peut pas être établi avec assez de confiance."
            )
            detected_signals = detected or non_relevant
        else:
            reason = (
                "Les documents contiennent des signaux compatibles avec un dossier "
                "d’appel d’offres, de soumission ou de contrat."
            )
            detected_signals = detected

        short_content_summary = self._short_summary(text)
        return DocumentClassification(
            document_type=document_type,
            is_tender_related=is_related,
            confidence=confidence,
            reason=reason,
            detected_signals=self._unique(detected_signals),
            missing_signals=missing,
            short_content_summary=short_content_summary,
        )

    def _document_type(
        self,
        folded: str,
        detected: list[str],
        tender_score: float,
        non_relevant_score: float,
        operational_count: int,
        high_confidence_count: int,
    ) -> DocumentType:
        if non_relevant_score >= 2.0 and (
            tender_score < 2.5 or operational_count == 0
        ):
            return DocumentType.DOCUMENT_NON_PERTINENT
        if non_relevant_score >= 2.0 and high_confidence_count == 0:
            return DocumentType.DOCUMENT_NON_PERTINENT
        if non_relevant_score >= 3.0 and high_confidence_count < 2:
            return DocumentType.DOCUMENT_NON_PERTINENT
        if non_relevant_score >= tender_score and operational_count < 2:
            return DocumentType.DOCUMENT_NON_PERTINENT
        if self._contains_any(folded, ("appel d'offres", "appel d offres", "appel offres")):
            return DocumentType.APPEL_OFFRES
        if self._contains_any(folded, ("addenda", "addendum")):
            return DocumentType.ADDENDA
        if self._contains_any(folded, ("grille de prix", "bordereau", "prix unitaire", "prix forfaitaire")) and tender_score >= 2.0:
            return DocumentType.GRILLE_PRIX
        if self._contains_any(folded, ("contrat", "clauses contractuelles", "conditions contractuelles")):
            return DocumentType.CONTRAT
        if self._contains_any(folded, ("soumission", "soumissionnaire")) and tender_score >= 2.0:
            return DocumentType.SOUMISSION
        if self._contains_any(folded, ("formulaire", "attestation")) and tender_score >= 2.0:
            return DocumentType.DOCUMENT_SUPPORT_PERTINENT
        if self._contains_any(folded, ("devis", "cahier des charges", "specifications techniques", "specificites techniques")):
            if {"soumission", "date de dépôt", "documents à fournir"} & set(detected):
                return DocumentType.DEVIS
            return DocumentType.DOCUMENT_SUPPORT_PERTINENT
        if tender_score >= 4.0:
            return DocumentType.DOCUMENT_SUPPORT_PERTINENT
        if tender_score > 0.0:
            return DocumentType.INCONNU
        return DocumentType.DOCUMENT_NON_PERTINENT if non_relevant_score else DocumentType.INCONNU

    def _is_tender_related(
        self, document_type: DocumentType, tender_score: float, core_count: int
    ) -> bool:
        if document_type in {
            DocumentType.APPEL_OFFRES,
            DocumentType.SOUMISSION,
            DocumentType.CONTRAT,
            DocumentType.ADDENDA,
            DocumentType.GRILLE_PRIX,
            DocumentType.DEVIS,
        }:
            return True
        if document_type == DocumentType.DOCUMENT_SUPPORT_PERTINENT:
            return tender_score >= 5.0 and core_count >= 2
        return False

    def _confidence(
        self,
        document_type: DocumentType,
        tender_score: float,
        non_relevant_score: float,
        core_count: int,
    ) -> float:
        if document_type == DocumentType.DOCUMENT_NON_PERTINENT:
            return min(0.95, 0.65 + non_relevant_score * 0.08)
        if document_type == DocumentType.INCONNU:
            return 0.35 if tender_score == 0 else 0.48
        if document_type == DocumentType.DOCUMENT_SUPPORT_PERTINENT:
            return 0.55 if core_count == 0 else 0.68
        return min(0.95, 0.55 + tender_score * 0.06 + core_count * 0.08)

    def _matched_signals(self, folded: str, signals: tuple[Signal, ...]) -> list[Signal]:
        matches = []
        for signal in signals:
            if any(self._contains_non_negated(folded, pattern) for pattern in signal.patterns):
                matches.append(signal)
        return matches

    def _contains_non_negated(self, folded: str, pattern: str) -> bool:
        folded_pattern = self._fold(pattern)
        for match in re.finditer(re.escape(folded_pattern), folded):
            prefix = folded[max(0, match.start() - 30) : match.start()]
            if re.search(r"(aucun|aucune|sans|pas de|ni)\b[^.;:\n]{0,40}$", prefix):
                continue
            return True
        return False

    def _missing_core_signals(self, detected: list[str]) -> list[str]:
        missing = [
            "appel d’offres ou soumission",
            "date de dépôt",
            "documents à fournir",
            "critères d’évaluation",
        ]
        if "appel d’offres" in detected or "soumission" in detected:
            missing.remove("appel d’offres ou soumission")
        if "date de dépôt" in detected:
            missing.remove("date de dépôt")
        if "documents à fournir" in detected:
            missing.remove("documents à fournir")
        if "critères d’évaluation" in detected:
            missing.remove("critères d’évaluation")
        return missing

    @staticmethod
    def _contains_any(text: str, patterns: tuple[str, ...]) -> bool:
        for pattern in patterns:
            folded_pattern = DocumentClassifier._fold(pattern)
            for match in re.finditer(re.escape(folded_pattern), text):
                prefix = text[max(0, match.start() - 30) : match.start()]
                if re.search(r"(aucun|aucune|sans|pas de|ni)\b[^.;:\n]{0,40}$", prefix):
                    continue
                return True
        return False

    @staticmethod
    def _fold(value: str) -> str:
        normalized = unicodedata.normalize("NFKD", value)
        without_accents = "".join(
            char for char in normalized if not unicodedata.combining(char)
        )
        return re.sub(r"\s+", " ", without_accents.replace("’", "'")).lower()

    @staticmethod
    def _unique(values: list[str]) -> list[str]:
        seen = set()
        result = []
        for value in values:
            key = value.lower()
            if key not in seen:
                result.append(value)
                seen.add(key)
        return result

    @staticmethod
    def _short_summary(text: str) -> str:
        clean = re.sub(r"\s+", " ", text).strip()
        if not clean:
            return "Aucun texte exploitable n’a été extrait du document."
        sentences = re.split(r"(?<=[.!?])\s+", clean)
        summary = " ".join(sentences[:2]).strip()
        if len(summary) > 320:
            summary = summary[:317].rstrip() + "..."
        return summary
