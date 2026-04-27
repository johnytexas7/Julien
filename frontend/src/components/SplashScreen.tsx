import { CSSProperties, useEffect, useMemo, useRef, useState } from "react";

export const SPLASH_STORAGE_KEY = "julien.splash.v2.seen";
export const SPLASH_DURATION_MS = 4600;
export const SPLASH_REDUCED_MOTION_MS = 4600;

export type SplashPhase = "build" | "hold" | "spin" | "reveal" | "reduced";

type SplashScreenProps = {
  visible: boolean;
  onDone: () => void;
  durationMs?: number;
  onPhaseChange?: (phase: SplashPhase) => void;
};

function prefersReducedMotion() {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") return false;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function phaseTimings(duration: number) {
  return {
    hold: duration * 0.64,
    spin: duration * 0.68,
    reveal: duration * 0.83,
  };
}

function SplashWindmark() {
  return (
    <svg
      className="splash-vector"
      data-testid="splash-vector"
      viewBox="0 0 160 160"
      role="presentation"
      focusable="false"
    >
      <circle
        className="splash-anchor"
        data-testid="splash-anchor"
        cx="80"
        cy="80"
        r="5.5"
      />
      <path
        className="splash-foot"
        data-testid="splash-foot"
        d="M44 133H116"
        pathLength={1}
      />
      <path
        className="splash-stem"
        data-testid="splash-stem"
        d="M80 132V80"
        pathLength={1}
      />
      <g
        className="splash-rotor-group"
        style={{ transformBox: "view-box", transformOrigin: "80px 80px" }}
      >
        {[0, 120, 240].map((rotation) => (
          <g
            className="splash-blade"
            data-testid="splash-blade"
            key={rotation}
            style={
              {
                "--blade-rotation": `${rotation}deg`,
                transformBox: "view-box",
                transformOrigin: "80px 80px",
              } as CSSProperties
            }
          >
            <path
              className="splash-blade-arm"
              d="M80 80C86 66 100 56 113 51"
              pathLength={1}
            />
            <path
              className="splash-blade-loop"
              data-testid="splash-blade-loop"
              d="M113 51C132 45 143 61 133 76C124 89 106 82 109 67C110 60 115 56 121 55"
              pathLength={1}
            />
          </g>
        ))}
        <circle className="splash-rotor" data-testid="splash-rotor" cx="80" cy="80" r="8.5" />
        <circle className="splash-rotor-core" cx="80" cy="80" r="3.2" />
      </g>
    </svg>
  );
}

export function SplashScreen({
  visible,
  onDone,
  durationMs = SPLASH_DURATION_MS,
  onPhaseChange,
}: SplashScreenProps) {
  const [reducedMotion] = useState(prefersReducedMotion);
  const [phase, setPhase] = useState<SplashPhase>(reducedMotion ? "reduced" : "build");
  const doneRef = useRef(false);
  const effectiveDuration = reducedMotion ? SPLASH_REDUCED_MOTION_MS : durationMs;
  const timings = useMemo(() => phaseTimings(effectiveDuration), [effectiveDuration]);

  useEffect(() => {
    if (!visible) return undefined;

    doneRef.current = false;
    const initialPhase = reducedMotion ? "reduced" : "build";
    setPhase(initialPhase);
    onPhaseChange?.(initialPhase);

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    if (reducedMotion) {
      const doneTimeout = window.setTimeout(() => {
        if (doneRef.current) return;
        doneRef.current = true;
        onDone();
      }, effectiveDuration);

      return () => {
        window.clearTimeout(doneTimeout);
        document.body.style.overflow = previousOverflow;
      };
    }

    const timeouts = [
      window.setTimeout(() => {
        setPhase("hold");
        onPhaseChange?.("hold");
      }, timings.hold),
      window.setTimeout(() => {
        setPhase("spin");
        onPhaseChange?.("spin");
      }, timings.spin),
      window.setTimeout(() => {
        setPhase("reveal");
        onPhaseChange?.("reveal");
      }, timings.reveal),
      window.setTimeout(() => {
        if (doneRef.current) return;
        doneRef.current = true;
        onDone();
      }, effectiveDuration),
    ];

    return () => {
      timeouts.forEach((timeout) => window.clearTimeout(timeout));
      document.body.style.overflow = previousOverflow;
    };
  }, [effectiveDuration, onDone, onPhaseChange, reducedMotion, timings.hold, timings.reveal, timings.spin, visible]);

  if (!visible) return null;

  return (
    <div
      className="splash-screen"
      data-testid="splash-screen"
      data-phase={phase}
      data-reduced-motion={reducedMotion ? "true" : undefined}
      role="status"
      aria-live="polite"
      style={
        {
          "--splash-duration": `${effectiveDuration}ms`,
        } as CSSProperties
      }
    >
      <span className="sr-only">Ouverture de Julien.IA</span>
      <div className="splash-lockup" aria-hidden="true">
        <SplashWindmark />
      </div>
    </div>
  );
}
