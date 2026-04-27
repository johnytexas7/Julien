import { ChangeEvent, DragEvent, FormEvent, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileJson,
  FileText,
  FileType2,
  FileUp,
  Play,
  UploadCloud,
  X,
} from "lucide-react";
import { useNavigate, useParams } from "react-router-dom";

import { Button } from "../../components/Button";
import { EmptyState } from "../../components/EmptyState";
import { Panel } from "../../components/Panel";
import { StatusPill } from "../../components/StatusPill";
import { Windmark } from "../../components/Windmark";
import type { Analysis, DisplayBlocks, DisplaySection, GeneratedOutputs } from "../../services/api/client";
import { api } from "../../services/api/client";

const allowedExtensions = [".pdf", ".docx", ".xlsx", ".csv", ".txt", ".zip"];

const exportTargets = [
  { label: "DOCX", fileName: "rapport_analyse.docx", icon: FileType2 },
  { label: "PDF", fileName: "rapport_julien_ia.pdf", icon: FileText },
  { label: "TXT", fileName: "rapport_analyse.txt", icon: FileText },
  { label: "JSON", fileName: "analyse_complete.json", icon: FileJson },
  { label: "ZIP", fileName: "livrables_julien_ia.zip", icon: FileUp },
];

type ResultDetail = {
  title: string;
  content: string;
};

