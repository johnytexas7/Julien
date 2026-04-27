import clsx from "clsx";
import { useId } from "react";

type WindmarkProps = {
  spinning?: boolean;
  className?: string;
  size?: "sm" | "md" | "lg" | "splash";
  showMast?: boolean | "auto";
  tone?: "copper" | "linen";
  title?: string;
};

const sizeClasses: Record<NonNullable<WindmarkProps["size"]>, string> = {
  sm: "h-6 w-6",
  md: "h-8 w-8",
  lg: "h-14 w-14",
  splash: "h-24 w-24",
};

export const JULIEN_MARK = {
  sourcePath: "/branding/julien-logo-source.png",
  uiPath: "/branding/julien-logo-ui.png",
  faviconPath: "/branding/favicon.png",
} as const;

export function Windmark({
  spinning = false,
  className,
  size = "md",
  showMast = "auto",
  tone = "copper",
  title,
}: WindmarkProps) {
  const titleId = useId();
  const hasTitle = Boolean(title);
  // Kept for API compatibility across callsites while the logo is now image-based.
  void showMast;
  void tone;

  return (
    <span
      className={clsx("relative grid shrink-0 place-items-center", sizeClasses[size], className)}
      aria-hidden={hasTitle ? undefined : "true"}
      aria-labelledby={hasTitle ? titleId : undefined}
      role={hasTitle ? "img" : undefined}
    >
      {title ? <span id={titleId} className="sr-only">{title}</span> : null}
      <img
        data-part="windmark-image"
        src={JULIEN_MARK.uiPath}
        alt=""
        aria-hidden="true"
        draggable={false}
        className={clsx("h-full w-full object-contain", spinning && "wind-loader")}
      />
    </span>
  );
}
