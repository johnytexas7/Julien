import { FormEvent, useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { KeyRound, Save, SearchCheck, Zap } from "lucide-react";

import { Button } from "../../components/Button";
import { Panel } from "../../components/Panel";
import { api } from "../../services/api/client";

export function SettingsPage() {
  const { data } = useQuery({ queryKey: ["settings"], queryFn: api.settings });
  const [provider, setProvider] = useState("mock");
  const [model, setModel] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [persistApiKey, setPersistApiKey] = useState(false);
  const [webSearchEnabled, setWebSearchEnabled] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!data) return;
    setProvider(data.provider);
    setModel(data.model ?? "");
    setWebSearchEnabled(Boolean(data.web_search_enabled));
  }, [data]);

  const payload = {
    provider,
    model: model || null,
    api_key: apiKey || null,
    temperature: data?.temperature ?? 0.2,
    max_tokens: data?.max_tokens ?? 6000,
    web_search_enabled: webSearchEnabled,
    persist_api_key: Boolean(apiKey && persistApiKey),
  };

  const save = useMutation({
    mutationFn: () => api.saveSettings(payload),
    onSuccess: () => setMessage("Paramètres IA enregistrés localement."),
    onError: (err) => setMessage((err as Error).message),
  });
  const test = useMutation({
    mutationFn: () => api.testSettings(payload),
    onSuccess: (response) => setMessage(response.message),
    onError: (err) => setMessage((err as Error).message),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    setMessage(null);
    save.mutate();
  }

  return (
    <form onSubmit={submit} className="mx-auto max-w-4xl space-y-6">
      <div>
        <p className="mb-2 text-sm text-copper">Paramètres IA</p>
        <h1 className="font-display text-4xl">Configuration simple</h1>
        <p className="mt-3 max-w-2xl text-sm leading-6 text-muted">
          Choisissez seulement le fournisseur, le modèle, la clé API et la recherche web contrôlée.
        </p>
      </div>

      <Panel className="space-y-5">
        <label className="block">
          <span className="mb-2 block text-sm text-muted">Fournisseur IA</span>
          <select className="field px-4 py-3" value={provider} onChange={(event) => setProvider(event.target.value)}>
            {(data?.providers ?? ["mock", "openai"]).map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
        </label>

        <label className="block">
          <span className="mb-2 block text-sm text-muted">Modèle</span>
          <input className="field px-4 py-3" value={model} onChange={(event) => setModel(event.target.value)} placeholder="mock-heuristic ou gpt-4.1" />
        </label>

        <label className="block">
          <span className="mb-2 flex items-center gap-2 text-sm text-muted"><KeyRound size={16} /> Clé API</span>
          <input className="field px-4 py-3" type="password" value={apiKey} onChange={(event) => setApiKey(event.target.value)} placeholder={data?.api_key_configured ? "Clé déjà configurée" : "Aucune clé configurée"} />
        </label>

        <label className="flex items-center justify-between gap-4 rounded-lg border border-linen/8 bg-ink-950/45 px-4 py-3 text-sm">
          <span className="flex min-w-0 items-center gap-3">
            <KeyRound size={18} className="text-copper" />
            <span>
              <span className="block text-linen">Mémoriser cette clé localement</span>
              <span className="block text-xs text-muted">Sinon, utilisez votre fichier .env ou ressaisissez la clé pour tester la configuration.</span>
            </span>
          </span>
          <input type="checkbox" checked={persistApiKey} onChange={(event) => setPersistApiKey(event.target.checked)} />
        </label>

        <label className="flex items-center justify-between gap-4 rounded-lg border border-linen/8 bg-ink-950/45 px-4 py-3 text-sm">
          <span className="flex min-w-0 items-center gap-3">
            <SearchCheck size={18} className="text-copper" />
            <span>
              <span className="block text-linen">Recherche web contrôlée</span>
              <span className="block text-xs text-muted">Non branchée par défaut; Julien.IA ajoute un avertissement si activée.</span>
            </span>
          </span>
          <input type="checkbox" checked={webSearchEnabled} onChange={(event) => setWebSearchEnabled(event.target.checked)} />
        </label>

        {message ? <p className="rounded-lg border border-linen/8 bg-ink-950/55 px-4 py-3 text-sm text-muted">{message}</p> : null}

        <div className="flex flex-wrap gap-3">
          <Button type="submit" variant="primary" icon={<Save size={18} />} disabled={save.isPending}>Enregistrer</Button>
          <Button type="button" icon={<Zap size={18} />} onClick={() => test.mutate()} disabled={test.isPending}>Tester</Button>
        </div>
      </Panel>
    </form>
  );
}