export function WorkbenchPage() {
  const { caseId } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const activeCaseId = caseId && caseId !== "new" ? caseId : null;
  const [name, setName] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [rawText, setRawText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"essential" | "detail">("essential");
  const [detail, setDetail] = useState<ResultDetail | null>(null);

  const manifestQuery = useQuery({
    queryKey: ["case-status", activeCaseId],
    queryFn: () => api.analysisStatus(activeCaseId!),
    enabled: Boolean(activeCaseId),
    refetchInterval: (queryData) => {
      const status = queryData.state.data?.status;
      return status === "running" || status === "canceling" ? 1000 : false;
    },
  });

  const status = manifestQuery.data?.status;
  const canLoadResults = Boolean(activeCaseId && (status === "completed" || status === "completed_with_errors"));

  const resultsQuery = useQuery({
    queryKey: ["results", activeCaseId],
    queryFn: () => api.results(activeCaseId!),
    enabled: canLoadResults,
  });

  const exportsQuery = useQuery({
    queryKey: ["exports", activeCaseId],
    queryFn: () => api.exports(activeCaseId!),
    enabled: canLoadResults,
  });

  const manifestAnalysis = manifestQuery.data?.result?.analysis ?? null;
  const analysis = resultsQuery.data?.analysis ?? manifestAnalysis;
  const classification = analysis?.classification ?? manifestQuery.data?.result?.classification ?? null;
  const gatekeeper = analysis?.gatekeeper ?? manifestQuery.data?.result?.gatekeeper ?? null;
  const analysisStatus =
    analysis?.analysis_status ??
    manifestQuery.data?.result?.analysis_status ??
    gatekeeper?.analysis_status ??
    (analysis?.generated_outputs ? "analysis_generated" : null);
  const displayBlocks =
    analysis?.display_blocks ??
    resultsQuery.data?.display_blocks ??
    null;
  const outputs = useMemo(
    () => (analysis && analysisStatus === "analysis_generated" ? resolveOutputs(analysis, resultsQuery.data) : null),
    [analysis, analysisStatus, resultsQuery.data],
  );

  const start = useMutation({
    mutationFn: async (options: { forceTenderAnalysis?: boolean } = {}) => {
      setError(null);
      await api.ensureBackendAvailable();
      let id = activeCaseId;
      if (!id) {
        const created = await api.createCase(name || "Nouvelle analyse");
        id = created.id;
        localStorage.setItem("julien.currentCaseId", id);
      }
      console.info(`[Julien.IA] Démarrage analyse pour ${id}: ${files.length} fichier(s), texte=${Boolean(rawText.trim())}`);
      if (files.length) await api.uploadDocuments(id, files);
      if (rawText.trim()) await api.addText(id, rawText);
      await api.startAnalysis(id, { forceTenderAnalysis: options.forceTenderAnalysis });
      return id;
    },
    onSuccess: (id) => {
      setFiles([]);
      setRawText("");
      navigate(`/cases/${id}`);
      queryClient.invalidateQueries({ queryKey: ["case-status", id] });
    },
    onError: (err) => {
      console.error("[Julien.IA] Analyse impossible", err);
      setError((err as Error).message);
    },
  });

  function addFiles(nextFiles: FileList | File[]) {
    const incoming = Array.from(nextFiles);
    const valid = incoming.filter((file) => allowedExtensions.some((ext) => file.name.toLowerCase().endsWith(ext)));
    if (valid.length !== incoming.length) {
      setError("Certains fichiers ont été ignorés. Formats acceptés : PDF, DOCX, XLSX, CSV, TXT, ZIP.");
    }
    setFiles((current) => [...current, ...valid]);
  }

  function onDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    addFiles(event.dataTransfer.files);
  }

  function onFileInput(event: ChangeEvent<HTMLInputElement>) {
    if (event.target.files) addFiles(event.target.files);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const existingDocuments = manifestQuery.data?.documents.length ?? 0;
    if (!files.length && !rawText.trim() && !existingDocuments) {
      setError("Ajoutez au moins un document ou un texte brut.");
      return;
    }
    start.mutate({});
  }

  const progress = manifestQuery.data?.progress;
  const documentCount = (manifestQuery.data?.documents.length ?? 0) + files.length + (rawText.trim() ? 1 : 0);

  return (
    <form onSubmit={submit} className="space-y-8">
      <header className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <div className="mb-3 flex items-center gap-3 text-copper">
            <Windmark spinning={status === "running"} />
            <span className="text-sm text-muted">Analyseur local d’appels d’offres</span>
          </div>
          <h1 className="font-display text-5xl leading-tight">Julien.IA</h1>
          <p className="mt-3 max-w-2xl text-sm leading-6 text-muted">
            Déposez les documents, lancez l’analyse, lisez les livrables pertinents, puis exportez.
          </p>
        </div>
        {manifestQuery.data ? <StatusPill status={manifestQuery.data.status} /> : null}
      </header>

      <section id="documents" className="grid gap-5 lg:grid-cols-[1fr_360px]">
        <Panel className="space-y-5">
          <div className="flex items-center justify-between gap-4">
            <div>
              <p className="text-sm text-copper">Étape 1</p>
              <h2 className="font-display text-3xl">Documents</h2>
            </div>
            <p className="text-sm text-muted">{documentCount} élément(s)</p>
          </div>

          <label className="block">
            <span className="mb-2 block text-sm text-muted">Nom de l'analyse</span>
            <input className="field px-4 py-3" value={name} onChange={(event) => setName(event.target.value)} placeholder={manifestQuery.data?.name ?? "AO - Services 2026"} />
          </label>

          <label
            onDragOver={(event) => event.preventDefault()}
            onDrop={onDrop}
            className="grid min-h-56 cursor-pointer place-items-center rounded-lg border border-dashed border-linen/15 bg-ink-950/40 p-8 text-center transition hover:border-copper/50"
          >
            <input className="hidden" type="file" multiple onChange={onFileInput} accept=".pdf,.docx,.xlsx,.csv,.txt,.zip" />
            <div>
              <UploadCloud className="mx-auto mb-4 text-copper" size={34} />
              <p className="font-display text-2xl">Déposer les documents</p>
              <p className="mt-2 text-sm text-muted">PDF, DOCX, XLSX, CSV, TXT, ZIP ou texte brut.</p>
            </div>
          </label>

          <textarea className="field min-h-28 px-4 py-3" value={rawText} onChange={(event) => setRawText(event.target.value)} placeholder="Texte brut optionnel, extrait, addenda ou note de contexte." />

          <DocumentList manifestDocuments={manifestQuery.data?.documents ?? []} pendingFiles={files} hasRawText={Boolean(rawText.trim() || manifestQuery.data?.has_raw_text)} />
        </Panel>

        <Panel id="analyse" className="space-y-5">
          <div>
            <p className="text-sm text-copper">Étape 2</p>
            <h2 className="font-display text-3xl">Analyse</h2>
          </div>
          <div className="grid place-items-center rounded-lg bg-ink-950/50 p-6 text-center">
            <Windmark spinning={status === "running"} size="lg" showMast className="mx-auto mb-4 scale-150" />
            <p className="font-display text-5xl">{progress?.percent ?? 0}%</p>
            <p className="mt-3 text-sm leading-6 text-muted">{progress?.message ?? "Prêt à lancer l’analyse."}</p>
          </div>
          <div className="rounded-lg border border-linen/8 px-4 py-3 text-sm text-muted">
            <p>Documents lus: {progress?.documents_read ?? 0} / {progress?.documents_total || documentCount}</p>
            <p className="mt-1">Étape en cours: {stageLabel(progress?.current_step ?? progress?.stage ?? "preparation")}</p>
          </div>
          {error ? <p className="rounded-lg border border-red-400/20 bg-red-500/10 px-4 py-3 text-sm text-red-100">{error}</p> : null}
          {progress?.errors?.length ? <AlertList items={progress.errors} /> : null}
          <Button type="submit" variant="primary" icon={<Play size={18} />} disabled={status === "running" || start.isPending} className="w-full">
            {status === "running" || start.isPending ? "Analyse en cours..." : "Analyser les documents"}
          </Button>
        </Panel>
      </section>

      <Panel id="results" className="space-y-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="text-sm text-copper">Étape 3</p>
            <h2 className="font-display text-3xl">Résultats</h2>
          </div>
          {outputs ? <div className="flex rounded-lg border border-linen/8 bg-ink-950/50 p-1">
            <TabButton active={activeTab === "essential"} onClick={() => setActiveTab("essential")}>Essentiel</TabButton>
            <TabButton active={activeTab === "detail"} onClick={() => setActiveTab("detail")}>Détail</TabButton>
          </div> : null}
        </div>

        {analysisStatus && analysisStatus !== "analysis_generated" ? (
          <ClassificationNotice
            classification={classification}
            gatekeeper={gatekeeper}
            analysisStatus={analysisStatus}
            displayBlocks={displayBlocks}
            onForce={() => start.mutate({ forceTenderAnalysis: true })}
            canForce={analysisStatus === "document_a_valider"}
            running={start.isPending || status === "running"}
          />
        ) : null}

        {resultsQuery.isLoading && canLoadResults ? (
          <EmptyState title="Chargement des résultats">Lecture du rapport généré.</EmptyState>
        ) : null}

        {resultsQuery.isError ? (
          <AlertList items={[(resultsQuery.error as Error).message]} />
        ) : null}

        {displayBlocks?.classification_card && analysisStatus === "analysis_generated" ? (
          <DisplayClassificationCard card={displayBlocks.classification_card} />
        ) : null}

        {!outputs && !resultsQuery.isLoading && !resultsQuery.isError && (!analysisStatus || analysisStatus === "analysis_generated") ? (
          <EmptyState title="Aucun résultat pour l’instant">
            Lancez l’analyse pour afficher les cartes d’analyse et le rapport détaillé.
          </EmptyState>
        ) : null}
        {outputs && activeTab === "essential" ? <EssentialView outputs={outputs} displayBlocks={displayBlocks} onOpenDetail={setDetail} /> : null}
        {outputs && activeTab === "detail" ? <DetailView outputs={outputs} displayBlocks={displayBlocks} onOpenDetail={setDetail} /> : null}
      </Panel>

      <Panel id="exports" className="space-y-5">
        <div>
          <p className="text-sm text-copper">Étape 4</p>
          <h2 className="font-display text-3xl">Export</h2>
        </div>
        <div className="grid gap-3 md:grid-cols-5">
          {exportTargets.map((target) => (
            <ExportButton key={target.fileName} caseId={activeCaseId} fileName={target.fileName} label={target.label} icon={target.icon} available={Boolean(exportsQuery.data?.files.some((file) => file.file_name === target.fileName))} />
          ))}
        </div>
        {exportsQuery.data?.output_dir ? <p className="text-xs text-muted">{exportsQuery.data.output_dir}</p> : null}
      </Panel>
      {detail ? <ResultDetailDialog detail={detail} onClose={() => setDetail(null)} /> : null}
    </form>
  );
}

