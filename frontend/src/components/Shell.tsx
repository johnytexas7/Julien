import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, FileText, Plus, Settings, SlidersHorizontal } from "lucide-react";
import clsx from "clsx";
import { Link, NavLink, useLocation } from "react-router-dom";

import { Windmark } from "./Windmark";
import { api } from "../services/api/client";

type ShellProps = {
  children: ReactNode;
};

function currentCaseId(pathname: string) {
  const match = pathname.match(/\/cases\/([^/]+)/);
  if (match?.[1] === "new") return null;
  if (match?.[1]) return match[1];
  try {
    return localStorage.getItem("julien.currentCaseId");
  } catch {
    return null;
  }
}

export function Shell({ children }: ShellProps) {
  const location = useLocation();
  const healthQuery = useQuery({
    queryKey: ["backend-health"],
    queryFn: () => api.health(),
    refetchInterval: 10000,
    retry: 1,
  });
  const caseId = currentCaseId(location.pathname);
  const caseBase = caseId ? `/cases/${caseId}` : "/";
  const apiLabel = api.apiBase.replace(/^https?:\/\//, "");
  const backendStatus = healthQuery.isSuccess ? "Connecté" : healthQuery.isLoading ? "Vérification" : "Indisponible";
  const items = [
    { label: "Nouvelle analyse", to: "/cases/new", icon: Plus },
    { label: "Résultats", to: `${caseBase}#results`, icon: FileText },
    { label: "Paramètres IA", to: "/settings", icon: SlidersHorizontal },
    { label: "Exports", to: `${caseBase}#exports`, icon: Download },
  ];

  return (
    <div className="min-h-screen bg-ink-950 text-linen">
      <aside className="fixed inset-y-0 left-0 z-20 flex w-[272px] flex-col border-r border-linen/8 bg-ink-900">
        <div className="flex h-16 items-center justify-between px-5">
          <Link to="/" className="flex items-center gap-3">
            <Windmark />
            <span className="font-display text-2xl">Julien.IA</span>
          </Link>
          <Settings size={18} className="text-muted" />
        </div>
        <nav className="mt-5 flex-1 space-y-1 px-3">
          {items.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.label}
                to={item.to}
                className={({ isActive }) =>
                  clsx(
                    "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition",
                    isActive ? "bg-linen/8 text-linen" : "text-muted hover:bg-linen/5 hover:text-linen",
                  )
                }
              >
                <Icon size={18} />
                {item.label}
              </NavLink>
            );
          })}
        </nav>
        <div className="border-t border-linen/8 p-4">
          <div className="rounded-lg bg-ink-950/70 p-3">
            <p className="text-sm font-medium">Workflow essentiel</p>
            <p className="mt-1 text-xs leading-5 text-muted">Documents, analyse, résultats, export.</p>
          </div>
        </div>
      </aside>
      <main className="ml-[272px] min-h-screen">
        <div className="mx-auto w-full max-w-[1280px] px-8 py-8">
          <div className="mb-8 flex items-center justify-between">
            <div className="text-xs uppercase text-muted">Agent documentaire local</div>
            <div className="rounded-lg border border-linen/8 bg-ink-900 px-3 py-2 text-sm text-muted">
              API locale : {apiLabel} · {backendStatus}
            </div>
          </div>
          {children}
        </div>
      </main>
    </div>
  );
}
