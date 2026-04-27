import clsx from "clsx";

const labels: Record<string, string> = {
  draft: "Brouillon",
  running: "Analyse",
  canceling: "Annulation",
  canceled: "Annulé",
  completed: "Terminé",
  completed_with_errors: "Terminé avec alertes",
  failed: "Erreur",
};

export function StatusPill({ status }: { status: string }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-medium",
        status === "completed" && "border-sage/30 bg-sage/10 text-sage",
        status === "running" && "border-copper/40 bg-copper/10 text-copper",
        status === "failed" && "border-red-400/30 bg-red-500/10 text-red-200",
        !["completed", "running", "failed"].includes(status) && "border-linen/10 bg-linen/5 text-muted",
      )}
    >
      {labels[status] ?? status}
    </span>
  );
}