function DocumentList({ manifestDocuments, pendingFiles, hasRawText }: { manifestDocuments: Array<{ file_name: string; size_bytes: number }>; pendingFiles: File[]; hasRawText: boolean }) {
  const rows = [
    ...manifestDocuments.map((file) => ({ name: file.file_name, size: file.size_bytes, status: "Prêt" })),
    ...pendingFiles.map((file) => ({ name: file.name, size: file.size, status: "À envoyer" })),
  ];
  if (!rows.length && !hasRawText) return <p className="text-sm text-muted">Aucun document déposé.</p>;
  return (
    <div className="divide-y divide-linen/8 rounded-lg border border-linen/8">
      {rows.map((file, index) => (
        <div key={`${file.name}-${index}`} className="flex items-center justify-between gap-4 px-4 py-3 text-sm">
          <span className="min-w-0 truncate text-linen">{file.name}</span>
          <span className="shrink-0 text-muted">{Math.ceil(file.size / 1024)} Ko | {file.status}</span>
        </div>
      ))}
      {hasRawText ? <div className="px-4 py-3 text-sm text-muted">Texte brut ajouté</div> : null}
    </div>
  );
}

function ClassificationNotice({
  classification,
  gatekeeper,
  analysisStatus,
  displayBlocks,
  onForce,
  canForce,
  running,
}: {
  classification: Analysis["classification"];
  gatekeeper: Analysis["gatekeeper"];
  analysisStatus: Analysis["analysis_status"];
  displayBlocks: DisplayBlocks | null;
  onForce: () => void;
  canForce: boolean;
  running: boolean;
}) {
  const isNonCompatible = analysisStatus === "document_non_pertinent";
  const card = displayBlocks?.classification_card;
  const essentialItems = displayBlocks?.essential_card?.items ?? [];
  const detailSections = displayBlocks?.detailed_analysis_card?.sections ?? displayBlocks?.detailed_card?.sections ?? [];
  const statusCards = [
    displayBlocks?.important_dates_card,
    displayBlocks?.mandatory_requirements_card,
    displayBlocks?.technical_requirements_card,
    displayBlocks?.administrative_requirements_card,
    displayBlocks?.required_documents_card,
    displayBlocks?.evaluation_criteria_card,
    displayBlocks?.deliverables_card,
    displayBlocks?.risks_card,
    displayBlocks?.missing_information_card ?? displayBlocks?.missing_card,
    displayBlocks?.questions_card,
  ].filter((block): block is NonNullable<typeof block> => Boolean(block));
  const recommendationCard = displayBlocks?.recommendation_card;
  const recommendationItems = recommendationCard
    ? [recommendationCard.preview, ...(recommendationCard.items ?? []), ...(recommendationCard.details ?? [])]
    : [];
  return (
    <section className="space-y-5 rounded-lg border border-copper/25 bg-copper/10 p-5">
      <div>
        <div className="mb-4 flex items-center gap-2 text-copper">
          <AlertTriangle size={18} />
          <span className="text-sm">{isNonCompatible ? "Document non pertinent" : "Document à valider"}</span>
        </div>
        <h3 className="font-display text-3xl">
          {isNonCompatible
            ? "Document non pertinent pour une analyse d’appel d’offres"
            : "Document à valider avant analyse d’appel d’offres"}
        </h3>
        <p className="mt-3 text-sm leading-6 text-muted">
          {card?.summary ||
            gatekeeper?.message ||
            "Julien.IA a lu le document, mais il ne semble pas contenir assez de signaux contractuels pour lancer une analyse spécialisée."}
        </p>
        {classification ? (
          <div className="mt-4 grid gap-3 text-sm md:grid-cols-2">
            <InfoRow label="Type détecté" value={classification.document_type} />
            <InfoRow label="Confiance" value={`${Math.round(classification.confidence * 100)} %`} />
            <InfoRow label="Raison" value={classification.reason} wide />
            <InfoRow label="Résumé court" value={classification.short_content_summary || card?.summary || "Information absente"} wide />
            <InfoRow label="Signaux détectés" value={classification.detected_signals.join(", ") || "Aucun"} wide />
          </div>
        ) : null}
      </div>

      {essentialItems.length ? (
        <ReportBlock title={displayBlocks?.essential_card?.title ?? "Résumé"} items={essentialItems} />
      ) : null}

      {detailSections.length ? (
        <DisplaySections title={displayBlocks?.detailed_analysis_card?.title ?? displayBlocks?.detailed_card?.title ?? "Lecture du document"} sections={detailSections} />
      ) : null}

      {statusCards.length || recommendationCard ? (
        <div className="grid gap-5 lg:grid-cols-2">
          {statusCards.map((block) => (
            <ReportBlock key={block.title} title={block.title} items={block.items} />
          ))}
          {recommendationCard ? (
            <ReportBlock
              title={recommendationCard.title ?? "Recommandation"}
              items={recommendationItems}
              fullText={recommendationCard.full_text}
            />
          ) : null}
        </div>
      ) : null}

      {canForce ? (
        <div>
          <Button type="button" icon={<Play size={18} />} onClick={onForce} disabled={running}>
            {running ? "Analyse en cours..." : "Analyser quand même"}
          </Button>
        </div>
      ) : null}
    </section>
  );
}

