import { FileUp, HardDrive, History, ShieldCheck, Sparkles } from "lucide-react";
import { Badge, Button, Card } from "../components/ui";
import type { HealthStatus, PublicConfig } from "../types/api";

interface DashboardPageProps {
  health: HealthStatus | null;
  config: PublicConfig | null;
  onOpenWorkspace: () => void;
}

export function DashboardPage({ health, config, onOpenWorkspace }: DashboardPageProps) {
  return (
    <div className="space-y-6">
      <Card className="bg-gradient-to-br from-indigo-600 to-blue-700 text-white border-0">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-2">
            <Badge tone="info">Phase 1 Foundation Ready</Badge>
            <h1 className="text-2xl font-bold tracking-tight">
              Edit lab manuals, reports &amp; PDFs safely
            </h1>
            <p className="max-w-xl text-sm text-indigo-100">
              Upload DOCX or PDF files, review AI-structured edit plans before any change is
              applied, compare original vs. revised previews, and export cleanly.
            </p>
          </div>
          <Button
            variant="secondary"
            onClick={onOpenWorkspace}
            className="shrink-0 border-0 bg-white text-indigo-700 hover:bg-indigo-50"
          >
            <FileUp className="h-4 w-4" aria-hidden="true" />
            Open Workspace
          </Button>
        </div>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Card className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold">Backend Connection</span>
            <Badge tone={health?.status === "ok" ? "success" : "warning"}>
              {health?.status === "ok" ? "Connected" : "Checking"}
            </Badge>
          </div>
          <p className="text-xs text-slate-600 dark:text-slate-400">
            API v{health?.version ?? "0.1.0"} • {health?.environment ?? "development"} • Stateless
            execution
          </p>
        </Card>

        <Card className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold">Upload &amp; Engine Limits</span>
            <Sparkles className="h-4 w-4 text-indigo-600" aria-hidden="true" />
          </div>
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Max {config?.max_upload_mb ?? 15} MB • {config?.max_document_pages ?? 60} pages •
            Gemini {config?.gemini_configured ? "configured" : "pending key"}
          </p>
        </Card>

        <Card className="space-y-2 sm:col-span-2 lg:col-span-1">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold">Browser Storage</span>
            <HardDrive className="h-4 w-4 text-emerald-600" aria-hidden="true" />
          </div>
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Local IndexedDB persistence (device-local; never syncs across devices automatically).
          </p>
        </Card>
      </div>

      <Card className="space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-slate-500" aria-hidden="true" />
            <h2 className="text-base font-semibold">Recent Documents</h2>
          </div>
          <Badge>0 saved locally</Badge>
        </div>
        <div className="rounded-xl border border-dashed border-slate-300 p-6 text-center dark:border-slate-700">
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Document upload, IndexedDB persistence, and live preview arrive in Phase 2.
          </p>
          <div className="mt-3 flex items-center justify-center gap-2 text-xs text-slate-500">
            <ShieldCheck className="h-4 w-4 text-emerald-600" aria-hidden="true" />
            <span>Originals are always preserved as immutable revisions.</span>
          </div>
        </div>
      </Card>
    </div>
  );
}
