import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StrictMode } from "react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";
import { SplashScreen, SPLASH_DURATION_MS, SPLASH_REDUCED_MOTION_MS, SPLASH_STORAGE_KEY } from "./components/SplashScreen";
import { BACKEND_UNAVAILABLE_MESSAGE } from "./lib/apiClient";

function manifest(overrides: Record<string, unknown> = {}) {
  return {
    id: "case-1",
    name: "AO test",
    analysis_type: "appel_d_offres",
    status: "draft",
    created_at: "2026-04-25T12:00:00Z",
    updated_at: "2026-04-25T12:00:00Z",
    documents: [],
    has_raw_text: false,
    result: null,
    progress: {
      stage: "draft",
      percent: 0,
      documents_total: 0,
      documents_read: 0,
      log: [],
      warnings: [],
      errors: [],
    },
    ...overrides,
  };
}

function withQaNoSplash(entries: string[]) {
  return entries.map((entry) => {
    if (entry.includes("splash=1") || entry.includes("nosplash=1")) return entry;
    const [pathAndSearch, hash = ""] = entry.split("#");
    const separator = pathAndSearch.includes("?") ? "&" : "?";
    return `${pathAndSearch}${separator}nosplash=1${hash ? `#${hash}` : ""}`;
  });
}

function renderApp(initialEntries = ["/"], options: { showSplash?: boolean; skipStorageSetup?: boolean } = {}) {
  if (!options.skipStorageSetup) {
    if (options.showSplash) {
      sessionStorage.removeItem(SPLASH_STORAGE_KEY);
    } else {
      sessionStorage.setItem(SPLASH_STORAGE_KEY, "1");
    }
  }
  const entries = options.showSplash || options.skipStorageSetup ? initialEntries : withQaNoSplash(initialEntries);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={entries}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("App", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        if (url.includes("/api/cases")) {
          return Response.json({ cases: [] });
        }
        if (url.includes("/api/settings")) {
          return Response.json({ provider: "mock", temperature: 0.2, max_tokens: 6000, web_search_enabled: false, providers: ["mock"] });
        }
        return Response.json({ status: "ok" });
      }),
    );
  });

  afterEach(() => {
    cleanup();
    vi.useRealTimers();
    vi.restoreAllMocks();
    localStorage.clear();
    sessionStorage.clear();
    vi.unstubAllGlobals();
  });

  it("renders the local premium shell", async () => {
    renderApp();

    expect(screen.getAllByText("Julien.IA")[0]).toBeInTheDocument();
    expect((await screen.findAllByText("Analyser les documents"))[0]).toBeInTheDocument();
    expect(screen.getByText("Analyseur local d’appels d’offres")).toBeInTheDocument();
    expect(screen.getByText("Déposer les documents")).toBeInTheDocument();
  });

  it("does not persist an entered API key unless the user explicitly opts in", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/settings") && init?.method === "PUT") {
        return Response.json({ provider: "openai", model: "gpt-4.1", temperature: 0.2, max_tokens: 6000, web_search_enabled: false, api_key_configured: false, providers: ["mock", "openai"] });
      }
      if (url.endsWith("/api/settings")) {
        return Response.json({ provider: "openai", model: "gpt-4.1", temperature: 0.2, max_tokens: 6000, web_search_enabled: false, api_key_configured: false, providers: ["mock", "openai"] });
      }
      return Response.json({ status: "ok" });
    });
    vi.stubGlobal("fetch", fetchMock);

    renderApp(["/settings"]);

    await userEvent.type(await screen.findByLabelText(/clé api/i), "sk-test-local");
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/api/settings"), expect.objectContaining({ method: "PUT" })));
    const putCall = fetchMock.mock.calls.find(([input, init]) => String(input).endsWith("/api/settings") && init?.method === "PUT");
    expect(JSON.parse(String(putCall?.[1]?.body))).toMatchObject({
      api_key: "sk-test-local",
      persist_api_key: false,
    });
  });

  it("uploads a text file with the files FormData field before starting analysis", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/health")) {
        return Response.json({ status: "ok", service: "Julien.IA backend" });
      }
      if (url.endsWith("/api/cases") && init?.method === "POST") {
        return Response.json(manifest());
      }
      if (url.endsWith("/api/cases/case-1/documents")) {
        return Response.json(
          manifest({
            documents: [{ id: "doc-1", file_name: "appel-offres.txt", size_bytes: 30, kind: "text", status: "ready", uploaded_at: "2026-04-25T12:00:00Z" }],
            progress: { ...manifest().progress, documents_total: 1 },
          }),
        );
      }
      if (url.endsWith("/api/cases/case-1/analysis/start")) {
        return Response.json({ status: "started" });
      }
      if (url.endsWith("/api/cases/case-1/analysis/status")) {
        return Response.json(
          manifest({
            documents: [{ id: "doc-1", file_name: "appel-offres.txt", size_bytes: 30, kind: "text", status: "ready", uploaded_at: "2026-04-25T12:00:00Z" }],
            progress: { ...manifest().progress, documents_total: 1 },
          }),
        );
      }
      return Response.json({ cases: [] });
    });
    vi.stubGlobal("fetch", fetchMock);

    const { container } = renderApp();
    const fileInput = container.querySelector('input[type="file"]') as HTMLInputElement;

    await userEvent.upload(fileInput, new File(["APPEL D'OFFRES"], "appel-offres.txt", { type: "text/plain" }));
    await userEvent.click(screen.getByRole("button", { name: "Analyser les documents" }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/api/cases/case-1/analysis/start"), expect.any(Object)));

    const uploadCall = fetchMock.mock.calls.find(([input]) => String(input).endsWith("/api/cases/case-1/documents"));
    expect(uploadCall).toBeDefined();
    const body = uploadCall?.[1]?.body;
    expect(body).toBeInstanceOf(FormData);
    expect((body as FormData).getAll("files")).toHaveLength(1);
  });

  it("shows a clear message when the backend is closed", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        if (String(input).endsWith("/api/health")) throw new TypeError("Failed to fetch");
        return Response.json({});
      }),
    );

    const { container } = renderApp();
    const fileInput = container.querySelector('input[type="file"]') as HTMLInputElement;

    await userEvent.upload(fileInput, new File(["APPEL D'OFFRES"], "appel-offres.txt", { type: "text/plain" }));
    await userEvent.click(screen.getByRole("button", { name: "Analyser les documents" }));

    expect(await screen.findByText(BACKEND_UNAVAILABLE_MESSAGE)).toBeInTheDocument();
    expect(screen.queryByText(/failed to fetch/i)).not.toBeInTheDocument();
  });

  it("shows the non-compatible document card instead of result tabs", async () => {
    const nonTenderAnalysis = {
      analysis_status: "document_non_pertinent",
      classification: {
        document_type: "document_non_pertinent",
        is_tender_related: false,
        confidence: 0.92,
        reason: "Documentation Claude sans mandat commercial.",
        detected_signals: ["guide d’utilisation IA"],
        missing_signals: ["appel d’offres ou soumission"],
      },
      gatekeeper: {
        analysis_status: "document_non_pertinent",
        can_analyze: false,
        requires_user_confirmation: false,
        message: "Le document soumis ne semble pas être un appel d’offres, une soumission ou un document contractuel pertinent.",
        reason: "Documentation Claude sans mandat commercial.",
        forced: false,
      },
      project_summary: {},
      document_inventory: [],
      mandatory_requirements: [],
      key_requirements: [],
      evaluation_criteria: [],
      deadlines: [],
      deliverables: [],
      risks: [],
      missing_information: [],
      compliance_matrix: [],
      go_no_go_recommendation: {},
      confidence_score: {},
      generated_outputs: null,
      display_blocks: {
        classification_card: {
          title: "Classification du document",
          summary: "Document non pertinent.",
          status: "document_non_pertinent",
          details: [],
        },
        summary_card: {
          title: "Résumé",
          preview: "Résumé court du document non pertinent.",
          full_text: "Résumé court du document non pertinent.",
          items: ["Résumé court du document non pertinent."],
        },
        important_dates_card: {
          title: "Dates importantes",
          items: ["Non trouvé dans les documents soumis."],
        },
        mandatory_requirements_card: {
          title: "Exigences obligatoires",
          items: ["Non trouvé dans les documents soumis."],
        },
        required_documents_card: {
          title: "Documents requis",
          items: ["Document non pertinent pour une analyse d'appel d'offres."],
        },
        risks_card: {
          title: "Risques",
          items: ["Aucun risque commercial analysé."],
        },
        missing_information_card: {
          title: "Informations manquantes",
          items: ["appel d'offres ou soumission"],
        },
        recommendation_card: {
          title: "Recommandation",
          preview: "Aucune soumission ne doit être générée.",
          full_text: "Aucune soumission ne doit être générée.",
          items: ["Aucune soumission ne doit être générée."],
        },
        essential_card: { title: "Rapport essentiel", items: ["Document non pertinent."] },
        detailed_card: { title: "Lecture du document", sections: [] },
      },
    };
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/cases/case-1/analysis/status")) {
          return Response.json(
            manifest({
              status: "completed",
              result: {
                analysis_status: "document_non_pertinent",
                classification: nonTenderAnalysis.classification,
                gatekeeper: nonTenderAnalysis.gatekeeper,
              },
            }),
          );
        }
        if (url.endsWith("/api/cases/case-1/results")) {
          return Response.json({ analysis: nonTenderAnalysis });
        }
        if (url.endsWith("/api/cases/case-1/exports")) {
          return Response.json({ files: [], output_dir: "" });
        }
        return Response.json({ status: "ok" });
      }),
    );

    renderApp(["/cases/case-1"]);

    expect(await screen.findByText(/Document non pertinent pour une analyse d.?appel d.?offres/)).toBeInTheDocument();
    expect(await screen.findByText("Dates importantes")).toBeInTheDocument();
    expect(screen.getByText("Exigences obligatoires")).toBeInTheDocument();
    expect(screen.getByText("Documents requis")).toBeInTheDocument();
    expect(screen.getByText("Risques")).toBeInTheDocument();
    expect(screen.getByText("Informations manquantes")).toBeInTheDocument();
    expect(screen.getByText("Recommandation")).toBeInTheDocument();
    expect(screen.getAllByText("Non trouvé dans les documents soumis.").length).toBeGreaterThan(0);
    expect(screen.queryByText("Essentiel")).not.toBeInTheDocument();
    expect(screen.queryByText("Soumission")).not.toBeInTheDocument();
  });

  it("renders generated outputs from an older manifest without analysis_status", async () => {
    const generatedAnalysis = {
      generated_outputs: {
        essential_report: {
          title: "Services électriques",
          need_summary: "Travaux électriques.",
          requested_work: "Installer et vérifier.",
          important_dates: ["Date de dépôt: 15 mai 2026"],
          mandatory_requirements: ["Assurance responsabilité obligatoire"],
          required_documents: ["Soumission financière requise"],
          major_risks: ["Délai court"],
          points_to_confirm: ["Prix final"],
          simple_recommendation: "Répondre sous condition.",
          proposed_decision: "Répondre sous condition",
        },
        detailed_report: {
          executive_summary: "Résumé.",
          full_analysis: "Analyse complète.",
          technical_specifications: [],
          administrative_requirements: [],
          contractual_requirements: [],
          compliance_requirements: [],
          expected_deliverables: [],
          schedule: [],
          risks: [],
          missing_information: [],
          assumptions: [],
          feasibility_analysis: "Faisable.",
          recommendations: [],
          compliance_grid: [],
        },
      },
      project_summary: {},
      document_inventory: [],
      mandatory_requirements: [],
      key_requirements: [],
      evaluation_criteria: [],
      deadlines: [],
      deliverables: [],
      risks: [],
      missing_information: [],
      compliance_matrix: [],
      go_no_go_recommendation: {},
      confidence_score: { global_score: 0.7, level: "medium", rationale: "Test" },
    };
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/cases/case-1/analysis/status")) {
          return Response.json(manifest({ status: "completed", result: { analysis: generatedAnalysis } }));
        }
        if (url.endsWith("/api/cases/case-1/results")) {
          return Response.json({ analysis: generatedAnalysis });
        }
        if (url.endsWith("/api/cases/case-1/exports")) {
          return Response.json({ files: [], output_dir: "" });
        }
        return Response.json({ status: "ok" });
      }),
    );

    renderApp(["/cases/case-1"]);

    expect(await screen.findByText(/Services/)).toBeInTheDocument();
    expect(screen.queryByText(/"text"/)).not.toBeInTheDocument();
  });

  it("renders structured display blocks in the right result cards and opens long details", async () => {
    const fullSummary = "Resume complet ".repeat(50);
    const generatedAnalysis = {
      analysis_status: "analysis_generated",
      display_blocks: {
        classification_card: {
          title: "Classification du document",
          summary: "Appel d'offres confirme.",
          status: "appel_offres",
          details: [],
        },
        executive_summary_card: {
          title: "Resume executif",
          preview: "Apercu resume structure.",
          full_text: fullSummary,
        },
        important_dates_card: {
          title: "Dates importantes",
          items: ["Reponse souhaitee avant le 15/05/2026"],
        },
        mandatory_requirements_card: {
          title: "Exigences obligatoires",
          items: ["Assurance responsabilite obligatoire"],
        },
        required_documents_card: {
          title: "Documents requis",
          items: ["Formulaire signe"],
        },
        risks_card: {
          title: "Risques",
          items: ["Delai court pour preparer la reponse"],
        },
        missing_information_card: {
          title: "Informations manquantes",
          items: ["Budget maximal: Non trouve dans les documents soumis."],
        },
        detailed_analysis_card: { title: "Analyse detaillee", sections: [] },
      },
      generated_outputs: {
        essential_report: {
          title: "Ancien titre",
          need_summary: "Ancien resume",
          requested_work: "Ancien mandat",
          important_dates: [],
          mandatory_requirements: [],
          required_documents: [],
          major_risks: [],
          points_to_confirm: [],
          simple_recommendation: "Ancienne recommandation",
          proposed_decision: "Repondre",
        },
        detailed_report: {
          executive_summary: "Resume detaille.",
          full_analysis: "Analyse complete.",
          technical_specifications: [],
          administrative_requirements: [],
          contractual_requirements: [],
          compliance_requirements: [],
          expected_deliverables: [],
          schedule: [],
          risks: [],
          missing_information: [],
          assumptions: [],
          feasibility_analysis: "Faisable.",
          recommendations: [],
          compliance_grid: [],
        },
      },
      project_summary: {},
      document_inventory: [],
      mandatory_requirements: [],
      key_requirements: [],
      evaluation_criteria: [],
      deadlines: [],
      deliverables: [],
      risks: [],
      missing_information: [],
      compliance_matrix: [],
      go_no_go_recommendation: {},
      confidence_score: {},
    };
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/cases/case-1/analysis/status")) {
          return Response.json(manifest({ status: "completed", result: { analysis: generatedAnalysis } }));
        }
        if (url.endsWith("/api/cases/case-1/results")) {
          return Response.json({ analysis: generatedAnalysis, display_blocks: generatedAnalysis.display_blocks });
        }
        if (url.endsWith("/api/cases/case-1/exports")) {
          return Response.json({ files: [], output_dir: "" });
        }
        return Response.json({ status: "ok" });
      }),
    );

    renderApp(["/cases/case-1"]);

    expect(await screen.findByText("Apercu resume structure.")).toBeInTheDocument();
    expect(screen.getByText("Reponse souhaitee avant le 15/05/2026")).toBeInTheDocument();
    expect(screen.getByText("Assurance responsabilite obligatoire")).toBeInTheDocument();
    expect(screen.getByText("Formulaire signe")).toBeInTheDocument();
    expect(screen.getByText("Delai court pour preparer la reponse")).toBeInTheDocument();
    expect(screen.getByText("Budget maximal: Non trouve dans les documents soumis.")).toBeInTheDocument();

    await userEvent.click(screen.getAllByRole("button", { name: /ouvrir le d.*tail/i })[0]);

    const dialog = await screen.findByRole("dialog", { name: "Resume executif" });
    expect(within(dialog).getByText(fullSummary.trim())).toBeInTheDocument();
    expect(within(dialog).getByText(fullSummary.trim())).toHaveClass("break-words");
  });

  it("merges display blocks from analysis and results across analysis cards", async () => {
    const generatedAnalysis = {
      analysis_status: "analysis_generated",
      display_blocks: {
        executive_summary_card: {
          title: "Resume executif",
          preview: "Resume venant de analysis.display_blocks.",
          full_text: "Resume complet venant de analysis.display_blocks.",
        },
        detailed_analysis_card: {
          title: "Analyse detaillee",
          sections: [
            {
              title: "Analyse operationnelle",
              body: "Detail structure prioritaire venant de analysis.display_blocks.",
              items: ["Point de controle structure"],
            },
          ],
        },
      },
      generated_outputs: {
        essential_report: {
          title: "Ancien titre",
          need_summary: "Ancien resume",
          requested_work: "Ancien mandat",
          important_dates: [],
          mandatory_requirements: [],
          required_documents: [],
          major_risks: [],
          points_to_confirm: [],
          simple_recommendation: "Ancienne recommandation",
          proposed_decision: "Repondre",
        },
        detailed_report: {
          executive_summary: "Ancien resume executif",
          full_analysis: "Ancienne analyse detaillee",
          technical_specifications: [],
          administrative_requirements: [],
          contractual_requirements: [],
          compliance_requirements: [],
          expected_deliverables: [],
          schedule: [],
          risks: [],
          missing_information: [],
          assumptions: [],
          feasibility_analysis: "Ancienne faisabilite",
          recommendations: [],
          compliance_grid: [],
        },
      },
      project_summary: {},
      document_inventory: [],
      mandatory_requirements: [],
      key_requirements: [],
      evaluation_criteria: [],
      deadlines: [],
      deliverables: [],
      risks: [],
      missing_information: [],
      compliance_matrix: [],
      go_no_go_recommendation: {},
      confidence_score: {},
    };
    const resultDisplayBlocks = {
      classification_card: {
        title: "Classification",
        summary: "Appel d'offres confirme.",
        status: "appel_offres",
        details: [],
      },
      important_dates_card: {
        title: "Dates importantes",
        items: ["Echeance structuree venant de results.display_blocks."],
      },
      mandatory_requirements_card: {
        title: "Exigences obligatoires",
        items: ["Assurance structuree venant de results.display_blocks."],
      },
      required_documents_card: {
        title: "Documents requis",
        items: ["Formulaire structure venant de results.display_blocks."],
      },
      risks_card: {
        title: "Risques",
        items: ["Risque structure venant de results.display_blocks."],
      },
      missing_card: {
        title: "Informations manquantes",
        items: ["Information manquante structuree venant de results.display_blocks."],
      },
      essential_card: { title: "Rapport essentiel", items: [] },
    };
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/cases/case-1/analysis/status")) {
          return Response.json(manifest({ status: "completed", result: { analysis: generatedAnalysis } }));
        }
        if (url.endsWith("/api/cases/case-1/results")) {
          return Response.json({ analysis: generatedAnalysis, display_blocks: resultDisplayBlocks });
        }
        if (url.endsWith("/api/cases/case-1/exports")) {
          return Response.json({ files: [], output_dir: "" });
        }
        return Response.json({ status: "ok" });
      }),
    );

    renderApp(["/cases/case-1?nosplash=1"]);

    expect(await screen.findByText("Resume venant de analysis.display_blocks.")).toBeInTheDocument();
    expect(await screen.findByText("Echeance structuree venant de results.display_blocks.")).toBeInTheDocument();
    expect(screen.getByText("Assurance structuree venant de results.display_blocks.")).toBeInTheDocument();
    expect(screen.getByText("Formulaire structure venant de results.display_blocks.")).toBeInTheDocument();
    expect(screen.getByText("Risque structure venant de results.display_blocks.")).toBeInTheDocument();
    expect(screen.getByText("Information manquante structuree venant de results.display_blocks.")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /d.*tail/i }));
    expect(await screen.findByText("Detail structure prioritaire venant de analysis.display_blocks.")).toBeInTheDocument();
    expect(screen.getByText("Point de controle structure")).toBeInTheDocument();
    expect(screen.queryByText("Ancienne analyse detaillee")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Soumission" })).not.toBeInTheDocument();
  });
  it("shows the splash on first session open and completes it", () => {
    vi.useFakeTimers();

    renderApp(["/"], { showSplash: true });

    expect(screen.getByTestId("splash-screen")).toBeInTheDocument();
    expect(within(screen.getByTestId("splash-screen")).queryByTestId("splash-progress")).not.toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(4500);
    });

    expect(screen.getByTestId("splash-screen")).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(500);
    });

    expect(screen.queryByTestId("splash-screen")).not.toBeInTheDocument();
    expect(sessionStorage.getItem(SPLASH_STORAGE_KEY)).toBe("1");
  });

  it("uses the v2 splash storage key so the corrected splash replays once", () => {
    expect(SPLASH_STORAGE_KEY).toBe("julien.splash.v2.seen");
  });

  it("keeps the build phase long enough before hold, spin, and reveal", () => {
    const onDone = vi.fn();
    vi.useFakeTimers();

    render(<SplashScreen visible onDone={onDone} durationMs={1000} />);

    const splash = screen.getByTestId("splash-screen");
    expect(splash).toHaveAttribute("data-phase", "build");

    act(() => {
      vi.advanceTimersByTime(630);
    });
    expect(splash).toHaveAttribute("data-phase", "build");

    act(() => {
      vi.advanceTimersByTime(10);
    });
    expect(splash).toHaveAttribute("data-phase", "hold");

    act(() => {
      vi.advanceTimersByTime(40);
    });
    expect(splash).toHaveAttribute("data-phase", "spin");

    act(() => {
      vi.advanceTimersByTime(150);
    });
    expect(splash).toHaveAttribute("data-phase", "reveal");

    act(() => {
      vi.advanceTimersByTime(170);
    });
    expect(onDone).toHaveBeenCalledTimes(1);
  });

  it("shows the splash on every real page load even after an earlier session marker", () => {
    vi.useFakeTimers();
    sessionStorage.setItem(SPLASH_STORAGE_KEY, "1");

    renderApp(["/"], { skipStorageSetup: true });

    expect(screen.getByTestId("splash-screen")).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(SPLASH_DURATION_MS);
    });

    expect(screen.queryByTestId("splash-screen")).not.toBeInTheDocument();
  });

  it("replays the splash when requested from the URL", () => {
    vi.useFakeTimers();

    renderApp(["/?splash=1"]);

    expect(screen.getByTestId("splash-screen")).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(SPLASH_DURATION_MS);
    });

    expect(screen.queryByTestId("splash-screen")).not.toBeInTheDocument();
  });

  it("skips the splash with nosplash in non-production QA runs", () => {
    renderApp(["/?nosplash=1"], { showSplash: true });

    expect(screen.queryByTestId("splash-screen")).not.toBeInTheDocument();
  });

  it("uses the reduced-motion duration when the user prefers less motion", () => {
    vi.stubGlobal(
      "matchMedia",
      vi.fn((query: string) => ({
        matches: query === "(prefers-reduced-motion: reduce)",
        media: query,
        onchange: null,
        addListener: () => undefined,
        removeListener: () => undefined,
        addEventListener: () => undefined,
        removeEventListener: () => undefined,
        dispatchEvent: () => false,
      })),
    );
    vi.useFakeTimers();

    renderApp(["/"], { showSplash: true });

    expect(screen.getByTestId("splash-screen")).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(SPLASH_REDUCED_MOTION_MS);
    });

    expect(screen.queryByTestId("splash-screen")).not.toBeInTheDocument();
  });

  it("still completes when sessionStorage is unavailable", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("storage blocked");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("storage blocked");
    });
    vi.useFakeTimers();

    renderApp(["/?splash=1"], { skipStorageSetup: true });

    expect(screen.getByTestId("splash-screen")).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(SPLASH_DURATION_MS);
    });

    expect(screen.queryByTestId("splash-screen")).not.toBeInTheDocument();
  });

  it("does not call the splash completion twice under StrictMode", () => {
    const onDone = vi.fn();
    vi.useFakeTimers();

    render(
      <StrictMode>
        <SplashScreen visible onDone={onDone} durationMs={100} />
      </StrictMode>,
    );

    act(() => {
      vi.advanceTimersByTime(100);
    });

    expect(onDone).toHaveBeenCalledTimes(1);
  });

  it("can complete again after being replayed in the same component instance", () => {
    const onDone = vi.fn();
    vi.useFakeTimers();

    const { rerender } = render(<SplashScreen visible onDone={onDone} durationMs={100} />);

    act(() => {
      vi.advanceTimersByTime(100);
    });

    expect(onDone).toHaveBeenCalledTimes(1);

    rerender(<SplashScreen visible={false} onDone={onDone} durationMs={100} />);
    rerender(<SplashScreen visible onDone={onDone} durationMs={100} />);

    act(() => {
      vi.advanceTimersByTime(100);
    });

    expect(onDone).toHaveBeenCalledTimes(2);
  });
});
