import type { ButtonHTMLAttributes, ReactNode } from "react";
import clsx from "clsx";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  icon?: ReactNode;
};

export function Button({ variant = "secondary", icon, className, children, ...props }: ButtonProps) {
  return (
    <button
      className={clsx(
        "inline-flex min-h-10 items-center justify-center gap-2 rounded-lg px-4 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50",
        variant === "primary" && "bg-linen text-ink-950 hover:bg-white",
        variant === "secondary" && "border border-linen/10 bg-ink-800 text-linen hover:border-linen/20 hover:bg-ink-700",
        variant === "ghost" && "text-muted hover:bg-linen/5 hover:text-linen",
        variant === "danger" && "border border-red-400/30 bg-red-500/10 text-red-200 hover:bg-red-500/15",
        className,
      )}
      {...props}
    >
      {icon}
      {children}
    </button>
  );
}
