import { useState } from "react";
import { Eye, FileText } from "lucide-react";
import { DocumentAnalysisPanel } from "../components/DocumentAnalysisPanel";
import { DocxPreview } from "../components/DocxPreview";
import { FileDropzone } from "../components/FileDropzone";
import { PdfPreview } from "../components/PdfPreview";
import { PromptPlanner } from "../components/PromptPlanner";
import { Badge, Card } from "../components/ui";
import { apiClient } from "../services/api";
import type { PublicConfig } from "../types/api";
import type { StoredDocumentRecord } from "../types/document";
import type { EditPlan } from "../types/plan";

interface WorkspacePageProps {
  config: PublicConfig | null;
  activeDocument: StoredDocumentRecord | null;
  uploading: boolean;
  uploadProgress: number;
  uploadError: string | null;
  onUploadFile: (file: File) => Promise<void>;
}

export function WorkspacePage({
  config,
  activeDocument,
  uploading,
  uploadProgress,
  uploadError,
  onUploadFile,
}: WorkspacePageProps) {
  const [planning, setPlanning] = useState(false);
  const [planError, setPlanError] = useState<string | null>(null);
  const [plan, setPlan] = useState<EditPlan | null>(null);

  if (!activeDocument) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Document Workspace</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Upload a PDF or DOCX to extract its structure and preview every page before editing.
          </p>
        </div>

        <Card className="space-y-4">
          <FileDropzone
            maxUploadMb={config?.max_upload_mb ?? 15}
            uploading={uploading}
            progress={uploadProgress}
            error={uploadError}
            onFileSelected={onUploadFile}
          />
        </Card>
      </div>
    );
  }

  const activeRevision =
    activeDocument.revisions.find((r) => r.revisionId === activeDocument.activeRevisionId) ??
    activeDocument.revisions[activeDocument.revisions.length - 1];

  const previewBlob = activeRevision?.blob ?? activeDocument.originalBlob;

  const handleGeneratePlan = async (prompt: string) => {
    setPlanning(true);
    setPlanError(null);
    try {
      const nextPlan = await apiClient.generatePlan(prompt, activeDocument.analysis);
      setPlan(nextPlan);
    } catch (err) {
      setPlanError(err instanceof Error ? err.message : "Failed to generate edit plan.");
    } finally {
      setPlanning(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950 dark:text-indigo-400">
            <FileText className="h-4 w-4" aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <h1 className="truncate text-lg font-bold tracking-tight">{activeDocument.name}</h1>
            <p className="text-xs text-slate-500">
              Active revision: #{activeRevision?.revisionNumber ?? 0} (Original preserved)
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone="info">{activeDocument.format.toUpperCase()}</Badge>
          <Badge tone="success">Saved in IndexedDB</Badge>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-5">
          <DocumentAnalysisPanel analysis={activeDocument.analysis} />

          <PromptPlanner
            analysis={activeDocument.analysis}
            geminiConfigured={Boolean(config?.gemini_configured)}
            planning={planning}
            planError={planError}
            plan={plan}
            onGeneratePlan={handleGeneratePlan}
            onRejectPlan={() => setPlan(null)}
          />
        </div>

        <Card className="space-y-3 lg:col-span-7">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Eye className="h-4 w-4 text-indigo-600" aria-hidden="true" />
              <h2 className="text-sm font-semibold">Document Preview</h2>
            </div>
            <Badge>
              {activeRevision?.revisionNumber === 0
                ? "Original"
                : `Revision #${activeRevision?.revisionNumber ?? 0}`}
            </Badge>
          </div>

          {activeDocument.format === "pdf" ? (
            <PdfPreview blob={previewBlob} title={activeDocument.name} />
          ) : (
            <DocxPreview blob={previewBlob} />
          )}
        </Card>
      </div>
    </div>
  );
}
