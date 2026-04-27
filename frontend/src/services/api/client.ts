import { API_BASE_URL, ApiError, BACKEND_UNAVAILABLE_MESSAGE, apiRequest as request } from "../../lib/apiClient";

export type CaseStatus =
  | "draft"
  | "running"
  | "canceling"
  | "canceled"
  | "completed"
  | "completed_with_errors"
  | "failed";

export type AnalysisStatus =
  | "analysis_generated"
  | "document_non_pertinent"
  | "document_a_valider";

export type DocumentClassification = {
  document_type: string;
  is_tender_related: boolean;
  confidence: number;
  reason: string;
  detected_signals: string[];
  missing_signals: string[];
  short_content_summary?: string;
};

export type TenderGatekeeperResult = {
  analysis_status: AnalysisStatus;
  can_analyze: boolean;
  requires_user_confirmation: boolean;
  message: string;
  reason: string;
  forced: boolean;
};

export type StoredDocument = {
  id: string;
  file_name: string;
  size_bytes: number;
  kind: string;
  status: string;
  uploaded_at: string;
};

export type CaseProgress = {
  stage: string;
  percent: number;
  documents_total: number;
  documents_read: number;
  current_step?: string | null;
  message?: string | null;
  log: string[];
  warnings: string[];
  errors: string[];
};

export type CaseManifest = {
  id: string;
  name: string;
  analysis_type: string;
  status: CaseStatus;
  created_at: string;
  updated_at: string;
  documents: StoredDocument[];
  has_raw_text: boolean;
  output_dir?: string | null;
  result?: PipelineResult | null;
  progress: CaseProgress;
};

export type SettingsPayload = {
  provider: string;
  model?: string | null;
  temperature: number;
  max_tokens?: number | null;
  web_search_enabled: boolean;
  api_key_configured?: boolean;
  providers?: string[];
};

export type GeneratedOutputs = {
  essential_report: {
    title?: string | null;
    need_summary: string;
    requested_work: string;
    important_dates: string[];
    mandatory_requirements: string[];
    required_documents: string[];
    major_risks: string[];
    points_to_confirm: string[];
    simple_recommendation: string;
    proposed_decision: string;
  };
  detailed_report: {
    executive_summary: string;
    full_analysis: string;
    technical_specifications: string[];
    administrative_requirements: string[];
    contractual_requirements: string[];
    compliance_requirements: string[];
    expected_deliverables: string[];
    schedule: string[];
    risks: string[];
    missing_information: string[];
    assumptions: string[];
    feasibility_analysis: string;
    recommendations: string[];
    compliance_grid: ComplianceRow[];
  };
};

export type DisplaySection = {
  title: string;
  body?: string | null;
  items?: string[];
};

export type DisplayClassificationCard = {
  title: string;
  summary: string;
  status: string;
  details: string[];
};

export type DisplayListCard = {
  title: string;
  items: string[];
};

export type DisplayTextCard = {
  title: string;
  preview?: string;
  full_text?: string;
  status?: string | null;
  details?: string[];
  items?: string[];
};

export type DisplaySectionsCard = {
  title: string;
  sections: DisplaySection[];
};

export type DisplayBlocks = {
  classification_card: DisplayClassificationCard;
  summary_card?: DisplayTextCard;
  executive_summary_card?: DisplayTextCard;
  identification_card?: DisplayListCard;
  mandate_object_card?: DisplayTextCard;
  important_dates_card?: DisplayListCard;
  mandatory_requirements_card?: DisplayListCard;
  technical_requirements_card?: DisplayListCard;
  administrative_requirements_card?: DisplayListCard;
  required_documents_card?: DisplayListCard;
  evaluation_criteria_card?: DisplayListCard;
  deliverables_card?: DisplayListCard;
  essential_card?: DisplayListCard;
  detailed_card?: DisplaySectionsCard;
  risks_card: DisplayListCard;
  missing_card?: DisplayListCard;
  missing_information_card?: DisplayListCard;
  recommendation_card?: DisplayTextCard;
  questions_card?: DisplayListCard;
  detailed_analysis_card?: DisplaySectionsCard;
};

