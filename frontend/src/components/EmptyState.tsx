import type { ReactNode } from "react";

import { Windmark } from "./Windmark";

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="grid min-h-52 place-items-center rounded-lg border border-dashed border-linen/10 bg-ink-900/40 p-8 text-center">
      <div>
        <Windmark className="mx-auto mb-4 opacity-80" />
        <h3 className="font-display text-2xl text-linen">{title}</h3>
        {children ? <div className="mt-2 text-sm leading-6 text-muted">{children}</div> : null}
      </div>
    </div>
  );
}
