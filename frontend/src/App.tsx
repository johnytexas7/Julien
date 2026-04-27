import { useCallback, useEffect, useRef, useState } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";

import { Shell } from "./components/Shell";
import { SplashPhase, SplashScreen, SPLASH_STORAGE_KEY } from "./components/SplashScreen";
import { SettingsPage } from "./features/settings/SettingsPage";
import { WorkbenchPage } from "./features/workbench/WorkbenchPage";

function isSplashForced(search: string) {
  return new URLSearchParams(search).get("splash") === "1";
}

function isSplashDisabledForQa(search: string) {
  const canSkipSplash = import.meta.env.MODE !== "production";
  return canSkipSplash && new URLSearchParams(search).get("nosplash") === "1";
}

function markSplashSeen() {
  try {
    window.sessionStorage.setItem(SPLASH_STORAGE_KEY, "1");
  } catch {
    // Storage can be blocked in privacy modes; completion must still let the app open.
  }
}

function shouldShowSplash(search: string) {
  if (isSplashForced(search)) return true;
  if (isSplashDisabledForQa(search)) return false;
  return true;
}

export default function App() {
  const location = useLocation();
  const replayKeyRef = useRef<string | null>(null);
  const [showSplash, setShowSplash] = useState(() => shouldShowSplash(location.search));
  const [splashPhase, setSplashPhase] = useState<SplashPhase | "idle">("idle");

  useEffect(() => {
    if (!isSplashForced(location.search) || replayKeyRef.current === location.key) return;
    replayKeyRef.current = location.key;
    setShowSplash(true);
  }, [location.key, location.search]);

  const completeSplash = useCallback(() => {
    markSplashSeen();
    setSplashPhase("idle");
    setShowSplash(false);
  }, []);

  const sceneA11yProps: Record<string, string | undefined> = showSplash
    ? { "aria-hidden": "true", inert: "" }
    : {};

  return (
    <>
      <div
        {...sceneA11yProps}
        className="app-scene"
        data-splash-phase={showSplash ? splashPhase : "idle"}
      >
        <Shell>
          <Routes>
            <Route path="/" element={<WorkbenchPage />} />
            <Route path="/cases/new" element={<WorkbenchPage />} />
            <Route path="/cases/:caseId" element={<WorkbenchPage />} />
            <Route path="/cases/:caseId/*" element={<WorkbenchPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Shell>
      </div>
      <SplashScreen
        visible={showSplash}
        onDone={completeSplash}
        onPhaseChange={setSplashPhase}
      />
    </>
  );
}