function InfoRow({ label, value, wide = false }: { label: string; value: string; wide?: boolean }) {
  return (
    <div className={wide ? "md:col-span-2" : undefined}>
      <p className="text-xs uppercase text-copper">{label}</p>
      <p className="mt-1 leading-6 text-linen">{value}</p>
    </div>
  );
}

function DisplayClassificationCard({ card }: { card: DisplayBlocks["classification_card"] }) {
  return (
    <section className="rounded-lg border border-linen/8 bg-ink-950/35 p-4">
      <div className="mb-3 flex items-center gap-2 text-copper">
        <CheckCircle2 size={18} />
        <span className="text-sm">{card.status}</span>
      </div>
      <h3 className="font-display text-2xl">{card.title}</h3>
      <p className="mt-3 text-sm leading-6 text-muted">{card.summary || "Information absente"}</p>
      {card.details?.length ? (
        <div className="mt-3 space-y-2 text-sm leading-6 text-muted">
          {card.details.map((detail, index) => (
            <p key={`${card.title}-${index}`}>{detail}</p>
          ))}
        </div>
      ) : null}
    </section>
  );
}

function DisplaySections({
  title,
  sections,
  onOpenDetail,
}: {
  title: string;
  sections: DisplaySection[];
  onOpenDetail?: (detail: ResultDetail) => void;
}) {
  const visibleSections = sections.filter((section) => toDisplayList([section.body, ...(section.items ?? [])]).length);
  if (!visibleSections.length) return null;
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      {visibleSections.map((section, index) => (
        <ReportBlock
          key={`${title}-${section.title}-${index}`}
          title={section.title || title}
          items={[section.body, ...(section.items ?? [])]}
          onOpenDetail={onOpenDetail}
        />
      ))}
    </div>
  );
}

