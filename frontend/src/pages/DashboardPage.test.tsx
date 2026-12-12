import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { DashboardPage } from "./DashboardPage";
import type { PublicConfig } from "../types/api";
import type { StoredDocumentRecord } from "../types/document";

const sampleConfig: PublicConfig = {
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

const sampleDoc: StoredDocumentRecord = {
  documentId: "doc-1",
  name: "lab_manual.docx",
  format: "docx",
  createdAt: "2026-12-12T10:00:00.000Z",
  updatedAt: "2026-12-12T10:00:00.000Z",
  originalBlob: new Blob(["doc"]),
  activeRevisionId: "rev-0",
  analysis: {
    document_id: "doc-1",
    filename: "lab_manual.docx",
    format: "docx",
    file_size_bytes: 1200,
    sha256: "abc",
    page_count: 3,
    is_searchable: true,
    is_scanned: false,
    scanned_pages: [],
    metadata: { title: "", author: "", subject: "", creator: "" },
    headings: [],
    blocks: [],
    tables: [],
    sections: [],
    warnings: [],
    total_words: 50,
    total_chars: 300,
  },
  revisions: [
    {
      revisionId: "rev-0",
      revisionNumber: 0,
      createdAt: "2026-12-12T10:00:00.000Z",
      prompt: "Original",
      operationsSummary: ["Original"],
      blob: new Blob(["doc"]),
    },
  ],
};

describe("DashboardPage Phase 7 management & privacy", () => {
  it("supports inline document rename and confirmed Delete All Data", () => {
    const onRenameDocument = vi.fn().mockResolvedValue(undefined);
    const onClearAllData = vi.fn().mockResolvedValue(undefined);

    render(
      <DashboardPage
        health={{
          status: "ok",
          app_name: "DocuPilot",
          version: "0.1.0",
          environment: "test",
          stateless_server: true,
        }}
        config={sampleConfig}
        documents={[sampleDoc]}
        storageUsageBytes={2048}
        uploading={false}
        uploadProgress={0}
        uploadError={null}
        onUploadFile={vi.fn()}
        onOpenDocument={vi.fn()}
        onRenameDocument={onRenameDocument}
        onDeleteDocument={vi.fn()}
        onClearAllData={onClearAllData}
      />
    );

    expect(screen.getByText(/2\.0 KB used in IndexedDB/i)).toBeInTheDocument();
    expect(screen.getByText(/Privacy & Local Persistence Notice/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /rename lab_manual\.docx/i }));
    fireEvent.change(screen.getByLabelText(/new document name/i), {
      target: { value: "cs_lab_final" },
    });
    fireEvent.click(screen.getByRole("button", { name: /save name/i }));
    expect(onRenameDocument).toHaveBeenCalledWith("doc-1", "cs_lab_final");

    fireEvent.click(screen.getByRole("button", { name: /delete all data/i }));
    fireEvent.click(screen.getByRole("button", { name: /confirm delete all/i }));
    expect(onClearAllData).toHaveBeenCalled();
  });
});
