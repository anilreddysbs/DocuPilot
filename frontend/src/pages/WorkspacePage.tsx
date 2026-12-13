import { useEffect, useRef, useState } from "react";
import { Columns2, Download, Eye, FileDiff, FileText, Sparkles } from "lucide-react";
import { AiStatusCard } from "../components/AiStatusCard";
import { DiffViewer } from "../components/DiffViewer";
import { DocumentAnalysisPanel } from "../components/DocumentAnalysisPanel";
import { DocxPreview } from "../components/DocxPreview";
import { FileDropzone } from "../components/FileDropzone";
import { PdfPreview } from "../components/PdfPreview";
import { PromptPlanner } from "../components/PromptPlanner";
import { RevisionHistoryPanel } from "../components/RevisionHistoryPanel";
import { Badge, Button, Card } from "../components/ui";
import { apiClient, base64ToBlob } from "../services/api";
import { getDocumentRecord } from "../services/storage";
import type { PublicConfig } from "../types/api";
import type { DocumentFormat, RevisionRecord, StoredDocumentRecord } from "../types/document";
import type { AIStatusResponse, EditPlan } from "../types/plan";

interface WorkspacePageProps {
  config: PublicConfig | null;
  activeDocument: StoredDocumentRecord | null;
  uploading: boolean;
  uploadProgress: number;
  uploadError: string | null;
  onUploadFile: (file: File) => Promise<void>;
  onUpdateDocument: (updated: StoredDocumentRecord) => Promise<void>;
}

type MobilePreviewTab = "updated" | "original" | "changes";