function stageLabel(value: string) {
  const labels: Record<string, string> = {
    preparation: "Préparation",
    ingestion: "Ingestion",
    extraction: "Extraction",
    configuration_ia: "Configuration IA",
    classification: "Vérification du type de document",
    analyse: "Analyse",
    conformite: "Conformité",
    exports: "Exports",
    termine: "Terminé",
    analysis_generated: "Analyse générée",
    document_non_pertinent: "Document non pertinent",
    document_a_valider: "Document à valider",
  };
  return labels[value] ?? value;
}

function TabButton({ active, onClick, children }: { active: boolean; onClick: () => void; children: string }) {
  return (
    <button type="button" className={`rounded-md px-3 py-2 text-sm transition ${active ? "bg-linen text-ink-950" : "text-muted hover:text-linen"}`} onClick={onClick}>
      {children}
    </button>
  );
}

function EssentialView({
  outputs,
  displayBlocks,
  onOpenDetail,
}: {
  outputs: GeneratedOutputs;
  displayBlocks: DisplayBlocks | null;
  onOpenDetail: (detail: ResultDetail) => void;
}) {
  const report = outputs.essential_report;
  const summaryCard = displayBlocks?.executive_summary_card ?? displayBlocks?.summary_card;
  const missingCard = displayBlocks?.missing_information_card ?? displayBlocks?.missing_card;
  const cards = [
    {
      title: summaryCard?.title ?? "Résumé exécutif",
      items: [report.title, summaryCard?.preview ?? report.need_summary, report.requested_work],
      fullText: summaryCard?.full_text ?? [report.title, report.need_summary, report.requested_work].filter(Boolean).join("\n\n"),
    },
    {
      title: displayBlocks?.identification_card?.title ?? "Identification de l'appel d'offres",
      items: displayBlocks?.identification_card?.items ?? [],
    },
    {
      title: displayBlocks?.mandate_object_card?.title ?? "Objet du mandat",
      items: [displayBlocks?.mandate_object_card?.preview ?? report.requested_work],
      fullText: displayBlocks?.mandate_object_card?.full_text,
    },
    {
      title: displayBlocks?.important_dates_card?.title ?? "Dates importantes",
      items: displayBlocks?.important_dates_card?.items ?? report.important_dates,
    },
    {
      title: displayBlocks?.mandatory_requirements_card?.title ?? "Exigences obligatoires",
      items: displayBlocks?.mandatory_requirements_card?.items ?? report.mandatory_requirements,
    },
    {
      title: displayBlocks?.technical_requirements_card?.title ?? "Exigences techniques",
      items: displayBlocks?.technical_requirements_card?.items ?? [],
    },
    {
      title: displayBlocks?.administrative_requirements_card?.title ?? "Exigences administratives",
      items: displayBlocks?.administrative_requirements_card?.items ?? [],
    },
    {
      title: displayBlocks?.required_documents_card?.title ?? "Documents requis",
      items: displayBlocks?.required_documents_card?.items ?? report.required_documents,
    },
    {
      title: displayBlocks?.evaluation_criteria_card?.title ?? "Critères d'évaluation",
      items: displayBlocks?.evaluation_criteria_card?.items ?? [],
    },
    {
      title: displayBlocks?.deliverables_card?.title ?? "Livrables attendus",
      items: displayBlocks?.deliverables_card?.items ?? [],
    },
    {
      title: displayBlocks?.risks_card?.title ?? "Risques",
      items: displayBlocks?.risks_card?.items ?? report.major_risks,
    },
    {
      title: missingCard?.title ?? "Informations manquantes",
      items: missingCard?.items ?? report.points_to_confirm,
    },
    {
      title: displayBlocks?.questions_card?.title ?? "Questions à poser",
      items: displayBlocks?.questions_card?.items ?? [],
    },
  ];

  return (
    <div className="grid gap-5 lg:grid-cols-2">
      {cards.map((card) => (
        <ReportBlock
          key={card.title}
          title={card.title}
          items={card.items}
          fullText={card.fullText}
          onOpenDetail={onOpenDetail}
        />
      ))}
    </div>
  );

}
function DetailView({
  outputs,
  displayBlocks,
  onOpenDetail,
}: {
  outputs: GeneratedOutputs;
  displayBlocks: DisplayBlocks | null;
  onOpenDetail: (detail: ResultDetail) => void;
}) {
  const detailCard = displayBlocks?.detailed_analysis_card ?? displayBlocks?.detailed_card;
  if (detailCard?.sections?.length) {
    return <DisplaySections title={detailCard.title} sections={detailCard.sections} onOpenDetail={onOpenDetail} />;
  }
  const report = outputs.detailed_report;
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <ReportBlock title="Résumé exécutif" items={[report.executive_summary]} onOpenDetail={onOpenDetail} />
      <ReportBlock title="Analyse de faisabilité" items={[report.feasibility_analysis]} onOpenDetail={onOpenDetail} />
      <ReportBlock title="Analyse détaillée" items={[report.full_analysis]} fullText={report.full_analysis} onOpenDetail={onOpenDetail} />
      <ReportBlock title="Spécifications techniques" items={report.technical_specifications} onOpenDetail={onOpenDetail} />
      <ReportBlock title="Exigences administratives" items={report.administrative_requirements} onOpenDetail={onOpenDetail} />
      <ReportBlock title="Exigences contractuelles" items={report.contractual_requirements} onOpenDetail={onOpenDetail} />
      <ReportBlock title="Exigences de conformité" items={report.compliance_requirements} onOpenDetail={onOpenDetail} />
      <ReportBlock title="Livrables attendus" items={report.expected_deliverables} onOpenDetail={onOpenDetail} />
      <ReportBlock title="Échéancier" items={report.schedule} onOpenDetail={onOpenDetail} />
      <ReportBlock title="Risques" items={report.risks} onOpenDetail={onOpenDetail} />
      <ReportBlock title="Informations manquantes" items={report.missing_information} onOpenDetail={onOpenDetail} />
      <ReportBlock title="Recommandations" items={report.recommendations} onOpenDetail={onOpenDetail} />
    </div>
  );

}

