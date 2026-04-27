import type { HTMLAttributes, ReactNode } from "react";
import clsx from "clsx";

type PanelProps = HTMLAttributes<HTMLElement> & {
  children: ReactNode;
};

export function Panel({ children, className, ...props }: PanelProps) {
  return <section className={clsx("surface rounded-lg p-5", className)} {...props}>{children}</section>;
}