export function WorkspacePage({
  config,
  activeDocument,
  uploading,
  uploadProgress,
  uploadError,
  onUploadFile,
  onUpdateDocument,
}: WorkspacePageProps) {
  const [planning, setPlanning] = useState(false);
  const [applying, setApplying] = useState(false);
  const [exportingFormat, setExportingFormat] = useState<DocumentFormat | null>(null);
  const [planError, setPlanError] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [plan, setPlan] = useState<EditPlan | null>(null);
  const [aiStatus, setAiStatus] = useState<AIStatusResponse | null>(null);
  const [aiRefreshing, setAiRefreshing] = useState(false);
  const [aiStatusError, setAiStatusError] = useState<string | null>(null);
  const [lastPrompt, setLastPrompt] = useState("");
  const [mobileTab, setMobileTab] = useState<MobilePreviewTab>("updated");
  const [sideBySide, setSideBySide] = useState(true);
  const activeSourceKeyRef = useRef("");
  activeSourceKeyRef.current = activeDocument
    ? `${activeDocument.documentId}:${activeDocument.activeRevisionId}`
    : "";

  useEffect(() => {
    let active = true;
    apiClient
      .getAiStatus()
      .then((res) => {
        if (active) setAiStatus(res);
      })
      .catch(() => {
        // Non-blocking status fetch
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    setPlan(null);
    setPlanError(null);
    setLastPrompt("");
  }, [activeDocument?.documentId, activeDocument?.activeRevisionId]);

  const handleRefreshAiModels = async () => {
    setAiRefreshing(true);
    setAiStatusError(null);
    try {
      const updated = await apiClient.refreshAiModels();
      setAiStatus(updated);
    } catch (err) {
      setAiStatusError(
        err instanceof Error ? err.message : "Unable to refresh AI model registry."
      );
    } finally {
      setAiRefreshing(false);
    }
  };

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

  const originalRevision = activeDocument.revisions[0];
  const activeRevision =
    activeDocument.revisions.find((r) => r.revisionId === activeDocument.activeRevisionId) ??
    activeDocument.revisions[activeDocument.revisions.length - 1];

  const activeAnalysis = activeRevision?.analysis ?? activeDocument.analysis;
  const activeBlob = activeRevision?.blob ?? activeDocument.originalBlob;

  const handleGeneratePlan = async (prompt: string) => {
    setPlanning(true);
    setPlanError(null);
    setActionError(null);
    setLastPrompt(prompt);
    const sourceKey = activeSourceKeyRef.current;
    try {
      const nextPlan = await apiClient.generatePlan(prompt, activeAnalysis);
      if (activeSourceKeyRef.current !== sourceKey) return;
      setPlan(nextPlan);
      const updatedStatus = await apiClient.getAiStatus().catch(() => null);
      if (activeSourceKeyRef.current === sourceKey && updatedStatus) setAiStatus(updatedStatus);
    } catch (err) {
      if (activeSourceKeyRef.current !== sourceKey) return;
      setPlanError(err instanceof Error ? err.message : "Failed to generate edit plan.");
      const updatedStatus = await apiClient.getAiStatus().catch(() => null);
      if (activeSourceKeyRef.current === sourceKey && updatedStatus) setAiStatus(updatedStatus);
    } finally {
      setPlanning(false);
    }
  };

  const handleApplyApproved = async (approvedPlan: EditPlan, approvedIds: string[]) => {
    if (
      approvedPlan.document_id !== activeDocument.documentId ||
      approvedPlan.document_format !== activeDocument.format ||
      approvedPlan.source_sha256 !== activeAnalysis.sha256
    ) {
      setPlan(null);
      setActionError("This plan belongs to a different document revision. Generate a fresh plan before applying.");
      return;
    }
    setApplying(true);
    setActionError(null);
    setActionMessage(null);
    try {
      const res = await apiClient.applyApprovedEdits(
        activeBlob,
        activeDocument.name,
        approvedPlan,
        approvedIds
      );
      const latestDocument = await getDocumentRecord(activeDocument.documentId);
      if (!latestDocument) {
        throw new Error("This document was deleted while the edit was running. The result was not saved.");
      }
      const nextBlob = base64ToBlob(res.file_base64, res.mime_type);
      const maxNum = latestDocument.revisions.reduce(
        (acc, revision) => Math.max(acc, revision.revisionNumber),
        0
      );
      const nextNum = maxNum + 1;
      const nextRevId = `${activeDocument.documentId}-rev-${nextNum}-${Date.now()}`;
      const opsSummary = approvedPlan.operations
        .filter((o) => approvedIds.includes(o.operation_id))
        .map((o) => o.description);

      const newRevision: RevisionRecord = {
        revisionId: nextRevId,
        revisionNumber: nextNum,
        createdAt: new Date().toISOString(),
        prompt: lastPrompt || approvedPlan.summary,
        operationsSummary: opsSummary,
        blob: nextBlob,
        sha256: res.sha256,
        analysis: res.analysis,
        qaPassed: res.qa_report.passed,
        qaSummary: `${res.qa_report.operations_applied} applied, ${res.qa_report.operations_skipped} skipped`,
        qaReport: res.qa_report,
        diffItems: res.diff_items,
        warnings: res.qa_report.warnings,
      };

      const selectionChangedWhileApplying =
        latestDocument.activeRevisionId !== activeDocument.activeRevisionId;
      const updatedDocument: StoredDocumentRecord = {
        ...latestDocument,
        updatedAt: new Date().toISOString(),
        analysis: selectionChangedWhileApplying ? latestDocument.analysis : res.analysis,
        revisions: [...latestDocument.revisions, newRevision],
        activeRevisionId: selectionChangedWhileApplying
          ? latestDocument.activeRevisionId
          : nextRevId,
      };
      await onUpdateDocument(updatedDocument);

      setPlan(null);
      setMobileTab("updated");
      setActionMessage(
        `Created Revision #${nextNum} (${res.qa_report.operations_applied} operation(s) applied).`
      );
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to apply approved edits.");
    } finally {
      setApplying(false);
    }
  };

  const handleSelectRevision = async (revisionId: string) => {
    const target = activeDocument.revisions.find((r) => r.revisionId === revisionId);
    if (!target) return;
    await onUpdateDocument({
      ...activeDocument,
      updatedAt: new Date().toISOString(),
      activeRevisionId: revisionId,
      analysis: target.analysis ?? activeDocument.analysis,
    });
    setActionMessage(
      target.revisionNumber === 0
        ? "Viewing Original (#0) document."
        : `Restored Revision #${target.revisionNumber}.`
    );
  };

  const handleUndo = async () => {
    const idx = activeDocument.revisions.findIndex(
      (r) => r.revisionId === activeDocument.activeRevisionId
    );
    const prev = idx > 0 ? activeDocument.revisions[idx - 1] : activeDocument.revisions[0];
    if (prev) {
      await handleSelectRevision(prev.revisionId);
    }
  };

  const handleDeleteRevision = async (revisionId: string) => {
    const remaining = activeDocument.revisions.filter((r) => r.revisionId !== revisionId);
    if (remaining.length === 0) return;
    const nextActive =
      activeDocument.activeRevisionId === revisionId
        ? remaining[remaining.length - 1]
        : activeRevision;
    await onUpdateDocument({
      ...activeDocument,
      updatedAt: new Date().toISOString(),
      revisions: remaining,
      activeRevisionId: nextActive.revisionId,
      analysis: nextActive.analysis ?? activeDocument.analysis,
    });
  };

  const handleExport = async (targetFormat: DocumentFormat, exportOriginal = false) => {
    setExportingFormat(targetFormat);
    setActionError(null);
    setActionMessage(null);
    try {
      const sourceBlob = exportOriginal
        ? originalRevision?.blob ?? activeDocument.originalBlob
        : activeBlob;
      let downloadBlob = sourceBlob;
      let downloadName = activeDocument.name;
      let warningText = "";

      if (targetFormat !== activeDocument.format) {
        const converted = await apiClient.convertDocument(
          sourceBlob,
          activeDocument.name,
          targetFormat
        );
        downloadBlob = base64ToBlob(converted.file_base64, converted.export.mime_type);
        downloadName = converted.export.filename;
        if (converted.export.warnings.length > 0) {
          warningText = ` (${converted.export.warnings[0]})`;
        }
      } else {
        const stem = activeDocument.name.replace(/\.[^.]+$/, "");
        const suffix =
          !exportOriginal && activeRevision && activeRevision.revisionNumber > 0
            ? `_rev${activeRevision.revisionNumber}`
            : "_original";
        downloadName = `${stem}${suffix}.${targetFormat}`;
      }

      const url = URL.createObjectURL(downloadBlob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = downloadName;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      setActionMessage(`Downloaded ${downloadName}${warningText}`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Export failed.");
    } finally {
      setExportingFormat(null);
    }
  };

  const renderPreview = (blob: Blob, label: string) =>
    activeDocument.format === "pdf" ? (
      <PdfPreview blob={blob} title={`${activeDocument.name} (${label})`} />
    ) : (
      <DocxPreview blob={blob} />
    );

  const canCompare = activeDocument.revisions.length > 1;
  const supportsPdfExport =
    activeDocument.format === "pdf" || Boolean(config?.libreoffice_available);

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
              Active:{" "}
              {activeRevision?.revisionNumber === 0
                ? "Original (#0)"
                : `Revision #${activeRevision?.revisionNumber ?? 0}`}{" "}
              • Original always preserved
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="ghost"
            onClick={() => void handleExport(activeDocument.format, true)}
            className="min-h-[40px] px-3 py-1.5 text-xs"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Original
          </Button>
          <Button
            type="button"
            variant="secondary"
            loading={exportingFormat === "docx"}
            onClick={() => void handleExport("docx")}
            className="min-h-[40px] px-3 py-1.5 text-xs"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Export DOCX
          </Button>
          {supportsPdfExport && (
            <Button
              type="button"
              variant="primary"
              loading={exportingFormat === "pdf"}
              onClick={() => void handleExport("pdf")}
              className="min-h-[40px] px-3 py-1.5 text-xs"
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              Export PDF
            </Button>
          )}
        </div>
      </div>

      {actionMessage && (
        <div
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200"
        >
          {actionMessage}
        </div>
      )}

      {actionError && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/60 dark:text-rose-300"
        >
          {actionError}
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-5">
          <PromptPlanner
            analysis={activeAnalysis}
            geminiConfigured={Boolean(aiStatus?.gemini_configured ?? config?.gemini_configured)}
            planning={planning}
            applying={applying}
            planError={planError}
            plan={plan}
            onGeneratePlan={handleGeneratePlan}
            onRejectPlan={() => setPlan(null)}
            onApplyApproved={handleApplyApproved}
          />

          <AiStatusCard
            status={aiStatus}
            refreshing={aiRefreshing}
            error={aiStatusError}
            onRefresh={handleRefreshAiModels}
          />

          <RevisionHistoryPanel
            revisions={activeDocument.revisions}
            activeRevisionId={activeDocument.activeRevisionId}
            onSelectRevision={(id) => void handleSelectRevision(id)}
            onUndoLastRevision={() => void handleUndo()}
            onDeleteRevision={(id) => void handleDeleteRevision(id)}
          />

          <DocumentAnalysisPanel analysis={activeAnalysis} />
        </div>

        <div className="space-y-4 lg:col-span-7">
          {/* Mobile preview & diff tabs */}
          <div className="flex gap-1.5 rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-800 dark:bg-slate-900 lg:hidden">
            <button
              type="button"
              onClick={() => setMobileTab("updated")}
              className={`min-h-[40px] flex-1 rounded-lg text-xs font-medium transition ${
                mobileTab === "updated"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 dark:text-slate-300"
              }`}
            >
              Updated
            </button>
            <button
              type="button"
              onClick={() => setMobileTab("original")}
              className={`min-h-[40px] flex-1 rounded-lg text-xs font-medium transition ${
                mobileTab === "original"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 dark:text-slate-300"
              }`}
            >
              Original
            </button>
            <button
              type="button"
              onClick={() => setMobileTab("changes")}
              className={`min-h-[40px] flex-1 rounded-lg text-xs font-medium transition ${
                mobileTab === "changes"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 dark:text-slate-300"
              }`}
            >
              Changes ({activeRevision?.diffItems?.length ?? 0})
            </button>
          </div>

          {/* Mobile content */}
          <div className="lg:hidden">
            {mobileTab === "changes" ? (
              <DiffViewer
                diffItems={activeRevision?.diffItems ?? []}
                qaReport={activeRevision?.qaReport}
              />
            ) : mobileTab === "original" ? (
              <Card className="space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold">Original Document</span>
                  <Badge>Original (#0)</Badge>
                </div>
                {renderPreview(originalRevision?.blob ?? activeDocument.originalBlob, "Original")}
              </Card>
            ) : (
              <Card className="space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold">Updated Preview</span>
                  <Badge tone="info">
                    {activeRevision?.revisionNumber === 0
                      ? "Original (#0)"
                      : `Revision #${activeRevision?.revisionNumber ?? 0}`}
                  </Badge>
                </div>
                {renderPreview(activeBlob, `Rev ${activeRevision?.revisionNumber ?? 0}`)}
              </Card>
            )}
          </div>

          {/* Desktop side-by-side comparison + diff */}
          <div className="hidden space-y-4 lg:block">
            <Card className="space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Eye className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                  <h2 className="text-sm font-semibold">
                    {canCompare && sideBySide
                      ? "Original vs. Updated Preview"
                      : "Document Preview"}
                  </h2>
                </div>
                <div className="flex items-center gap-2">
                  {canCompare && (
                    <Button
                      type="button"
                      variant="ghost"
                      onClick={() => setSideBySide((s) => !s)}
                      className="min-h-[36px] px-2.5 py-1 text-xs"
                    >
                      <Columns2 className="h-3.5 w-3.5" aria-hidden="true" />
                      {sideBySide ? "Single View" : "Side-by-Side"}
                    </Button>
                  )}
                  <Badge tone="info">
                    {activeRevision?.revisionNumber === 0
                      ? "Original (#0)"
                      : `Revision #${activeRevision?.revisionNumber ?? 0}`}
                  </Badge>
                </div>
              </div>

              {canCompare && sideBySide ? (
                <div className="grid gap-4 xl:grid-cols-2">
                  <div className="space-y-2">
                    <div className="flex items-center justify-between text-xs font-medium text-slate-600 dark:text-slate-400">
                      <span>Original (#0)</span>
                      <Sparkles className="h-3.5 w-3.5 opacity-0" aria-hidden="true" />
                    </div>
                    {renderPreview(originalRevision?.blob ?? activeDocument.originalBlob, "Original")}
                  </div>
                  <div className="space-y-2">
                    <div className="flex items-center justify-between text-xs font-medium text-indigo-600 dark:text-indigo-400">
                      <span>Updated (Revision #{activeRevision?.revisionNumber ?? 0})</span>
                      <FileDiff className="h-3.5 w-3.5" aria-hidden="true" />
                    </div>
                    {renderPreview(activeBlob, `Rev ${activeRevision?.revisionNumber ?? 0}`)}
                  </div>
                </div>
              ) : (
                renderPreview(activeBlob, `Rev ${activeRevision?.revisionNumber ?? 0}`)
              )}
            </Card>

            <DiffViewer
              diffItems={activeRevision?.diffItems ?? []}
              qaReport={activeRevision?.qaReport}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
