import { FileText, HardDrive, History, ShieldCheck, Sparkles, Trash2 } from "lucide-react";
import { FileDropzone } from "../components/FileDropzone";
import { Badge, Button, Card } from "../components/ui";
import type { HealthStatus, PublicConfig } from "../types/api";
import type { StoredDocumentRecord } from "../types/document";

interface DashboardPageProps {
  health: HealthStatus | null;
  config: PublicConfig | null;
  documents: StoredDocumentRecord[];
  uploading: boolean;
  uploadProgress: number;
  uploadError: string | null;
  onUploadFile: (file: File) => Promise<void>;
  onOpenDocument: (documentId: string) => void;
  onDeleteDocument: (documentId: string) => Promise<void>;
}

export function DashboardPage({
  health,
  config,
  documents,
  uploading,
  uploadProgress,
  uploadError,
  onUploadFile,
  onOpenDocument,
  onDeleteDocument,
}: DashboardPageProps) {
  return (
    <div className="space-y-6">
      <Card className="border-0 bg-gradient-to-br from-indigo-600 to-blue-700 text-white">
        <div className="space-y-2">
          <Badge tone="info">Stateless Backend • Local IndexedDB</Badge>
          <h1 className="text-2xl font-bold tracking-tight">
            Edit lab manuals, reports &amp; PDFs safely
          </h1>
          <p className="max-w-2xl text-sm text-indigo-100">
            Upload a DOCX or PDF to extract structure and preview pages immediately. Originals are
            stored separately in your browser&apos;s IndexedDB and remain untouched.
          </p>
        </div>
      </Card>

      <Card className="space-y-3">
        <h2 className="text-base font-semibold">Upload Document</h2>
        <FileDropzone
          maxUploadMb={config?.max_upload_mb ?? 15}
          uploading={uploading}
          progress={uploadProgress}
          error={uploadError}
          onFileSelected={onUploadFile}
        />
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
          </p>
        </Card>

        <Card className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold">Upload &amp; Engine Limits</span>
            <Sparkles className="h-4 w-4 text-indigo-600" aria-hidden="true" />
          </div>
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Max {config?.max_upload_mb ?? 15} MB • {config?.max_document_pages ?? 60} pages •
            Gemini {config?.gemini_configured ? "ready" : "pending key"}
          </p>
        </Card>

        <Card className="space-y-2 sm:col-span-2 lg:col-span-1">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold">Browser Storage</span>
            <HardDrive className="h-4 w-4 text-emerald-600" aria-hidden="true" />
          </div>
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Device-local IndexedDB storage; documents do not sync across devices automatically.
          </p>
        </Card>
      </div>

      <Card className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-slate-500" aria-hidden="true" />
            <h2 className="text-base font-semibold">Saved Documents</h2>
          </div>
          <Badge>{documents.length} saved locally</Badge>
        </div>

        {documents.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 p-6 text-center dark:border-slate-700">
            <p className="text-sm text-slate-600 dark:text-slate-400">
              No documents saved yet. Upload a PDF or DOCX above to preview and inspect it.
            </p>
            <div className="mt-3 flex items-center justify-center gap-2 text-xs text-slate-500">
              <ShieldCheck className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              <span>Originals are always preserved as immutable revisions.</span>
            </div>
          </div>
        ) : (
          <ul className="divide-y divide-slate-100 dark:divide-slate-800">
            {documents.map((doc) => (
              <li
                key={doc.documentId}
                className="flex flex-col gap-3 py-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex items-start gap-3">
                  <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950 dark:text-indigo-400">
                    <FileText className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold">{doc.name}</p>
                    <p className="text-xs text-slate-500">
                      {doc.format.toUpperCase()} • {doc.analysis.page_count} page(s) •{" "}
                      {doc.revisions.length} revision(s)
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button variant="secondary" onClick={() => onOpenDocument(doc.documentId)}>
                    Open Workspace
                  </Button>
                  <Button
                    variant="ghost"
                    aria-label={`Delete ${doc.name}`}
                    onClick={() => void onDeleteDocument(doc.documentId)}
                  >
                    <Trash2 className="h-4 w-4 text-rose-600" aria-hidden="true" />
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
