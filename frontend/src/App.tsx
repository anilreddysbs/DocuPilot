import { useCallback, useEffect, useRef, useState } from "react";
import {
  DownloadCloud,
  FileText,
  LayoutDashboard,
  LogOut,
  Moon,
  PanelLeft,
  Sun,
  WifiOff,
} from "lucide-react";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { Button } from "./components/ui";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { WorkspacePage } from "./pages/WorkspacePage";
import { ApiClientError, apiClient } from "./services/api";
import {
  clearAllDocumentRecords,
  deleteDocumentRecord,
  estimateStorageUsage,
  listDocumentRecords,
  saveDocumentRecord,
} from "./services/storage";
import type { HealthStatus, PublicConfig, SessionStatus } from "./types/api";
import type { StoredDocumentRecord } from "./types/document";

type ActiveTab = "dashboard" | "workspace";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

const LOCAL_LOGOUT_KEY = "docupilot_local_logout";
const LOCAL_AUTH_PENDING_KEY = "docupilot_auth_pending";

function isLocallyLoggedOut(): boolean {
  try {
    return typeof window !== "undefined" && window.localStorage.getItem(LOCAL_LOGOUT_KEY) === "1";
  } catch {
    return false;
  }
}

function setLocallyLoggedOut(value: boolean): void {
  try {
    if (typeof window === "undefined") return;
    if (value) window.localStorage.setItem(LOCAL_LOGOUT_KEY, "1");
    else window.localStorage.removeItem(LOCAL_LOGOUT_KEY);
  } catch {
    // Authentication still locks the current UI state if storage is unavailable.
  }
}

