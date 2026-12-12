import { RefreshCw, Server } from "lucide-react";
import { Badge, Button, Card } from "./ui";
import type { AIStatusResponse } from "../types/plan";

interface AiStatusCardProps {
  status: AIStatusResponse | null;
  loading?: boolean;
  refreshing?: boolean;
  error?: string | null;
  onRefresh: () => Promise<void>;
}

export function AiStatusCard({
  status,
  loading = false,
  refreshing = false,
  error = null,
  onRefresh,
}: AiStatusCardProps) {
  const fallbacks =
    status?.eligible_models
      .filter((m) => !m.is_primary)
      .map((m) => m.model_id) ?? [];

  const statusTone = !status?.gemini_configured
    ? "warning"
    : status.discovery_status === "ready"
      ? "success"
      : "warning";

  const statusLabel = !status
    ? loading
      ? "Checking…"
      : "Unknown"
    : !status.gemini_configured
      ? "API Key Missing"
      : status.discovery_status === "ready"
        ? "Connected"
        : status.discovery_status === "discovery_failed"
          ? "Discovery Degraded"
          : "No Eligible Models";

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Server className="h-4 w-4 text-indigo-600" aria-hidden="true" />
          <h3 className="text-sm font-semibold">AI Model Registry</h3>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone={statusTone}>{statusLabel}</Badge>
          <Button
            type="button"
            variant="ghost"
            loading={refreshing}
            onClick={() => void onRefresh()}
            aria-label="Refresh Gemini models"
            className="min-h-[34px] px-2.5 py-1 text-xs"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh
          </Button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/60 dark:text-rose-300"
        >
          {error}
        </div>
      )}

      {status && (
        <dl className="grid grid-cols-1 gap-2 text-xs sm:grid-cols-2">
          <div className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950">
            <dt className="text-slate-500">Primary Model</dt>
            <dd className="mt-0.5 font-mono font-semibold">{status.primary_model}</dd>
          </div>
          <div className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950">
            <dt className="text-slate-500">Eligible Fallbacks</dt>
            <dd className="mt-0.5 font-mono">
              {fallbacks.length > 0 ? fallbacks.join(", ") : "None discovered"}
            </dd>
          </div>
          <div className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950">
            <dt className="text-slate-500">Last Selected Model</dt>
            <dd className="mt-0.5 font-mono">
              {status.last_execution?.actual_model_used ?? status.primary_model}
            </dd>
          </div>
          <div className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950">
            <dt className="text-slate-500">Latest Fallback Status</dt>
            <dd className="mt-0.5 font-medium">
              {status.last_execution
                ? status.last_execution.fallback_occurred
                  ? `Fallback active (${status.last_execution.actual_model_used})`
                  : "Primary used"
                : "No plan requests yet"}
            </dd>
          </div>
        </dl>
      )}

      {status?.discovery_note && (
        <p className="text-[11px] text-slate-600 dark:text-slate-400">
          {status.discovery_note} {status.quota_disclaimer}
        </p>
      )}
    </Card>
  );
}
