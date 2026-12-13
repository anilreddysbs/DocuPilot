import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { WorkspacePage } from "./WorkspacePage";
import { apiClient } from "../services/api";
import { getDocumentRecord } from "../services/storage";
import type { PublicConfig } from "../types/api";
import type { StoredDocumentRecord } from "../types/document";

vi.mock("../services/api", async () => {
  const actual = await vi.importActual<typeof import("../services/api")>("../services/api");
  return {
    ...actual,
    apiClient: {
      getAiStatus: vi.fn(),
      refreshAiModels: vi.fn(),
      generatePlan: vi.fn(),
      applyApprovedEdits: vi.fn(),
      convertDocument: vi.fn(),
    },
  };
});

vi.mock("../services/storage", async () => {
  const actual = await vi.importActual<typeof import("../services/storage")>(
    "../services/storage"
  );
  return { ...actual, getDocumentRecord: vi.fn() };
});

vi.mock("../components/DocxPreview", () => ({
  DocxPreview: () => <div data-testid="docx-preview">DOCX Preview</div>,
}));

vi.mock("../components/PdfPreview", () => ({
  PdfPreview: ({ title }: { title?: string }) => <div>PDF Preview: {title}</div>,
}));

const mockedClient = vi.mocked(apiClient);
const mockedGetDocumentRecord = vi.mocked(getDocumentRecord);

const config: PublicConfig = {
  app_name: "DocuPilot",
  environment: "test",
  auth_required: true,
  max_upload_mb: 15,
  max_document_pages: 60,
  gemini_configured: true,
  gemini_model: "gemini-4-hydrogen",
  libreoffice_available: true,
  storage_mode: "browser_indexeddb",
  using_dev_default_password: false,
};

function createDocRecord(): StoredDocumentRecord {
  const origBlob = new Blob(["orig-docx"], {
    type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  });
  return {
    documentId: "doc-1",
    name: "lab_manual.docx",
    format: "docx",
    createdAt: "2026-12-12T10:00:00.000Z",
    updatedAt: "2026-12-12T10:00:00.000Z",
    originalBlob: origBlob,
    activeRevisionId: "rev-0",
    analysis: {
      document_id: "doc-1",
      filename: "lab_manual.docx",
      format: "docx",
      file_size_bytes: 100,
      sha256: "orig-sha",
      page_count: 1,
      is_searchable: true,
      is_scanned: false,
      scanned_pages: [],
      metadata: { title: "Lab", author: "", subject: "", creator: "" },
      headings: [],
      blocks: [],
      tables: [],
      sections: [],
      warnings: [],
      total_words: 20,
      total_chars: 120,
    },
    revisions: [
      {
        revisionId: "rev-0",
        revisionNumber: 0,
        createdAt: "2026-12-12T10:00:00.000Z",
        prompt: "Original upload",
        operationsSummary: ["Original"],
        blob: origBlob,
        qaPassed: true,
      },
    ],
  };
}

describe("WorkspacePage Phase 6 live preview and versioning", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedClient.getAiStatus.mockResolvedValue({
      gemini_configured: true,
      auto_fallback_enabled: true,
      allow_preview_models: false,
      primary_model: "gemini-3.8-flash",
      configured_fallbacks: ["gemini-3.6-flash", "gemini-3.1-flash-lite"],
      allowed_models: ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.1-flash-lite"],
      eligible_models: [
        {
          model_id: "gemini-3.8-flash",
          raw_name: "models/gemini-3.8-flash",
          display_name: "Gemini 3.8 Flash",
          description: "",
          supported_actions: ["generateContent"],
          supports_generate_content: true,
          is_preview_or_experimental: false,
          is_primary: true,
          priority_rank: 0,
        },
      ],
      cache_ttl_seconds: 21600,
      discovery_status: "ready",
      discovery_note: "Discovered 1 eligible model.",
      quota_disclaimer: "Model discovery confirms capability, not quota.",
      last_execution: null,
    });
  });

  it("applies approved edits to create Revision #1, renders diffs, and supports undo", async () => {
    let record = createDocRecord();
    mockedGetDocumentRecord.mockImplementation(async () => record);
    const onUpdateDocument = vi.fn(async (next: StoredDocumentRecord) => {
      record = next;
    });

    mockedClient.generatePlan.mockResolvedValue({
      plan_id: "plan-1",
      document_id: "doc-1",
      document_format: "docx",
      source_sha256: "orig-sha",
      summary: "Replace Old College with New College",
      operations: [
        {
          operation_id: "op-1",
          operation_type: "replace_text",
          description: "Replace Old College",
          target_scope: "all",
          old_text: "Old College",
          new_text: "New College",
          expected_matches: 1,
          protect_code_and_outputs: true,
          risks: [],
          requires_confirmation: true,
          ambiguous: false,
        },
      ],
      unsupported_operations: [],
      conflicts: [],
      clarification_questions: [],
      protected_sections_note: "Protected.",
      warnings: [],
      model_used: "gemini-4-hydrogen",
      requires_approval: true,
    });

    mockedClient.applyApprovedEdits.mockResolvedValue({
      filename: "lab_manual.docx",
      mime_type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      file_base64: btoa("revised-docx"),
      sha256: "rev-1-sha",
      qa_report: {
        passed: true,
        original_sha256: "orig-sha",
        revised_sha256: "rev-1-sha",
        file_readable: true,
        protected_sections_intact: true,
        operations_applied: 1,
        operations_skipped: 0,
        operations_failed: 0,
        checks: ["Re-opened DOCX successfully."],
        warnings: [],
        errors: [],
        operation_outcomes: [],
      },
      analysis: record.analysis,
      diff_items: [
        {
          block_id: "doc-p-1",
          change_type: "modified",
          before_text: "Old College",
          after_text: "New College",
          detail: "Text updated",
        },
      ],
    });

    const { rerender } = render(
      <WorkspacePage
        config={config}
        activeDocument={record}
        uploading={false}
        uploadProgress={0}
        uploadError={null}
        onUploadFile={vi.fn()}
        onUpdateDocument={onUpdateDocument}
      />
    );

    fireEvent.change(screen.getByLabelText(/describe one or more edits/i), {
      target: { value: "Replace Old College with New College" },
    });
    fireEvent.click(screen.getByRole("button", { name: /generate edit plan/i }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /apply 1 approved edit/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /apply 1 approved edit/i }));

    await waitFor(() => {
      expect(onUpdateDocument).toHaveBeenCalledTimes(1);
    });
    expect(record.revisions).toHaveLength(2);
    expect(record.revisions[0].revisionNumber).toBe(0);
    expect(record.revisions[1].revisionNumber).toBe(1);

    rerender(
      <WorkspacePage
        config={config}
        activeDocument={record}
        uploading={false}
        uploadProgress={0}
        uploadError={null}
        onUploadFile={vi.fn()}
        onUpdateDocument={onUpdateDocument}
      />
    );

    expect(screen.getByText(/revision history \(2\)/i)).toBeInTheDocument();
    expect(screen.getByText(/- Old College/i)).toBeInTheDocument();
    expect(screen.getByText(/\+ New College/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^undo$/i }));
    await waitFor(() => {
      expect(record.activeRevisionId).toBe("rev-0");
    });
  });
});