export function AppContent() {
  const [darkMode, setDarkMode] = useState(false);
  const [activeTab, setActiveTab] = useState<ActiveTab>("dashboard");
  const [loading, setLoading] = useState(true);
  const [authSubmitting, setAuthSubmitting] = useState(false);
  const [globalError, setGlobalError] = useState<string | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);
  const [isOnline, setIsOnline] = useState(() =>
    typeof navigator !== "undefined" ? navigator.onLine : true
  );
  const [installPrompt, setInstallPrompt] = useState<BeforeInstallPromptEvent | null>(null);

  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [config, setConfig] = useState<PublicConfig | null>(null);
  const [session, setSession] = useState<SessionStatus | null>(null);
  const authRequestIdRef = useRef(0);

  const [documents, setDocuments] = useState<StoredDocumentRecord[]>([]);
  const [storageUsageBytes, setStorageUsageBytes] = useState<number | null>(null);
  const [activeDocumentId, setActiveDocumentId] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState<string | null>(null);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", darkMode);
  }, [darkMode]);

  useEffect(() => {
    const onOnline = () => setIsOnline(true);
    const onOffline = () => setIsOnline(false);
    const onBeforeInstall = (event: Event) => {
      event.preventDefault();
      setInstallPrompt(event as BeforeInstallPromptEvent);
    };
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    window.addEventListener("beforeinstallprompt", onBeforeInstall);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
      window.removeEventListener("beforeinstallprompt", onBeforeInstall);
    };
  }, []);

  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key === LOCAL_LOGOUT_KEY && event.newValue === "1") {
        authRequestIdRef.current += 1;
        setSession({ authenticated: false, expires_at: null, environment: "production" });
        setAuthSubmitting(window.localStorage.getItem(LOCAL_AUTH_PENDING_KEY) === "logout");
      }
      if (event.key === LOCAL_LOGOUT_KEY && event.newValue === null) {
        const requestId = ++authRequestIdRef.current;
        void apiClient.getSession().then((nextSession) => {
          if (requestId === authRequestIdRef.current && !isLocallyLoggedOut()) {
            setSession(nextSession);
          }
        }).catch(() => undefined);
      }
      if (event.key === LOCAL_AUTH_PENDING_KEY) {
        setAuthSubmitting(event.newValue === "logout");
      }
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const refreshStorageStats = useCallback(async () => {
    const est = await estimateStorageUsage().catch(() => null);
    setStorageUsageBytes(est ? est.usedBytes : null);
  }, []);

  const loadBootstrap = useCallback(async () => {
    setLoading(true);
    setGlobalError(null);
    try {
      const storedDocs = await listDocumentRecords().catch(() => []);
      setDocuments(storedDocs);
      if (storedDocs.length > 0) {
        setActiveDocumentId((prev) => prev ?? storedDocs[0].documentId);
      }
      await refreshStorageStats();

      const [healthRes, configRes, sessionRes] = await Promise.all([
        apiClient.getHealth(),
        apiClient.getConfig(),
        apiClient.getSession(),
      ]);
      setHealth(healthRes);
      setConfig(configRes);
      setSession(
        isLocallyLoggedOut()
          ? {
              authenticated: false,
              expires_at: null,
              environment: sessionRes.environment,
            }
          : sessionRes
      );
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to connect to backend.";
      setGlobalError(msg);
    } finally {
      setLoading(false);
    }
  }, [refreshStorageStats]);

  useEffect(() => {
    void loadBootstrap();
  }, [loadBootstrap]);

  const handleLogin = async (password: string) => {
    if (window.localStorage.getItem(LOCAL_AUTH_PENDING_KEY) === "logout") {
      setAuthError("Please wait for sign-out to finish before signing in again.");
      return;
    }
    const requestId = ++authRequestIdRef.current;
    setAuthSubmitting(true);
    setAuthError(null);
    try {
      const nextSession = await apiClient.login(password);
      if (requestId !== authRequestIdRef.current) return;
      setLocallyLoggedOut(false);
      setSession(nextSession);
    } catch (err) {
      if (requestId !== authRequestIdRef.current) return;
      const msg = err instanceof ApiClientError ? err.message : "Login failed.";
      setAuthError(msg);
    } finally {
      if (requestId === authRequestIdRef.current) setAuthSubmitting(false);
    }
  };

  const handleLogout = async () => {
    if (window.localStorage.getItem(LOCAL_AUTH_PENDING_KEY) === "logout") return;
    const requestId = ++authRequestIdRef.current;
    window.localStorage.setItem(LOCAL_AUTH_PENDING_KEY, "logout");
    setAuthSubmitting(true);
    setLocallyLoggedOut(true);
    setSession({
      authenticated: false,
      expires_at: null,
      environment: session?.environment ?? "production",
    });
    setAuthError(null);
    try {
      const nextSession = await apiClient.logout();
      if (requestId === authRequestIdRef.current) setSession(nextSession);
    } catch {
      if (requestId === authRequestIdRef.current) {
        setAuthError("Signed out on this device. The server session will be cleared when you reconnect.");
      }
    } finally {
      window.localStorage.removeItem(LOCAL_AUTH_PENDING_KEY);
      if (requestId === authRequestIdRef.current) setAuthSubmitting(false);
    }
  };

  const handleUploadFile = async (file: File) => {
    setUploading(true);
    setUploadProgress(0);
    setUploadError(null);
    try {
      const analysis = await apiClient.analyzeDocument(file, setUploadProgress);
      const now = new Date().toISOString();
      const origRevisionId = `${analysis.document_id}-rev-0`;
      const record: StoredDocumentRecord = {
        documentId: analysis.document_id,
        name: analysis.filename,
        format: analysis.format,
        createdAt: now,
        updatedAt: now,
        originalBlob: file,
        analysis,
        activeRevisionId: origRevisionId,
        revisions: [
          {
            revisionId: origRevisionId,
            revisionNumber: 0,
            createdAt: now,
            prompt: "Original uploaded document",
            operationsSummary: ["Immutable original upload"],
            blob: file,
            analysis,
            qaPassed: true,
          },
        ],
      };
      await saveDocumentRecord(record);
      const updatedList = await listDocumentRecords();
      setDocuments(updatedList);
      await refreshStorageStats();
      setActiveDocumentId(record.documentId);
      setActiveTab("workspace");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Document upload failed.";
      setUploadError(msg);
    } finally {
      setUploading(false);
    }
  };

  const handleRenameDocument = async (documentId: string, newName: string) => {
    const existing = documents.find((d) => d.documentId === documentId);
    if (!existing) return;
    const ext = existing.format === "pdf" ? ".pdf" : ".docx";
    const normalizedName = newName.toLowerCase().endsWith(ext) ? newName : `${newName}${ext}`;
    await saveDocumentRecord({
      ...existing,
      name: normalizedName,
      updatedAt: new Date().toISOString(),
    });
    setDocuments(await listDocumentRecords());
  };

  const handleDeleteDocument = async (documentId: string) => {
    await deleteDocumentRecord(documentId);
    const updatedList = await listDocumentRecords();
    setDocuments(updatedList);
    await refreshStorageStats();
    if (activeDocumentId === documentId) {
      setActiveDocumentId(updatedList[0]?.documentId ?? null);
    }
  };

  const handleClearAllData = async () => {
    await clearAllDocumentRecords();
    setDocuments([]);
    setActiveDocumentId(null);
    await refreshStorageStats();
  };

  const handleUpdateDocument = async (updated: StoredDocumentRecord) => {
    await saveDocumentRecord(updated);
    const updatedList = await listDocumentRecords();
    setDocuments(updatedList);
    await refreshStorageStats();
    if (activeDocumentId === updated.documentId) {
      setActiveDocumentId(updated.documentId);
    }
  };

  const handleInstallPwa = async () => {
    if (!installPrompt) return;
    await installPrompt.prompt();
    await installPrompt.userChoice;
    setInstallPrompt(null);
  };

  const activeDocument =
    documents.find((doc) => doc.documentId === activeDocumentId) ?? documents[0] ?? null;

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <div className="space-y-2 text-center">
          <div className="mx-auto h-8 w-8 animate-spin rounded-full border-4 border-indigo-600 border-t-transparent" />
          <p className="text-sm text-slate-600 dark:text-slate-400">Connecting to DocuPilot…</p>
        </div>
      </div>
    );
  }

  if (globalError && !session?.authenticated && isOnline) {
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
        error={isOnline ? authError : "Connect to the internet to verify your session. Cached documents stay locked while offline."}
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

          <div className="flex items-center gap-1.5">
            {installPrompt && (
              <Button
                variant="secondary"
                onClick={() => void handleInstallPwa()}
                className="min-h-[38px] px-3 py-1.5 text-xs"
              >
                <DownloadCloud className="h-4 w-4" aria-hidden="true" />
                <span className="hidden sm:inline">Install App</span>
              </Button>
            )}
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
            {session?.authenticated && (
              <Button variant="ghost" aria-label="Sign out" onClick={() => void handleLogout()}>
                <LogOut className="h-4 w-4" aria-hidden="true" />
                <span className="hidden sm:inline">Sign Out</span>
              </Button>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 pb-24 pt-6 sm:pb-10">
        {!isOnline && (
          <div
            role="status"
            className="mb-4 flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/60 dark:text-amber-200"
          >
            <WifiOff className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              Offline mode: cached shell and local IndexedDB documents remain viewable. AI planning,
              uploads, and server conversions require an internet connection.
            </span>
          </div>
        )}

        {globalError && isOnline && (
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
            documents={documents}
            storageUsageBytes={storageUsageBytes}
            uploading={uploading}
            uploadProgress={uploadProgress}
            uploadError={uploadError}
            onUploadFile={handleUploadFile}
            onOpenDocument={(id) => {
              setActiveDocumentId(id);
              setActiveTab("workspace");
            }}
            onRenameDocument={handleRenameDocument}
            onDeleteDocument={handleDeleteDocument}
            onClearAllData={handleClearAllData}
          />
        ) : (
          <WorkspacePage
            config={config}
            activeDocument={activeDocument}
            uploading={uploading}
            uploadProgress={uploadProgress}
            uploadError={uploadError}
            onUploadFile={handleUploadFile}
            onUpdateDocument={handleUpdateDocument}
          />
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