function ReportBlock({
  title,
  items,
  fullText,
  onOpenDetail,
}: {
  title: string;
  items: unknown[];
  fullText?: string | null;
  onOpenDetail?: (detail: ResultDetail) => void;
}) {
  const safeItems = toDisplayList(items);
  const resolvedItems = safeItems.length ? safeItems : ["Non trouvé dans les documents soumis."];
  const detailText = (fullText && fullText.trim()) || resolvedItems.join("\n\n");
  const totalLength = detailText.length;
  const shouldCollapse = totalLength > 360 || resolvedItems.length > 5;
  const previewItems = shouldCollapse ? collapsePreviewItems(resolvedItems) : resolvedItems;
  return (
    <section className="result-card rounded-lg border border-linen/8 bg-ink-950/35 p-4">
      <div className="flex items-start justify-between gap-3">
        <h3 className="font-display text-2xl">{title}</h3>
        {shouldCollapse && onOpenDetail ? (
          <button
            type="button"
            className="shrink-0 text-xs text-copper transition hover:text-linen"
            onClick={() => onOpenDetail({ title, content: detailText })}
          >
            Ouvrir le détail
          </button>
        ) : null}
      </div>
      <div className="mt-3 space-y-2 text-sm leading-6 text-muted">
        {previewItems.map((item, index) => (
          <p key={`${title}-${index}`}>{item}</p>
        ))}
      </div>
    </section>
  );
}

