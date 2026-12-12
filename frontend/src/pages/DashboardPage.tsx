import { useState } from "react";
import {
  Check,
  Edit3,
  FileText,
  HardDrive,
  History,
  Info,
  ShieldCheck,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { FileDropzone } from "../components/FileDropzone";
import { Badge, Button, Card } from "../components/ui";
import type { HealthStatus, PublicConfig } from "../types/api";
import type { StoredDocumentRecord } from "../types/document";

interface DashboardPageProps {
  health: HealthStatus | null;
  config: PublicConfig | null;
  documents: StoredDocumentRecord[];
  storageUsageBytes: number | null;
  uploading: boolean;
  uploadProgress: number;
  uploadError: string | null;
  onUploadFile: (file: File) => Promise<void>;
  onOpenDocument: (documentId: string) => void;
  onRenameDocument: (documentId: string, newName: string) => Promise<void>;
  onDeleteDocument: (documentId: string) => Promise<void>;
  onClearAllData: () => Promise<void>;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function DashboardPage({
  health,
  config,
  documents,
  storageUsageBytes,
  uploading,
  uploadProgress,
  uploadError,
  onUploadFile,
  onOpenDocument,
  onRenameDocument,
  onDeleteDocument,
  onClearAllData,
}: DashboardPageProps) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draftName, setDraftName] = useState("");
  const [confirmClearAll, setConfirmClearAll] = useState(false);

  const startRename = (doc: StoredDocumentRecord) => {
    setEditingId(doc.documentId);
    setDraftName(doc.name);
  };

  const commitRename = async (docId: string) => {
    const trimmed = draftName.trim();
    if (trimmed) {
      await onRenameDocument(docId, trimmed);
    }
    setEditingId(null);
  };

  return (
    <div className="space-y-6">
      <Card className="border-0 bg-gradient-to-br from-indigo-600 to-blue-700 text-white">
        <div className="space-y-2">
          <Badge tone="info">Stateless Backend • Local IndexedDB PWA</Badge>
          <h1 className="text-2xl font-bold tracking-tight">
            Edit lab manuals, reports &amp; PDFs safely
          </h1>
          <p className="max-w-2xl text-sm text-indigo-100">
            Upload a DOCX or PDF, review AI-structured edit plans, approve changes, inspect
            before-and-after previews, and export verified files.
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
            {storageUsageBytes !== null
              ? `${formatBytes(storageUsageBytes)} used in IndexedDB`
              : "Device-local IndexedDB storage"}
            . Does not sync across devices.
          </p>
        </Card>
      </div>

      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-slate-500" aria-hidden="true" />
            <h2 className="text-base font-semibold">Recent Documents</h2>
            <Badge>{documents.length} saved</Badge>
          </div>

          {documents.length > 0 && (
            <div>
              {confirmClearAll ? (
                <div className="flex items-center gap-2">
                  <span className="text-xs text-rose-600">Erase all local documents?</span>
                  <Button
                    type="button"
                    variant="danger"
                    onClick={() => {
                      setConfirmClearAll(false);
                      void onClearAllData();
                    }}
                    className="min-h-[36px] px-3 py-1 text-xs"
                  >
                    Confirm Delete All
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={() => setConfirmClearAll(false)}
                    className="min-h-[36px] px-2 py-1 text-xs"
                  >
                    Cancel
                  </Button>
                </div>
              ) : (
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => setConfirmClearAll(true)}
                  className="min-h-[36px] px-3 py-1 text-xs text-rose-600"
                >
                  Delete All Data
                </Button>
              )}
            </div>
          )}
        </div>

        {documents.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 p-6 text-center dark:border-slate-700">
            <p className="text-sm text-slate-600 dark:text-slate-400">
              No documents saved yet. Upload a PDF or DOCX above to preview and edit it.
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
                <div className="flex min-w-0 items-start gap-3">
                  <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950 dark:text-indigo-400">
                    <FileText className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div className="min-w-0 flex-1">
                    {editingId === doc.documentId ? (
                      <div className="flex items-center gap-1.5">
                        <input
                          type="text"
                          aria-label="New document name"
                          value={draftName}
                          onChange={(e) => setDraftName(e.target.value)}
                          className="min-h-[36px] w-full max-w-xs rounded-lg border border-indigo-400 bg-white px-2.5 text-sm dark:bg-slate-950"
                        />
                        <Button
                          type="button"
                          variant="secondary"
                          aria-label="Save name"
                          onClick={() => void commitRename(doc.documentId)}
                          className="min-h-[36px] px-2 py-1"
                        >
                          <Check className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                        </Button>
                        <Button
                          type="button"
                          variant="ghost"
                          aria-label="Cancel rename"
                          onClick={() => setEditingId(null)}
                          className="min-h-[36px] px-2 py-1"
                        >
                          <X className="h-4 w-4" aria-hidden="true" />
                        </Button>
                      </div>
                    ) : (
                      <p className="truncate text-sm font-semibold">{doc.name}</p>
                    )}
                    <p className="text-xs text-slate-500">
                      {doc.format.toUpperCase()} • {doc.analysis.page_count} page(s) •{" "}
                      {doc.revisions.length} revision(s) • Updated{" "}
                      {new Date(doc.updatedAt).toLocaleDateString()}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-1.5">
                  <Button variant="secondary" onClick={() => onOpenDocument(doc.documentId)}>
                    Open Workspace
                  </Button>
                  <Button
                    variant="ghost"
                    aria-label={`Rename ${doc.name}`}
                    onClick={() => startRename(doc)}
                  >
                    <Edit3 className="h-4 w-4 text-slate-500" aria-hidden="true" />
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

      <div className="flex items-start gap-2.5 rounded-2xl border border-slate-200 bg-white p-4 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" aria-hidden="true" />
        <p>
          <strong>Privacy &amp; Local Persistence Notice:</strong> Your uploaded documents and
          revision history stay in this browser&apos;s IndexedDB storage and do not sync across
          devices. When you submit an AI edit prompt, only relevant document excerpts are sent to the
          backend and Google&apos;s Gemini Developer API to generate your structured plan.
        </p>
      </div>
    </div>
  );
}
