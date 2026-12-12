import { useCallback, useEffect, useState } from "react";
import { FileText, LayoutDashboard, LogOut, Moon, PanelLeft, Sun } from "lucide-react";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { Button } from "./components/ui";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { WorkspacePage } from "./pages/WorkspacePage";
import { ApiClientError, apiClient } from "./services/api";
import type { HealthStatus, PublicConfig, SessionStatus } from "./types/api";

type ActiveTab = "dashboard" | "workspace";

export function AppContent() {
  const [darkMode, setDarkMode] = useState(false);
  const [activeTab, setActiveTab] = useState<ActiveTab>("dashboard");
  const [loading, setLoading] = useState(true);
  const [authSubmitting, setAuthSubmitting] = useState(false);
  const [globalError, setGlobalError] = useState<string | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);

  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [config, setConfig] = useState<PublicConfig | null>(null);
  const [session, setSession] = useState<SessionStatus | null>(null);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", darkMode);
  }, [darkMode]);

  const loadBootstrap = useCallback(async () => {
    setLoading(true);
    setGlobalError(null);
    try {
      const [healthRes, configRes, sessionRes] = await Promise.all([
        apiClient.getHealth(),
        apiClient.getConfig(),
        apiClient.getSession(),
      ]);
      setHealth(healthRes);
      setConfig(configRes);
      setSession(sessionRes);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to connect to backend.";
      setGlobalError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadBootstrap();
  }, [loadBootstrap]);

  const handleLogin = async (password: string) => {
    setAuthSubmitting(true);
    setAuthError(null);
    try {
      const nextSession = await apiClient.login(password);
      setSession(nextSession);
    } catch (err) {
      const msg = err instanceof ApiClientError ? err.message : "Login failed.";
      setAuthError(msg);
    } finally {
      setAuthSubmitting(false);
    }
  };

  const handleLogout = async () => {
    try {
      const nextSession = await apiClient.logout();
      setSession(nextSession);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Logout failed.";
      setGlobalError(msg);
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <div className="text-center space-y-2">
          <div className="mx-auto h-8 w-8 animate-spin rounded-full border-4 border-indigo-600 border-t-transparent" />
          <p className="text-sm text-slate-600 dark:text-slate-400">Connecting to DocuPilot…</p>
        </div>
      </div>
    );
  }

  if (globalError && !session?.authenticated) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <div className="max-w-md space-y-4 rounded-2xl border border-rose-200 bg-white p-6 shadow-sm dark:border-rose-900 dark:bg-slate-900">
          <h1 className="text-lg font-semibold text-rose-600">Backend Unavailable</h1>
          <p className="text-sm text-slate-600 dark:text-slate-300">{globalError}</p>
          <Button onClick={() => void loadBootstrap()}>Retry Connection</Button>
        </div>
      </div>
    );
  }

  if (!session?.authenticated) {
    return (
      <LoginPage
        config={config}
        error={authError}
        submitting={authSubmitting}
        onLogin={handleLogin}
      />
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur dark:border-slate-800 dark:bg-slate-900/95">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white">
              <FileText className="h-5 w-5" aria-hidden="true" />
            </div>
            <span className="text-base font-bold tracking-tight">DocuPilot</span>
          </div>

          <nav aria-label="Primary navigation" className="hidden items-center gap-1 sm:flex">
            <Button
              variant={activeTab === "dashboard" ? "secondary" : "ghost"}
              onClick={() => setActiveTab("dashboard")}
            >
              <LayoutDashboard className="h-4 w-4" aria-hidden="true" />
              Dashboard
            </Button>
            <Button
              variant={activeTab === "workspace" ? "secondary" : "ghost"}
              onClick={() => setActiveTab("workspace")}
            >
              <PanelLeft className="h-4 w-4" aria-hidden="true" />
              Workspace
            </Button>
          </nav>

          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              aria-label={darkMode ? "Switch to light mode" : "Switch to dark mode"}
              onClick={() => setDarkMode((prev) => !prev)}
            >
              {darkMode ? (
                <Sun className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Moon className="h-4 w-4" aria-hidden="true" />
              )}
            </Button>
            <Button variant="ghost" aria-label="Sign out" onClick={() => void handleLogout()}>
              <LogOut className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline">Sign Out</span>
            </Button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 pb-24 pt-6 sm:pb-10">
        {globalError && (
          <div
            role="alert"
            className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700"
          >
            {globalError}
          </div>
        )}

        {activeTab === "dashboard" ? (
          <DashboardPage
            health={health}
            config={config}
            onOpenWorkspace={() => setActiveTab("workspace")}
          />
        ) : (
          <WorkspacePage />
        )}
      </main>

      <nav
        aria-label="Mobile navigation"
        className="fixed bottom-0 left-0 right-0 z-20 flex border-t border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 sm:hidden"
      >
        <button
          type="button"
          onClick={() => setActiveTab("dashboard")}
          className={`flex min-h-[56px] flex-1 flex-col items-center justify-center gap-1 text-xs font-medium ${
            activeTab === "dashboard" ? "text-indigo-600" : "text-slate-500"
          }`}
        >
          <LayoutDashboard className="h-5 w-5" aria-hidden="true" />
          Dashboard
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("workspace")}
          className={`flex min-h-[56px] flex-1 flex-col items-center justify-center gap-1 text-xs font-medium ${
            activeTab === "workspace" ? "text-indigo-600" : "text-slate-500"
          }`}
        >
          <PanelLeft className="h-5 w-5" aria-hidden="true" />
          Workspace
        </button>
      </nav>
    </div>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <AppContent />
    </ErrorBoundary>
  );
}
