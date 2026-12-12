import { useState } from "react";
import { AlertTriangle, Check, CheckCircle2, Sparkles, X, XCircle } from "lucide-react";
import { Badge, Button, Card } from "./ui";
import type { DocumentAnalysis } from "../types/document";
import type { EditOperation, EditPlan } from "../types/plan";

interface PromptPlannerProps {
  analysis: DocumentAnalysis;
  geminiConfigured: boolean;
  planning: boolean;
  applying?: boolean;
  planError: string | null;
  plan: EditPlan | null;
  onGeneratePlan: (prompt: string) => Promise<void>;
  onRejectPlan: () => void;
  onApplyApproved?: (plan: EditPlan, approvedIds: string[]) => Promise<void>;
}

const SAMPLE_PROMPTS = [
  "Replace the old college name with my college name and keep all program outputs unchanged.",
  "Correct spelling and grammar mistakes in the aim/theory paragraphs and make experiment headings bold.",
  "Set 1 inch page margins and center-align headings.",
];

export function PromptPlanner({
  analysis,
  geminiConfigured,
  planning,
  applying = false,
  planError,
  plan,
  onGeneratePlan,
  onRejectPlan,
  onApplyApproved,
}: PromptPlannerProps) {
  const [prompt, setPrompt] = useState("");
  const [selectedIds, setSelectedIds] = useState<Record<string, boolean>>({});
  const [lastPlanId, setLastPlanId] = useState<string | null>(null);

  if (plan && plan.plan_id !== lastPlanId) {
    const initial: Record<string, boolean> = {};
    for (const op of plan.operations) {
      initial[op.operation_id] = !op.ambiguous;
    }
    setSelectedIds(initial);
    setLastPlanId(plan.plan_id);
  } else if (!plan && lastPlanId !== null) {
    setLastPlanId(null);
  }

  const toggleOperation = (opId: string) => {
    setSelectedIds((prev) => ({ ...prev, [opId]: !prev[opId] }));
  };

  const setAllSelected = (value: boolean) => {
    if (!plan) return;
    const next: Record<string, boolean> = {};
    for (const op of plan.operations) {
      next[op.operation_id] = value;
    }
    setSelectedIds(next);
  };

  const approvedIds = plan
    ? plan.operations.filter((op) => selectedIds[op.operation_id]).map((op) => op.operation_id)
    : [];

  const formatDetails = (op: EditOperation) => {
    if (!op.formatting) return null;
    const parts: string[] = [];
    if (op.formatting.bold !== null && op.formatting.bold !== undefined) {
      parts.push(op.formatting.bold ? "Bold" : "Unbold");
    }
    if (op.formatting.italic !== null && op.formatting.italic !== undefined) {
      parts.push(op.formatting.italic ? "Italic" : "Normal italic");
    }
    if (op.formatting.font_name) parts.push(`Font: ${op.formatting.font_name}`);
    if (op.formatting.font_size_pt) parts.push(`${op.formatting.font_size_pt}pt`);
    if (op.formatting.alignment) parts.push(`Align: ${op.formatting.alignment}`);
    if (op.formatting.line_spacing) parts.push(`Line spacing: ${op.formatting.line_spacing}`);
    return parts.join(" • ");
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prompt.trim() || planning) return;
    await onGeneratePlan(prompt.trim());
  };

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-indigo-600" aria-hidden="true" />
          <h3 className="text-sm font-semibold">AI Instruction Planner</h3>
        </div>
        <Badge tone={geminiConfigured ? "success" : "warning"}>
          {geminiConfigured ? "Gemini Ready" : "API Key Missing"}
        </Badge>
      </div>

      {!geminiConfigured && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-200">
          The server Gemini API key is not configured yet. Add it in your backend{" "}
          <code>.env</code> or host environment settings to enable AI planning.
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-3">
        <div>
          <label
            htmlFor="edit-prompt-input"
            className="mb-1.5 block text-xs font-medium text-slate-600 dark:text-slate-400"
          >
            Describe one or more edits in natural language ({analysis.format.toUpperCase()})
          </label>
          <textarea
            id="edit-prompt-input"
            rows={3}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="e.g., Replace ABC College with XYZ Institute of Technology, fix spelling mistakes, and bold Experiment headings while keeping code outputs unchanged."
            className="w-full rounded-xl border border-slate-300 bg-white p-3 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          />
        </div>

        <div className="flex flex-wrap gap-1.5">
          {SAMPLE_PROMPTS.map((sample) => (
            <button
              key={sample}
              type="button"
              onClick={() => setPrompt(sample)}
              className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-left text-xs text-slate-600 hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {sample.slice(0, 48)}…
            </button>
          ))}
        </div>

        <Button type="submit" loading={planning} disabled={prompt.trim().length < 3} className="w-full">
          <Sparkles className="h-4 w-4" aria-hidden="true" />
          Generate Edit Plan
        </Button>
      </form>

      {planError && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/60 dark:text-rose-300"
        >
          {planError}
        </div>
      )}

      {plan && (
        <div className="space-y-4 border-t border-slate-200 pt-4 dark:border-slate-800">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-sm font-semibold">Proposed Edit Plan</h4>
              <Badge tone="info">{plan.execution_info?.actual_model_used ?? plan.model_used}</Badge>
            </div>
            {plan.execution_info?.fallback_occurred && (
              <div
                role="status"
                className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-200"
              >
                {plan.execution_info.status_notice ??
                  "Your preferred AI model was temporarily unavailable. DocuPilot successfully switched to another approved model."}
              </div>
            )}
            <p className="text-xs text-slate-600 dark:text-slate-400">{plan.summary}</p>
            <p className="text-[11px] text-emerald-700 dark:text-emerald-400">
              {plan.protected_sections_note}
            </p>
          </div>

          {plan.conflicts.length > 0 && (
            <div className="space-y-1 rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800 dark:border-rose-900 dark:bg-rose-950/60 dark:text-rose-200">
              <p className="font-semibold">Conflicts Detected</p>
              {plan.conflicts.map((c) => (
                <p key={c}>• {c}</p>
              ))}
            </div>
          )}

          {plan.clarification_questions.length > 0 && (
            <div className="space-y-1 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-200">
              <p className="font-semibold">Clarification Needed</p>
              {plan.clarification_questions.map((q) => (
                <p key={q}>• {q}</p>
              ))}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-medium text-slate-600 dark:text-slate-400">
              {approvedIds.length} of {plan.operations.length} operation(s) approved
            </span>
            <div className="flex gap-2">
              <Button type="button" variant="ghost" onClick={() => setAllSelected(true)}>
                Approve All
              </Button>
              <Button type="button" variant="ghost" onClick={() => setAllSelected(false)}>
                Deselect All
              </Button>
            </div>
          </div>

          <ul className="space-y-2.5">
            {plan.operations.map((op) => {
              const checked = Boolean(selectedIds[op.operation_id]);
              const fmtText = formatDetails(op);
              return (
                <li
                  key={op.operation_id}
                  className={`rounded-xl border p-3 text-xs transition ${
                    checked
                      ? "border-indigo-300 bg-indigo-50/40 dark:border-indigo-800 dark:bg-indigo-950/20"
                      : "border-slate-200 bg-slate-50/60 opacity-75 dark:border-slate-800 dark:bg-slate-950/50"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge tone="info">{op.operation_type}</Badge>
                        <Badge>scope: {op.target_scope}</Badge>
                        <Badge>matches: {op.expected_matches}</Badge>
                        {op.ambiguous && <Badge tone="warning">Review carefully</Badge>}
                      </div>
                      <p className="font-medium text-slate-800 dark:text-slate-200">
                        {op.description}
                      </p>
                    </div>

                    <button
                      type="button"
                      onClick={() => toggleOperation(op.operation_id)}
                      aria-label={checked ? `Reject ${op.description}` : `Approve ${op.description}`}
                      className={`inline-flex min-h-[36px] min-w-[36px] items-center justify-center rounded-lg border px-2 font-medium ${
                        checked
                          ? "border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                          : "border-slate-300 bg-white text-slate-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-400"
                      }`}
                    >
                      {checked ? (
                        <Check className="h-4 w-4" aria-hidden="true" />
                      ) : (
                        <X className="h-4 w-4" aria-hidden="true" />
                      )}
                    </button>
                  </div>

                  {(op.old_text || op.new_text) && (
                    <div className="mt-2 grid gap-1.5 rounded-lg bg-white/80 p-2 dark:bg-slate-900/80">
                      {op.old_text && (
                        <p className="text-rose-700 dark:text-rose-400">
                          <span className="font-semibold">Old:</span> {op.old_text}
                        </p>
                      )}
                      {op.new_text && (
                        <p className="text-emerald-700 dark:text-emerald-400">
                          <span className="font-semibold">New:</span> {op.new_text}
                        </p>
                      )}
                    </div>
                  )}

                  {fmtText && <p className="mt-1.5 text-slate-600 dark:text-slate-400">{fmtText}</p>}

                  {op.risks.length > 0 && (
                    <div className="mt-1.5 flex items-start gap-1.5 text-amber-700 dark:text-amber-300">
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      <span>{op.risks.join(" ")}</span>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>

          {plan.unsupported_operations.length > 0 && (
            <div className="space-y-1.5 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs dark:border-slate-800 dark:bg-slate-950">
              <p className="font-semibold text-slate-700 dark:text-slate-300">
                Unsupported Operations
              </p>
              {plan.unsupported_operations.map((item) => (
                <p key={item.requested_action} className="text-slate-600 dark:text-slate-400">
                  • <strong>{item.requested_action}:</strong> {item.reason}
                </p>
              ))}
            </div>
          )}

          <div className="flex flex-wrap gap-2">
            {onApplyApproved ? (
              <Button
                type="button"
                loading={applying}
                disabled={approvedIds.length === 0}
                onClick={() => void onApplyApproved(plan, approvedIds)}
                className="flex-1"
              >
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                Apply {approvedIds.length} Approved Edit(s)
              </Button>
            ) : (
              <Button type="button" disabled className="flex-1">
                Execution Engine Coming in Phase 4
              </Button>
            )}
            <Button type="button" variant="secondary" onClick={onRejectPlan}>
              <XCircle className="h-4 w-4" aria-hidden="true" />
              Reject Plan
            </Button>
          </div>
        </div>
      )}
    </Card>
  );
}
