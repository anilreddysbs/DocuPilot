import type { DocumentFormat } from "./document";

export type OperationType =
  | "replace_text"
  | "rewrite_paragraph"
  | "fix_grammar_spelling"
  | "format_heading"
  | "format_text"
  | "format_paragraph"
  | "set_page_margins"
  | "edit_header_footer"
  | "edit_table_cell"
  | "pdf_remove_pages"
  | "pdf_reorder_pages"
  | "convert_pdf_to_docx";

export type OperationScope =
  | "all"
  | "body"
  | "headings"
  | "tables"
  | "headers"
  | "footers"
  | "block"
  | "page";

export interface FormattingOptions {
  bold?: boolean | null;
  italic?: boolean | null;
  underline?: boolean | null;
  font_name?: string | null;
  font_size_pt?: number | null;
  heading_level?: number | null;
  alignment?: "left" | "center" | "right" | "justify" | null;
  space_before_pt?: number | null;
  space_after_pt?: number | null;
  line_spacing?: number | null;
}

export interface MarginOptions {
  top_in?: number | null;
  bottom_in?: number | null;
  left_in?: number | null;
  right_in?: number | null;
}

export interface EditOperation {
  operation_id: string;
  operation_type: OperationType;
  description: string;
  target_scope: OperationScope;
  target_block_id?: string | null;
  page_number?: number | null;
  table_index?: number | null;
  row_index?: number | null;
  col_index?: number | null;
  old_text?: string | null;
  new_text?: string | null;
  formatting?: FormattingOptions | null;
  page_margins?: MarginOptions | null;
  page_numbers?: number[] | null;
  expected_matches: number;
  protect_code_and_outputs: boolean;
  risks: string[];
  requires_confirmation: boolean;
  ambiguous: boolean;
}

export interface UnsupportedOperationNote {
  requested_action: string;
  reason: string;
}

export interface DiscoveredModelInfo {
  model_id: string;
  raw_name: string;
  display_name: string;
  description: string;
  supported_actions: string[];
  input_token_limit?: number | null;
  output_token_limit?: number | null;
  supports_generate_content: boolean;
  is_preview_or_experimental: boolean;
  is_primary: boolean;
  priority_rank: number;
  unavailable_reason?: string | null;
}

export interface ModelExecutionInfo {
  selected_model: string;
  actual_model_used: string;
  fallback_occurred: boolean;
  attempts: number;
  last_http_status?: number | null;
  execution_duration_ms: number;
  failure_reason?: string | null;
  status_notice?: string | null;
}

export interface AIStatusResponse {
  gemini_configured: boolean;
  auto_fallback_enabled: boolean;
  allow_preview_models: boolean;
  primary_model: string;
  configured_fallbacks: string[];
  allowed_models: string[];
  eligible_models: DiscoveredModelInfo[];
  cached_at?: string | null;
  cache_expires_at?: string | null;
  cache_ttl_seconds: number;
  discovery_status: "ready" | "unconfigured" | "discovery_failed" | "empty";
  discovery_note: string;
  quota_disclaimer: string;
  last_execution?: ModelExecutionInfo | null;
}

export interface EditPlan {
  plan_id: string;
  document_id: string;
  document_format: DocumentFormat;
  source_sha256?: string | null;
  summary: string;
  operations: EditOperation[];
  unsupported_operations: UnsupportedOperationNote[];
  conflicts: string[];
  clarification_questions: string[];
  protected_sections_note: string;
  warnings: string[];
  model_used: string;
  execution_info?: ModelExecutionInfo | null;
  requires_approval: boolean;
}
