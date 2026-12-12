import { AlertTriangle, BookOpen, Code2, FileText, Table } from "lucide-react";
import { Badge, Card } from "./ui";
import type { DocumentAnalysis } from "../types/document";

interface DocumentAnalysisPanelProps {
  analysis: DocumentAnalysis;
}

export function DocumentAnalysisPanel({ analysis }: DocumentAnalysisPanelProps) {
  const protectedCount = analysis.blocks.filter((b) => b.is_protected).length;

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <FileText className="h-4 w-4 text-indigo-600" aria-hidden="true" />
          <h3 className="text-sm font-semibold">Document Structure</h3>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <Badge tone="info">{analysis.format.toUpperCase()}</Badge>
          <Badge tone={analysis.is_scanned ? "warning" : "success"}>
            {analysis.is_scanned ? "Scanned / Image PDF" : "Searchable"}
          </Badge>
        </div>
      </div>

      {analysis.warnings.length > 0 && (
        <div className="space-y-1.5 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-200">
          {analysis.warnings.map((warning) => (
            <div key={warning} className="flex items-start gap-2">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>{warning}</span>
            </div>
          ))}
        </div>
      )}

      <dl className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
        <div className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950">
          <dt className="text-slate-500">Pages</dt>
          <dd className="mt-0.5 text-sm font-semibold">{analysis.page_count}</dd>
        </div>
        <div className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950">
          <dt className="text-slate-500">Words</dt>
          <dd className="mt-0.5 text-sm font-semibold">{analysis.total_words}</dd>
        </div>
        <div className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950">
          <dt className="text-slate-500">Text Blocks</dt>
          <dd className="mt-0.5 text-sm font-semibold">{analysis.blocks.length}</dd>
        </div>
        <div className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950">
          <dt className="text-slate-500">Tables</dt>
          <dd className="mt-0.5 text-sm font-semibold">{analysis.tables.length}</dd>
        </div>
      </dl>

      {analysis.headings.length > 0 && (
        <div className="space-y-1.5">
          <div className="flex items-center gap-1.5 text-xs font-medium text-slate-600 dark:text-slate-400">
            <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Detected Headings ({analysis.headings.length})</span>
          </div>
          <ul className="max-h-28 space-y-1 overflow-y-auto rounded-xl border border-slate-100 p-2 text-xs dark:border-slate-800">
            {analysis.headings.slice(0, 12).map((h) => (
              <li key={h.block_id} className="truncate text-slate-700 dark:text-slate-300">
                • {h.text}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="flex flex-wrap gap-3 text-xs text-slate-600 dark:text-slate-400">
        {analysis.sections.some((s) => s.has_header || s.has_footer) && (
          <span className="inline-flex items-center gap-1">
            <Table className="h-3.5 w-3.5 text-indigo-600" aria-hidden="true" />
            Headers/Footers detected
          </span>
        )}
        {protectedCount > 0 && (
          <span className="inline-flex items-center gap-1">
            <Code2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
            {protectedCount} code/output block(s) protected by default
          </span>
        )}
      </div>
    </Card>
  );
}
