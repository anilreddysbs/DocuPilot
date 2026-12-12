import { CheckCircle2, Eye, FileSpreadsheet, ListChecks, Sparkles, Upload } from "lucide-react";
import { Badge, Card } from "../components/ui";

const WORKFLOW_STEPS = [
  { label: "1. Upload", desc: "PDF or DOCX with validation", icon: Upload },
  { label: "2. Analyze", desc: "Reader extracts structure & blocks", icon: FileSpreadsheet },
  { label: "3. Plan", desc: "Gemini produces structured edit plan", icon: Sparkles },
  { label: "4. Approve", desc: "Review & approve each operation", icon: ListChecks },
  { label: "5. Preview & QA", desc: "Verify rendered output & revisions", icon: Eye },
  { label: "6. Export", desc: "Download verified DOCX or PDF", icon: CheckCircle2 },
];

export function WorkspacePage() {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Document Workspace</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Structured editing pipeline with immutable originals and approval gates.
          </p>
        </div>
        <Badge tone="info">Workspace Shell</Badge>
      </div>

      <div className="grid gap-4 lg:grid-cols-12">
        <Card className="space-y-4 lg:col-span-5">
          <h2 className="text-base font-semibold">Edit Pipeline</h2>
          <ol className="space-y-3">
            {WORKFLOW_STEPS.map(({ label, desc, icon: Icon }) => (
              <li
                key={label}
                className="flex items-start gap-3 rounded-xl border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60"
              >
                <Icon className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" aria-hidden="true" />
                <div>
                  <p className="text-sm font-medium">{label}</p>
                  <p className="text-xs text-slate-600 dark:text-slate-400">{desc}</p>
                </div>
              </li>
            ))}
          </ol>
        </Card>

        <Card className="flex min-h-[320px] flex-col items-center justify-center space-y-3 text-center lg:col-span-7">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950/70 dark:text-indigo-400">
            <Eye className="h-6 w-6" aria-hidden="true" />
          </div>
          <h2 className="text-base font-semibold">Document Preview Canvas</h2>
          <p className="max-w-md text-sm text-slate-600 dark:text-slate-400">
            PDF.js and DOCX previews will render here side-by-side on desktop and tabbed on
            mobile once document upload is enabled in Phase 2.
          </p>
        </Card>
      </div>
    </div>
  );
}
