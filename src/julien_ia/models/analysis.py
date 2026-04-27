"""Structured analysis models."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


NO_DISPLAY_INFO = "Non trouvé dans les documents soumis."
NON_RELEVANT_MESSAGE = (
    "Le document soumis ne semble pas être un appel d’offres, un devis, un addenda, "
    "un contrat ou un document contractuel pertinent."
)


class ConfidenceLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class DocumentType(StrEnum):
    APPEL_OFFRES = "appel_offres"
    SOUMISSION = "soumission"
    CONTRAT = "contrat"
    DEVIS = "devis"
    ADDENDA = "addenda"
    GRILLE_PRIX = "grille_prix"
    DOCUMENT_SUPPORT_PERTINENT = "document_support_pertinent"
    DOCUMENT_NON_PERTINENT = "document_non_pertinent"
    INCONNU = "inconnu"


class AnalysisStatus(StrEnum):
    ANALYSIS_GENERATED = "analysis_generated"
    DOCUMENT_NON_PERTINENT = "document_non_pertinent"
    DOCUMENT_A_VALIDER = "document_a_valider"


class DocumentClassification(BaseModel):
    document_type: DocumentType = DocumentType.INCONNU
    is_tender_related: bool = False
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    reason: str = ""
    detected_signals: list[str] = Field(default_factory=list)
    missing_signals: list[str] = Field(default_factory=list)
    short_content_summary: str = ""


class TenderGatekeeperResult(BaseModel):
    analysis_status: AnalysisStatus = AnalysisStatus.DOCUMENT_A_VALIDER
    can_analyze: bool = False
    requires_user_confirmation: bool = False
    message: str = ""
    reason: str = ""
    forced: bool = False

    @model_validator(mode="after")
    def normalize_non_relevant_message(self) -> TenderGatekeeperResult:
        if self.analysis_status == AnalysisStatus.DOCUMENT_NON_PERTINENT:
            self.message = NON_RELEVANT_MESSAGE
        return self


class Requirement(BaseModel):
    title: str
    description: str
    source_document: str | None = None
    mandatory: bool = False
    risk_if_missing: str | None = None
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM


class Deadline(BaseModel):
    label: str
    date: str | None = None
    time: str | None = None
    source_document: str | None = None
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM


class RiskItem(BaseModel):
    title: str
    description: str
    severity: str = "medium"
    mitigation: str | None = None
    source_document: str | None = None


class MissingInformation(BaseModel):
    item: str
    reason: str
    impact: str | None = None
    recommended_action: str | None = None


class ComplianceMatrixRow(BaseModel):
    requirement: str
    response: str
    compliant: bool | None = None
    evidence: str | None = None
    owner: str | None = None


class GoNoGoRecommendation(BaseModel):
    decision: str = Field(
        description=(
            "Répondre, Ne pas répondre, Répondre sous condition, "
            "Analyse impossible parce que le document n’est pas un appel d’offres, "
            "or Analyse impossible parce que les informations sont insuffisantes"
        )
    )
    justification: str
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM

    @field_validator("decision")
    @classmethod
    def normalize_decision(cls, value: str) -> str:
        normalized = value.strip()
        legacy = {
            "go": "Répondre",
            "no go": "Ne pas répondre",
            "nogo": "Ne pas répondre",
            "go conditionnel": "Répondre sous condition",
            "go conditional": "Répondre sous condition",
        }
        mapped = legacy.get(normalized.lower(), normalized)
        allowed = {
            "Répondre",
            "Ne pas répondre",
            "Répondre sous condition",
            "Analyse impossible parce que le document n’est pas un appel d’offres",
            "Analyse impossible parce que les informations sont insuffisantes",
        }
        if mapped not in allowed:
            return "Analyse impossible parce que les informations sont insuffisantes"
        return mapped


class EssentialReport(BaseModel):
    title: str | None = None
    need_summary: str
    requested_work: str
    important_dates: list[str] = Field(default_factory=list)
    mandatory_requirements: list[str] = Field(default_factory=list)
    required_documents: list[str] = Field(default_factory=list)
    major_risks: list[str] = Field(default_factory=list)
    points_to_confirm: list[str] = Field(default_factory=list)
    simple_recommendation: str
    proposed_decision: str


class DetailedReport(BaseModel):
    executive_summary: str
    full_analysis: str
    technical_specifications: list[str] = Field(default_factory=list)
    administrative_requirements: list[str] = Field(default_factory=list)
    contractual_requirements: list[str] = Field(default_factory=list)
    compliance_requirements: list[str] = Field(default_factory=list)
    expected_deliverables: list[str] = Field(default_factory=list)
    schedule: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    feasibility_analysis: str
    recommendations: list[str] = Field(default_factory=list)
    compliance_grid: list[ComplianceMatrixRow] = Field(default_factory=list)


class GeneratedOutputs(BaseModel):
    essential_report: EssentialReport
    detailed_report: DetailedReport


class TenderIdentification(BaseModel):
    title: str = NO_DISPLAY_INFO
    reference_number: str = NO_DISPLAY_INFO
    buyer_or_client: str = NO_DISPLAY_INFO
    publication_date: str = NO_DISPLAY_INFO
    response_deadline: str = NO_DISPLAY_INFO


class TenderAnalysisReport(BaseModel):
    executive_summary: str = NO_DISPLAY_INFO
    tender_identification: TenderIdentification = Field(
        default_factory=TenderIdentification
    )
    mandate_object: str = NO_DISPLAY_INFO
    scope: str = NO_DISPLAY_INFO
    important_dates: list[str] = Field(default_factory=lambda: [NO_DISPLAY_INFO])
    mandatory_requirements: list[str] = Field(default_factory=lambda: [NO_DISPLAY_INFO])
    technical_requirements: list[str] = Field(default_factory=lambda: [NO_DISPLAY_INFO])
    administrative_requirements: list[str] = Field(default_factory=lambda: [NO_DISPLAY_INFO])
    financial_requirements: list[str] = Field(default_factory=lambda: [NO_DISPLAY_INFO])
    required_documents: list[str] = Field(default_factory=lambda: [NO_DISPLAY_INFO])
    evaluation_criteria: list[str] = Field(default_factory=lambda: [NO_DISPLAY_INFO])
    deliverables: list[str] = Field(default_factory=lambda: [NO_DISPLAY_INFO])
    risks: list[str] = Field(default_factory=lambda: [NO_DISPLAY_INFO])
    missing_information: list[str] = Field(default_factory=lambda: [NO_DISPLAY_INFO])
    questions_to_ask: list[str] = Field(default_factory=lambda: [NO_DISPLAY_INFO])
    detailed_explanation: list[str] = Field(default_factory=lambda: [NO_DISPLAY_INFO])


class DisplaySection(BaseModel):
    title: str
    body: str | None = None
    items: list[str] = Field(default_factory=list)


class DisplayClassificationCard(BaseModel):
    title: str = "Classification du document"
    summary: str = "Aucune classification disponible."
    status: str = "inconnu"
    details: list[str] = Field(default_factory=list)
    preview: str = ""
    full_text: str = ""
    items: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def normalize_card(self) -> DisplayClassificationCard:
        self.items = _normalize_items(self.items or self.details)
        self.preview = _normalize_text(self.preview or self.summary)
        self.full_text = _normalize_text(
            self.full_text or _join_display_text([self.summary, *self.details])
        )
        return self


class DisplayListCard(BaseModel):
    title: str
    items: list[str] = Field(default_factory=list)
    preview: str = ""
    full_text: str = ""
    status: str | None = None

    @model_validator(mode="after")
    def normalize_card(self) -> DisplayListCard:
        self.items = _normalize_items(self.items)
        joined = _join_display_text(self.items)
        self.preview = _normalize_text(self.preview or joined)
        self.full_text = _normalize_text(self.full_text or joined)
        return self


class DisplayTextCard(BaseModel):
    title: str
    preview: str = ""
    full_text: str = ""
    status: str | None = None
    details: list[str] = Field(default_factory=list)
    items: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def normalize_card(self) -> DisplayTextCard:
        self.preview = _normalize_text(self.preview or self.full_text)
        self.full_text = _normalize_text(self.full_text or self.preview)
        self.items = _normalize_items(self.items or self.details or [self.full_text])
        return self


class DisplaySectionsCard(BaseModel):
    title: str
    sections: list[DisplaySection] = Field(default_factory=list)
    preview: str = ""
    full_text: str = ""
    items: list[str] = Field(default_factory=list)
    status: str | None = None

    @model_validator(mode="after")
    def normalize_card(self) -> DisplaySectionsCard:
        section_items: list[str] = []
        for section in self.sections:
            section_items.extend(
                _normalize_items(
                    [
                        section.body,
                        *section.items,
                    ]
                )
            )
        self.items = _normalize_items(self.items or section_items)
        joined = _join_display_text(self.items)
        self.preview = _normalize_text(self.preview or joined)
        self.full_text = _normalize_text(self.full_text or joined)
        return self


def _normalize_text(value: str | None) -> str:
    text = str(value).strip() if value is not None else ""
    return text or NO_DISPLAY_INFO


def _normalize_items(items: list[Any]) -> list[str]:
    cleaned = [str(item).strip() for item in items if item is not None and str(item).strip()]
    return cleaned or [NO_DISPLAY_INFO]


def _join_display_text(items: list[str | None]) -> str:
    return "\n\n".join(
        str(item).strip() for item in items if item is not None and str(item).strip()
    )


class DisplayBlocks(BaseModel):
    classification_card: DisplayClassificationCard = Field(
        default_factory=DisplayClassificationCard
    )
    summary_card: DisplayTextCard = Field(
        default_factory=lambda: DisplayTextCard(
            title="Résumé exécutif",
            preview="Non trouvé dans les documents soumis.",
            full_text="Non trouvé dans les documents soumis.",
        )
    )
    executive_summary_card: DisplayTextCard = Field(
        default_factory=lambda: DisplayTextCard(
            title="Résumé exécutif",
            preview="Non trouvé dans les documents soumis.",
            full_text="Non trouvé dans les documents soumis.",
        )
    )
    identification_card: DisplayListCard = Field(
        default_factory=lambda: DisplayListCard(
            title="Identification de l’appel d’offres",
            items=["Non trouvé dans les documents soumis."],
        )
    )
    mandate_object_card: DisplayTextCard = Field(
        default_factory=lambda: DisplayTextCard(
            title="Objet du mandat",
            preview="Non trouvé dans les documents soumis.",
            full_text="Non trouvé dans les documents soumis.",
        )
    )
    important_dates_card: DisplayListCard = Field(
        default_factory=lambda: DisplayListCard(
            title="Dates importantes",
            items=["Non trouvé dans les documents soumis."],
        )
    )
    mandatory_requirements_card: DisplayListCard = Field(
        default_factory=lambda: DisplayListCard(
            title="Exigences obligatoires",
            items=["Non trouvé dans les documents soumis."],
        )
    )
    technical_requirements_card: DisplayListCard = Field(
        default_factory=lambda: DisplayListCard(
            title="Exigences techniques",
            items=["Non trouvé dans les documents soumis."],
        )
    )
    administrative_requirements_card: DisplayListCard = Field(
        default_factory=lambda: DisplayListCard(
            title="Exigences administratives",
            items=["Non trouvé dans les documents soumis."],
        )
    )
    required_documents_card: DisplayListCard = Field(
        default_factory=lambda: DisplayListCard(
            title="Documents requis",
            items=["Non trouvé dans les documents soumis."],
        )
    )
    essential_card: DisplayListCard = Field(
        default_factory=lambda: DisplayListCard(
            title="Rapport essentiel",
            items=["Aucun rapport essentiel disponible."],
        )
    )
    detailed_card: DisplaySectionsCard = Field(
        default_factory=lambda: DisplaySectionsCard(
            title="Rapport détaillé",
            sections=[
                DisplaySection(
                    title="Statut",
                    body="Aucun rapport détaillé disponible.",
                )
            ],
        )
    )
    evaluation_criteria_card: DisplayListCard = Field(
        default_factory=lambda: DisplayListCard(
            title="Critères d’évaluation",
            items=["Non trouvé dans les documents soumis."],
        )
    )
    deliverables_card: DisplayListCard = Field(
        default_factory=lambda: DisplayListCard(
            title="Livrables attendus",
            items=["Non trouvé dans les documents soumis."],
        )
    )
    risks_card: DisplayListCard = Field(
        default_factory=lambda: DisplayListCard(
            title="Risques",
            items=["Aucun risque détecté dans les documents soumis."],
        )
    )
    missing_card: DisplayListCard = Field(
        default_factory=lambda: DisplayListCard(
            title="Éléments manquants",
            items=["Aucun élément manquant identifié."],
        )
    )
    missing_information_card: DisplayListCard = Field(
        default_factory=lambda: DisplayListCard(
            title="Informations manquantes",
            items=["Aucun élément détecté."],
        )
    )
    recommendation_card: DisplayTextCard = Field(
        default_factory=lambda: DisplayTextCard(
            title="Recommandation",
            preview="Aucune recommandation disponible.",
            full_text="Aucune recommandation disponible.",
            status="inconnu",
        )
    )
    questions_card: DisplayListCard = Field(
        default_factory=lambda: DisplayListCard(
            title="Questions à poser",
            items=["Non trouvé dans les documents soumis."],
        )
    )
    detailed_analysis_card: DisplaySectionsCard = Field(
        default_factory=lambda: DisplaySectionsCard(
            title="Analyse détaillée",
            sections=[
                DisplaySection(
                    title="Analyse",
                    body="Non trouvé dans les documents soumis.",
                )
            ],
        )
    )


class ProjectSummary(BaseModel):
    title: str | None = None
    contracting_authority: str | None = None
    dossier_type: str = "unknown"
    location: str | None = None
    scope: str | None = None
    short_summary: str
    executive_summary: str
    detailed_summary: str
    critical_points: list[str] = Field(default_factory=list)


class ConfidenceScore(BaseModel):
    global_score: float = Field(ge=0.0, le=1.0)
    level: ConfidenceLevel
    rationale: str


class JulienAnalysis(BaseModel):
    classification: DocumentClassification | None = None
    gatekeeper: TenderGatekeeperResult | None = None
    analysis_status: AnalysisStatus = AnalysisStatus.ANALYSIS_GENERATED
    project_summary: ProjectSummary
    document_inventory: list[dict[str, Any]] = Field(default_factory=list)
    key_requirements: list[Requirement] = Field(default_factory=list)
    mandatory_requirements: list[Requirement] = Field(default_factory=list)
    evaluation_criteria: list[Requirement] = Field(default_factory=list)
    deadlines: list[Deadline] = Field(default_factory=list)
    deliverables: list[Requirement] = Field(default_factory=list)
    risks: list[RiskItem] = Field(default_factory=list)
    missing_information: list[MissingInformation] = Field(default_factory=list)
    compliance_matrix: list[ComplianceMatrixRow] = Field(default_factory=list)
    go_no_go_recommendation: GoNoGoRecommendation
    tender_analysis: TenderAnalysisReport = Field(default_factory=TenderAnalysisReport)
    confidence_score: ConfidenceScore
    generated_outputs: GeneratedOutputs | None = None
    display_blocks: DisplayBlocks | None = None
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class PipelineResult(BaseModel):
    session_id: str
    analysis: JulienAnalysis
    classification: DocumentClassification | None = None
    gatekeeper: TenderGatekeeperResult | None = None
    analysis_status: AnalysisStatus = AnalysisStatus.ANALYSIS_GENERATED
    exported_files: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    detected_files: int = 0
    analyzed_files: int = 0
    output_dir: str | None = None
