import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import App from "./App";
import { apiClient } from "./services/api";

vi.mock("./services/api", async () => {
  const actual = await vi.importActual<typeof import("./services/api")>("./services/api");
  return {
    ...actual,
    apiClient: {
      getHealth: vi.fn(),
      getConfig: vi.fn(),
      getSession: vi.fn(),
      login: vi.fn(),
      logout: vi.fn(),
      analyzeDocument: vi.fn(),
    },
  };
});

vi.mock("./components/PdfPreview", () => ({
  PdfPreview: ({ title }: { title?: string }) => <div>PDF Preview Mock: {title}</div>,
}));

vi.mock("./components/DocxPreview", () => ({
  DocxPreview: () => <div>DOCX Preview Mock</div>,
}));

const mockedClient = vi.mocked(apiClient);

describe("DocuPilot Phase 2 upload & preview flow", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedClient.getHealth.mockResolvedValue({
      status: "ok",
      app_name: "DocuPilot",
      version: "0.1.0",
      environment: "development",
      stateless_server: true,
    });
    mockedClient.getConfig.mockResolvedValue({
      app_name: "DocuPilot",
      environment: "development",
      auth_required: true,
      max_upload_mb: 15,
      max_document_pages: 60,
      gemini_configured: false,
      gemini_model: "gemini-4-hydrogen",
      libreoffice_available: true,
      storage_mode: "browser_indexeddb",
      using_dev_default_password: true,
    });
  });

  it("renders login gate, authenticates, and rejects unsupported file extension client-side", async () => {
    mockedClient.getSession.mockResolvedValue({
      authenticated: false,
      expires_at: null,
      environment: "development",
    });
    mockedClient.login.mockResolvedValue({
      authenticated: true,
      expires_at: 9999999999,
      environment: "development",
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByLabelText(/access password/i)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/access password/i), {
      target: { value: "docupilot-dev" },
    });
    fireEvent.click(screen.getByRole("button", { name: /unlock workspace/i }));

    await waitFor(() => {
      expect(screen.getByText(/upload document/i)).toBeInTheDocument();
    });

    const input = screen.getByLabelText(/upload pdf or docx file/i);
    const badFile = new File(["hello"], "notes.txt", { type: "text/plain" });
    fireEvent.change(input, { target: { files: [badFile] } });

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/unsupported file format/i);
    });
  });
});
