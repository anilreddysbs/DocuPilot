import type { DocumentAnalysis, DocumentFormat } from "./document";

export interface OperationOutcome {
  operation_id: string;
  operation_type: string;
  status: "applied" | "skipped" | "failed";
  changes_count: number;
  message: string;
}

export interface DiffChangeItem {
  block_id: string;
  change_type: "modified" | "added" | "removed" | "formatted";
  before_text: string;
  after_text: string;
  detail: string;
}

export interface QAReport {
  passed: boolean;
  original_sha256: string;
  revised_sha256: string;
  file_readable: boolean;
  protected_sections_intact: boolean;
  operations_applied: number;
  operations_skipped: number;
  operations_failed: number;
  checks: string[];
  warnings: string[];
  errors: string[];
  operation_outcomes: OperationOutcome[];
}

export interface EditExecutionResponse {
  filename: string;
  mime_type: string;
  file_base64: string;
  sha256: string;
  qa_report: QAReport;
  analysis: DocumentAnalysis;
  diff_items: DiffChangeItem[];
}

export interface ExportResult {
  filename: string;
  target_format: DocumentFormat;
  mime_type: string;
  sha256: string;
  file_size_bytes: number;
  is_approximate: boolean;
  warnings: string[];
}

export interface ConvertResponse {
  export: ExportResult;
  file_base64: string;
}