function collapsePreviewItems(items: string[]): string[] {
  if (!items.length) return ["Non trouvé dans les documents soumis."];
  const [first, second] = items;
  const preview = [truncateText(first, 220)];
  if (second) preview.push(truncateText(second, 160));
  if (items.length > preview.length) preview.push(`${items.length - preview.length} autre(s) élément(s) à consulter.`);
  return preview;
}

function truncateText(value: string, limit: number) {
  const clean = value.split(/\s+/).join(" ");
  if (clean.length <= limit) return clean;
  return `${clean.slice(0, limit - 1).trim()}…`;
}

function toDisplayList(value: unknown): string[] {
  const values = Array.isArray(value) ? value : [value];
  return values
    .flatMap((item) => {
      const text = toDisplayText(item);
      return text ? [text] : [];
    })
    .filter((item, index, all) => all.indexOf(item) === index);
}

function toDisplayText(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value.trim();
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  if (Array.isArray(value)) return toDisplayList(value).join(", ");
  if (typeof value === "object") {
    const record = value as Record<string, unknown>;
    const preferred = ["description", "requirement", "title", "label", "message", "reason", "summary"];
    for (const key of preferred) {
      const text = toDisplayText(record[key]);
      if (text) return text;
    }
    const item = toDisplayText(record.item);
    const reason = toDisplayText(record.reason);
    if (item && reason) return `${item}: ${reason}`;
    const entries = Object.entries(record)
      .map(([key, itemValue]) => {
        const text = toDisplayText(itemValue);
        return text ? `${humanizeKey(key)}: ${text}` : "";
      })
      .filter(Boolean);
    return entries.slice(0, 4).join(" | ");
  }
  return "";
}

function humanizeKey(value: string) {
  return value.replace(/_/g, " ");
}

function DecisionCard({
  decision,
  recommendation,
  details = [],
  fullText,
  onOpenDetail,
}: {
  decision: string;
  recommendation: string;
  details?: string[];
  fullText?: string | null;
  onOpenDetail?: (detail: ResultDetail) => void;
}) {
  const detailText = (fullText && fullText.trim()) || [decision, recommendation, ...details].filter(Boolean).join("\n\n");
  const shouldCollapse = detailText.length > 320 || details.length > 3;
  return (
    <section className="rounded-lg border border-copper/25 bg-copper/10 p-4">
      <div className="mb-3 flex items-center justify-between gap-3 text-copper">
        <div className="flex items-center gap-2">
          <CheckCircle2 size={18} />
          <span className="text-sm">Recommandation</span>
        </div>
        {shouldCollapse && onOpenDetail ? (
          <button
            type="button"
            className="text-xs transition hover:text-linen"
            onClick={() => onOpenDetail({ title: "Recommandation", content: detailText })}
          >
            Ouvrir le détail
          </button>
        ) : null}
      </div>
      <p className="font-display text-4xl text-linen">{decision}</p>
      <p className="mt-3 text-sm leading-6 text-muted">{recommendation}</p>
      {details.length ? (
        <div className="mt-3 space-y-1 text-xs leading-5 text-muted">
          {details.slice(0, 3).map((item, index) => (
            <p key={`recommendation-${index}`}>{item}</p>
          ))}
        </div>
      ) : null}
    </section>
  );

}

function ResultDetailDialog({ detail, onClose }: { detail: ResultDetail; onClose: () => void }) {
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-ink-950/82 px-4 py-8 backdrop-blur-sm">
      <section
        role="dialog"
        aria-modal="true"
        aria-label={detail.title}
        className="max-h-[82vh] w-full max-w-3xl overflow-hidden rounded-lg border border-linen/10 bg-ink-900 shadow-2xl"
      >
        <div className="flex items-center justify-between gap-4 border-b border-linen/8 px-5 py-4">
          <h3 className="font-display text-3xl">{detail.title}</h3>
          <button
            type="button"
            className="grid h-9 w-9 place-items-center rounded-md text-muted transition hover:bg-linen/8 hover:text-linen"
            onClick={onClose}
            aria-label="Fermer le détail"
          >
            <X size={18} />
          </button>
        </div>
        <div className="max-h-[68vh] overflow-auto break-words px-5 py-4 text-sm leading-7 text-muted">
          {detail.content.split(/\n{2,}/).map((paragraph, index) => (
            <p key={`detail-${index}`} className="mb-4 whitespace-pre-wrap break-words last:mb-0">
              {paragraph}
            </p>
          ))}
        </div>
      </section>
    </div>
  );
}