export type Analysis = {
  classification?: DocumentClassification | null;
  gatekeeper?: TenderGatekeeperResult | null;
  analysis_status: AnalysisStatus;
  project_summary: {
    title?: string | null;
    contracting_authority?: string | null;
    dossier_type: string;
    location?: string | null;
    scope?: string | null;
    short_summary: string;
    executive_summary: string;
    detailed_summary: string;
    critical_points: string[];
  };
  document_inventory: Record<string, unknown>[];
  mandatory_requirements: Requirement[];
  key_requirements: Requirement[];
  evaluation_criteria: Requirement[];
  deadlines: Array<{ label: string; date?: string | null; time?: string | null; confidence: string }>;
  deliverables: Requirement[];
  risks: Array<{ title: string; description: string; severity: string; mitigation?: string | null }>;
  missing_information: Array<{ item: string; reason: string; impact?: string | null; recommended_action?: string | null }>;
  compliance_matrix: ComplianceRow[];
  go_no_go_recommendation: {
    decision: string;
    justification: string;
    strengths: string[];
    weaknesses: string[];
    risks: string[];
    missing_information: string[];
    confidence: string;
  };
  tender_analysis?: Record<string, unknown> | null;
  confidence_score: { global_score: number; level: string; rationale: string };
  generated_outputs?: GeneratedOutputs | null;
  display_blocks?: DisplayBlocks | null;
  warnings?: string[];
  errors?: string[];
};

export type Requirement = {
  title: string;
  description: string;
  source_document?: string | null;
  mandatory: boolean;
  risk_if_missing?: string | null;
  confidence: string;
};

export type ComplianceRow = {
  requirement: string;
  response: string;
  compliant?: boolean | null;
  evidence?: string | null;
  owner?: string | null;
};

export type PipelineResult = {
  session_id: string;
  analysis: Analysis;
  classification?: DocumentClassification | null;
  gatekeeper?: TenderGatekeeperResult | null;
  analysis_status: AnalysisStatus;
  exported_files: string[];
  warnings: string[];
  errors: string[];
  detected_files: number;
  analyzed_files: number;
  output_dir?: string | null;
};

export type ExportFile = {
  file_name: string;
  size_bytes: number;
  format: string;
  available: boolean;
};

export type HealthResponse = {
  status: "ok" | string;
  service: string;
};

export type DirectAnalyzeOptions = {
  rawText?: string;
  analysisType?: string;
  provider?: string;
  model?: string;
  webSearchEnabled?: boolean;
  forceTenderAnalysis?: boolean;
};

export type DirectAnalyzeResponse = {
  success: boolean;
  session_id: string;
  documents_read: number;
  documents_total: number;
  analysis_status: AnalysisStatus;
  classification?: DocumentClassification | null;
  gatekeeper?: TenderGatekeeperResult | null;
  essential_report: GeneratedOutputs["essential_report"] | null;
  detailed_report: GeneratedOutputs["detailed_report"] | null;
  tender_analysis?: Record<string, unknown> | null;
  display_blocks: DisplayBlocks;
  exports: Record<string, string>;
  warnings: string[];
  errors: string[];
};

export type ResultsResponse = {
  success?: boolean;
  analysis: Analysis;
  classification?: DocumentClassification | null;
  essential_report?: GeneratedOutputs["essential_report"] | null;
  detailed_report?: GeneratedOutputs["detailed_report"] | null;
  tender_analysis?: Record<string, unknown> | null;
  display_blocks?: DisplayBlocks | null;
  warnings?: string[];
  errors?: string[];
};

const API_BASE = API_BASE_URL;
const DISPLAY_BLOCK_KEYS: Array<keyof DisplayBlocks> = [
  "classification_card",
  "summary_card",
  "executive_summary_card",
  "identification_card",
  "mandate_object_card",
  "important_dates_card",
  "mandatory_requirements_card",
  "technical_requirements_card",
  "administrative_requirements_card",
  "required_documents_card",
  "evaluation_criteria_card",
  "deliverables_card",
  "essential_card",
  "detailed_card",
  "risks_card",
  "missing_card",
  "missing_information_card",
  "recommendation_card",
  "questions_card",
  "detailed_analysis_card",
];

function appendOptional(data: FormData, key: string, value: string | boolean | undefined) {
  if (value === undefined || value === "") return;
  data.append(key, String(value));
}

