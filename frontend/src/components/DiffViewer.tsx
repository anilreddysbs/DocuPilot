import { CheckCircle2, FileDiff, ShieldAlert } from "lucide-react";
import { Badge, Card } from "./ui";
import type { DiffChangeItem, QAReport } from "../types/execution";

interface DiffViewerProps {
  diffItems: DiffChangeItem[];
  qaReport?: QAReport;
}

export function DiffViewer({ diffItems, qaReport }: DiffViewerProps) {
  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <FileDiff className="h-4 w-4 text-indigo-600" aria-hidden="true" />
          <h3 className="text-sm font-semibold">Changes &amp; QA Verification</h3>
        </div>
        {qaReport && (
          <Badge tone={qaReport.passed ? "success" : "warning"}>
            {qaReport.passed ? "QA Passed" : "QA Attention"}
          </Badge>
        )}
      </div>

      {qaReport && (
        <div className="space-y-2 rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs dark:border-slate-800 dark:bg-slate-950">
          <div className="flex flex-wrap gap-2">
            <Badge tone="success">Applied: {qaReport.operations_applied}</Badge>
            <Badge>Skipped: {qaReport.operations_skipped}</Badge>
            {qaReport.operations_failed > 0 && (
              <Badge tone="warning">Failed: {qaReport.operations_failed}</Badge>
            )}
          </div>
          {qaReport.checks.map((chk) => (
            <div key={chk} className="flex items-start gap-1.5 text-emerald-700 dark:text-emerald-400">
              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>{chk}</span>
            </div>
          ))}
          {qaReport.warnings.map((warn) => (
            <div key={warn} className="flex items-start gap-1.5 text-amber-700 dark:text-amber-300">
              <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>{warn}</span>
            </div>
          ))}
        </div>
      )}

      {diffItems.length === 0 ? (
        <p className="text-xs text-slate-600 dark:text-slate-400">
          No text content differences recorded for this revision (formatting-only or original).
        </p>
      ) : (
        <ul className="max-h-72 space-y-2.5 overflow-y-auto">
          {diffItems.map((item) => (
            <li
              key={`${item.block_id}-${item.change_type}`}
              className="space-y-1.5 rounded-xl border border-slate-200 p-3 text-xs dark:border-slate-800"
            >
              <div className="flex items-center justify-between gap-2">
                <Badge
                  tone={
                    item.change_type === "added"
                      ? "success"
                      : item.change_type === "removed"
                        ? "warning"
                        : "info"
                  }
                >
                  {item.change_type}
                </Badge>
                <span className="font-mono text-[11px] text-slate-500">{item.block_id}</span>
              </div>
              {item.before_text && (
                <p className="rounded bg-rose-50 px-2 py-1 text-rose-800 line-through dark:bg-rose-950/50 dark:text-rose-300">
                  - {item.before_text}
                </p>
              )}
              {item.after_text && (
                <p className="rounded bg-emerald-50 px-2 py-1 text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300">
                  + {item.after_text}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
