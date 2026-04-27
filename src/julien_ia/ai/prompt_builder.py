"""Prompt construction for document classification and tender analysis."""

from __future__ import annotations

import json

from julien_ia.models.document import NormalizedDocument


class TenderPromptBuilder:
    """Builds strict prompts that preserve traceability and uncertainty."""

    REQUIRED_KEYS = [
        "project_summary",
        "document_inventory",
        "key_requirements",
        "mandatory_requirements",
        "evaluation_criteria",
        "deadlines",
        "deliverables",
        "risks",
        "missing_information",
        "compliance_matrix",
        "go_no_go_recommendation",
        "confidence_score",
    ]

    CLASSIFICATION_KEYS = [
        "document_type",
        "is_tender_related",
        "confidence",
        "reason",
        "detected_signals",
        "missing_signals",
        "short_content_summary",
    ]

    def build_classification_system_prompt(self) -> str:
        return (
            "Tu es un classificateur documentaire strict pour Julien.IA. "
            "Ta seule tâche est de déterminer si le contenu fourni est lié à un "
            "appel d'offres, un devis, un addenda, un contrat ou un document "
            "contractuel. N'invente rien. Si le document parle de skills Claude, "
            "d'agents, de prompts, d'API ou de configuration IA sans mandat "
            "contractuel, classe-le comme document_non_pertinent. Retourne "
            "uniquement un JSON valide."
        )

    def build_classification_user_prompt(self, documents: list[NormalizedDocument]) -> str:
        inventory = [self._document_context(doc) for doc in documents]
        return "\n\n".join(
            [
                "Classe les documents suivants avant toute analyse d'appel d'offres.",
                "Catégories permises: appel_offres, soumission, devis, addenda, contrat, grille_prix, document_support_pertinent, document_non_pertinent, inconnu. La catégorie soumission décrit seulement un document reçu, jamais une soumission à générer.",
                "Le JSON doit contenir exactement ces clés:",
                json.dumps(self.CLASSIFICATION_KEYS, ensure_ascii=False),
                "Utilise confidence entre 0.0 et 1.0. Explique les signaux détectés et les signaux manquants. Ajoute un résumé court du contenu réel dans short_content_summary.",
                "Documents normalisés:",
                json.dumps(inventory, ensure_ascii=False, indent=2),
            ]
        )

    def build_system_prompt(self) -> str:
        return (
            "Tu es Julien.IA, analyste IA documentaire pour appels d'offres. "
            "Tu dois produire une analyse professionnelle, précise, traçable et en "
            "français avec accents. N'invente jamais une information absente. "
            "Tu ne génères jamais de soumission, proposition commerciale, lettre de présentation, prix ou réponse commerciale automatique. "
            "Distingue explicitement: information trouvée dans les documents, "
            "information absente, information incertaine, hypothèse, élément à "
            "confirmer, élément critique et élément disqualifiant. Si une donnée "
            "n'est pas trouvée, écris exactement: Non trouvé dans les documents soumis. "
            "La recommandation doit être l'une de ces valeurs seulement: Répondre, "
            "Ne pas répondre, Répondre sous condition, Analyse impossible parce que "
            "le document n'est pas un appel d'offres, Analyse impossible parce que "
            "les informations sont insuffisantes. Retourne uniquement un JSON valide."
        )

    def build_user_prompt(self, documents: list[NormalizedDocument]) -> str:
        inventory = [self._document_context(doc) for doc in documents]
        return "\n\n".join(
            [
                "Analyse les documents suivants pour produire un JSON structuré.",
                "Le JSON doit contenir exactement ces clés principales:",
                json.dumps(self.REQUIRED_KEYS, ensure_ascii=False),
                "Le compte rendu métier doit couvrir explicitement ces sections en français: Résumé exécutif, Identification de l’appel d’offres, Objet du mandat, Dates importantes, Exigences obligatoires, Exigences techniques, Exigences administratives, Documents requis, Critères d’évaluation, Livrables attendus, Risques, Informations manquantes, Questions à poser, Analyse détaillée.",
                "L'analyse détaillée doit aussi couvrir les critères de conformité, livrables et éléments financiers lorsqu'ils sont présents comme éléments à chiffrer par un humain.",
                "Pour alimenter les cartes UI, remplis les champs métier qui permettront de construire: executive summary, identification, mandate object, important dates, mandatory requirements, technical requirements, administrative requirements, required documents, evaluation criteria, deliverables, risks, missing information, questions, detailed analysis, classification.",
                "Chaque exigence ou risque doit citer le document source si possible.",
                "Si une information est absente, ajoute-la dans missing_information avec la formulation exacte: Non trouvé dans les documents soumis.",
                "N'invente aucun prix, date, assurance, document obligatoire, critère ou recommandation si ce n'est pas explicitement présent.",
                "Documents normalisés:",
                json.dumps(inventory, ensure_ascii=False, indent=2),
            ]
        )

    def _document_context(self, doc: NormalizedDocument) -> dict:
        return {
            "file_name": doc.file_name,
            "file_path": doc.file_path,
            "file_type": doc.file_type.value,
            "extraction_status": doc.extraction_status,
            "confidence_score": doc.confidence_score,
            "warnings": doc.warnings,
            "errors": doc.errors,
            "metadata": doc.metadata,
            "sections": [section.model_dump() for section in doc.sections[:20]],
            "structured_content": doc.structured_content,
            "text_content": doc.text_content[:16000],
        }