function AlertList({ items }: { items: string[] }) {
  return (
    <div className="space-y-2">
      {items.map((item, index) => (
        <p key={`${item}-${index}`} className="flex gap-2 rounded-lg border border-red-400/20 bg-red-500/10 px-3 py-2 text-sm text-red-100">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" />
          {item}
        </p>
      ))}
    </div>
  );
}

function ExportButton({ caseId, fileName, label, icon: Icon, available }: { caseId: string | null; fileName: string; label: string; icon: typeof Download; available: boolean }) {
  const content = (
    <Button type="button" icon={<Icon size={18} />} disabled={!caseId || !available} className="w-full">
      {label}
    </Button>
  );
  if (!caseId || !available) return content;
  return <a href={api.exportUrl(caseId, fileName)}>{content}</a>;
}

function resolveOutputs(analysis: Analysis, response?: { essential_report?: GeneratedOutputs["essential_report"] | null; detailed_report?: GeneratedOutputs["detailed_report"] | null } | null): GeneratedOutputs {
  if (analysis.generated_outputs) return analysis.generated_outputs;
  if (response?.essential_report && response.detailed_report) {
    return {
      essential_report: response.essential_report,
      detailed_report: response.detailed_report,
    };
  }
  return ensureOutputs(analysis);
}

function ensureOutputs(analysis: Analysis): GeneratedOutputs {
  if (analysis.generated_outputs) return analysis.generated_outputs;
  const summary = analysis.project_summary ?? {
    title: null,
    scope: null,
    short_summary: "Information absente",
    executive_summary: "Information absente",
    detailed_summary: "Information absente",
    critical_points: [],
    dossier_type: "inconnu",
  };
  const recommendation = analysis.go_no_go_recommendation ?? {
    decision: "Analyse impossible parce que les informations sont insuffisantes",
    justification: "Information absente",
    strengths: [],
    weaknesses: [],
    risks: [],
    missing_information: [],
    confidence: "low",
  };
  const deadlines = analysis.deadlines ?? [];
  const mandatoryRequirements = analysis.mandatory_requirements ?? [];
  const deliverables = analysis.deliverables ?? [];
  const risks = analysis.risks ?? [];
  const missingInformation = analysis.missing_information ?? [];
  const keyRequirements = analysis.key_requirements ?? [];
  const complianceMatrix = analysis.compliance_matrix ?? [];
  return {
    essential_report: {
      title: summary.title,
      need_summary: summary.short_summary,
      requested_work: summary.scope ?? summary.executive_summary,
      important_dates: deadlines.map((deadline) => `${deadline.label}: ${deadline.date ?? "Non trouvé dans les documents soumis."} ${deadline.time ?? ""}`.trim()),
      mandatory_requirements: mandatoryRequirements.map((item) => item.description),
      required_documents: deliverables.map((item) => item.description),
      major_risks: risks.map((risk) => `${risk.title}: ${risk.description}`),
      points_to_confirm: missingInformation.map((item) => `${item.item}: ${item.reason}`),
      simple_recommendation: recommendation.justification,
      proposed_decision: recommendation.decision,
    },
    detailed_report: {
      executive_summary: summary.executive_summary,
      full_analysis: summary.detailed_summary,
      technical_specifications: keyRequirements.map((item) => item.description),
      administrative_requirements: mandatoryRequirements.map((item) => item.description),
      contractual_requirements: ["Non trouvé dans les documents soumis."],
      compliance_requirements: complianceMatrix.map((row) => row.requirement),
      expected_deliverables: deliverables.map((item) => item.description),
      schedule: deadlines.map((deadline) => `${deadline.label}: ${deadline.date ?? "Non trouvé dans les documents soumis."} ${deadline.time ?? ""}`.trim()),
      risks: risks.map((risk) => `${risk.title}: ${risk.description}`),
      missing_information: missingInformation.map((item) => `${item.item}: ${item.reason}`),
      assumptions: missingInformation.map((item) => `${item.item}: ${item.reason}`),
      feasibility_analysis: recommendation.justification,
      recommendations: [recommendation.justification],
      compliance_grid: complianceMatrix,
    },
  };
}