function mergeDisplayBlocks(analysisBlocks?: DisplayBlocks | null, resultBlocks?: DisplayBlocks | null): DisplayBlocks | null {
  if (!analysisBlocks && !resultBlocks) return null;
  const merged: Partial<DisplayBlocks> = {};
  for (const key of DISPLAY_BLOCK_KEYS) {
    const analysisCard = analysisBlocks?.[key];
    const resultCard = resultBlocks?.[key];
    if (analysisCard ?? resultCard) {
      merged[key] = (analysisCard ?? resultCard) as never;
    }
  }
  return merged as DisplayBlocks;
}

function normalizeResultsResponse(response: ResultsResponse): ResultsResponse {
  const displayBlocks = mergeDisplayBlocks(response.analysis?.display_blocks, response.display_blocks);
  if (!displayBlocks) return response;
  return {
    ...response,
    display_blocks: displayBlocks,
    analysis: {
      ...response.analysis,
      display_blocks: displayBlocks,
    },
  };
}

export const api = {
  apiBase: API_BASE,
  health: () => request<HealthResponse>("/api/health", { cache: "no-store" }),
  ensureBackendAvailable: async () => {
    const health = await request<HealthResponse>("/api/health", { cache: "no-store" });
    if (health.status !== "ok") throw new ApiError(BACKEND_UNAVAILABLE_MESSAGE);
    return health;
  },
  settings: () => request<SettingsPayload>("/api/settings"),
  saveSettings: (payload: Record<string, unknown>) =>
    request<SettingsPayload>("/api/settings", { method: "PUT", body: JSON.stringify(payload) }),
  testSettings: (payload: Record<string, unknown>) =>
    request<{ ok: boolean; message: string }>("/api/settings/test", { method: "POST", body: JSON.stringify(payload) }),
  listCases: () => request<{ cases: CaseManifest[] }>("/api/cases"),
  createCase: (name: string, analysisType = "appel_d_offres") =>
    request<CaseManifest>("/api/cases", {
      method: "POST",
      body: JSON.stringify({ name, analysis_type: analysisType }),
    }),
  getCase: (caseId: string) => request<CaseManifest>(`/api/cases/${caseId}`),
  uploadDocuments: (caseId: string, files: File[]) => {
    const data = new FormData();
    files.forEach((file) => data.append("files", file));
    return request<CaseManifest>(`/api/cases/${caseId}/documents`, { method: "POST", body: data });
  },
  analyzeDocuments: (files: File[], options: DirectAnalyzeOptions = {}) => {
    const data = new FormData();
    files.forEach((file) => data.append("files", file));
    appendOptional(data, "raw_text", options.rawText);
    appendOptional(data, "analysis_type", options.analysisType);
    appendOptional(data, "provider", options.provider);
    appendOptional(data, "model", options.model);
    appendOptional(data, "web_search_enabled", options.webSearchEnabled);
    appendOptional(data, "force_tender_analysis", options.forceTenderAnalysis);
    return request<DirectAnalyzeResponse>("/api/analyze", { method: "POST", body: data });
  },
  addText: (caseId: string, text: string) =>
    request<CaseManifest>(`/api/cases/${caseId}/text`, { method: "POST", body: JSON.stringify({ text }) }),
  startAnalysis: (caseId: string, options: { forceTenderAnalysis?: boolean } = {}) =>
    request<{ status: string }>(`/api/cases/${caseId}/analysis/start`, {
      method: "POST",
      body: options.forceTenderAnalysis
        ? JSON.stringify({ force_tender_analysis: true })
        : undefined,
    }),
  cancelAnalysis: (caseId: string) => request<{ status: string }>(`/api/cases/${caseId}/analysis/cancel`, { method: "POST" }),
  analysisStatus: (caseId: string) => request<CaseManifest>(`/api/cases/${caseId}/analysis/status`),
  results: async (caseId: string) => normalizeResultsResponse(await request<ResultsResponse>(`/api/cases/${caseId}/results`)),
  compliance: (caseId: string) => request<{ rows: ComplianceRow[] }>(`/api/cases/${caseId}/compliance`),
  exports: (caseId: string) => request<{ files: ExportFile[]; output_dir: string }>(`/api/cases/${caseId}/exports`),
  exportUrl: (caseId: string, fileName: string) =>
    `${API_BASE}/api/cases/${caseId}/exports/${encodeURIComponent(fileName)}`,
};
