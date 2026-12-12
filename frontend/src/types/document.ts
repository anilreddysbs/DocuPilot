import type { DiffChangeItem, QAReport } from "./execution";

export type DocumentFormat = "docx" | "pdf";

export type BlockKind =
  | "heading"
  | "paragraph"
  | "table_cell"
  | "header"
  | "footer"
  | "pdf_block";

export interface TextBlock {
  block_id: string;
  kind: BlockKind;
  text: string;
  page_number?: number | null;
  bbox?: number[] | null;
  style_name?: string | null;
  heading_level?: number | null;
  is_protected: boolean;
  protection_reason?: string | null;
  section_index?: number | null;
  paragraph_index?: number | null;
  table_index?: number | null;
  row_index?: number | null;
  col_index?: number | null;
}

export interface TableSummary {
  table_id: string;
  table_index: number;
  rows: number;
  cols: number;
  preview_rows: string[][];
}

export interface SectionSummary {
  section_index: number;
  has_header: boolean;
  has_footer: boolean;
  header_text: string;
  footer_text: string;
}

export interface DocumentMetadata {
  title: string;
  author: string;
  subject: string;
  creator: string;
}

export interface DocumentAnalysis {
  document_id: string;
  filename: string;
  format: DocumentFormat;
  file_size_bytes: number;
  sha256: string;
  page_count: number;
  is_searchable: boolean;
  is_scanned: boolean;
  scanned_pages: number[];
  metadata: DocumentMetadata;
  headings: TextBlock[];
  blocks: TextBlock[];
  tables: TableSummary[];
  sections: SectionSummary[];
  warnings: string[];
  total_words: number;
  total_chars: number;
}

export interface RevisionRecord {
  revisionId: string;
  revisionNumber: number;
  createdAt: string;
  prompt: string;
  operationsSummary: string[];
  blob: Blob;
  sha256?: string;
  analysis?: DocumentAnalysis;
  qaPassed?: boolean;
  qaSummary?: string;
  qaReport?: QAReport;
  diffItems?: DiffChangeItem[];
  warnings?: string[];
}

export interface StoredDocumentRecord {
  documentId: string;
  name: string;
  format: DocumentFormat;
  createdAt: string;
  updatedAt: string;
  originalBlob: Blob;
  analysis: DocumentAnalysis;
  revisions: RevisionRecord[];
  activeRevisionId: string;
}
