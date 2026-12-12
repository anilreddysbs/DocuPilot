import { History, RotateCcw, Trash2 } from "lucide-react";
import { Badge, Button, Card } from "./ui";
import type { RevisionRecord } from "../types/document";

interface RevisionHistoryPanelProps {
  revisions: RevisionRecord[];
  activeRevisionId: string;
  onSelectRevision: (revisionId: string) => void;
  onUndoLastRevision: () => void;
  onDeleteRevision: (revisionId: string) => void;
}

export function RevisionHistoryPanel({
  revisions,
  activeRevisionId,
  onSelectRevision,
  onUndoLastRevision,
  onDeleteRevision,
}: RevisionHistoryPanelProps) {
  const ordered = [...revisions].sort((a, b) => b.revisionNumber - a.revisionNumber);
  const canUndo = revisions.length > 1 && activeRevisionId !== revisions[0].revisionId;

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-indigo-600" aria-hidden="true" />
          <h3 className="text-sm font-semibold">Revision History ({revisions.length})</h3>
        </div>
        <Button
          type="button"
          variant="secondary"
          disabled={!canUndo}
          onClick={onUndoLastRevision}
          className="min-h-[36px] px-3 py-1.5 text-xs"
        >
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          Undo
        </Button>
      </div>

      <ul className="max-h-72 space-y-2 overflow-y-auto">
        {ordered.map((rev) => {
          const isActive = rev.revisionId === activeRevisionId;
          const isOriginal = rev.revisionNumber === 0;
          return (
            <li
              key={rev.revisionId}
              className={`rounded-xl border p-3 text-xs transition ${
                isActive
                  ? "border-indigo-500 bg-indigo-50/60 dark:border-indigo-700 dark:bg-indigo-950/30"
                  : "border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-950/60"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge tone={isOriginal ? "neutral" : "info"}>
                      {isOriginal ? "Original (#0)" : `Revision #${rev.revisionNumber}`}
                    </Badge>
                    {rev.qaPassed !== undefined && (
                      <Badge tone={rev.qaPassed ? "success" : "warning"}>
                        {rev.qaPassed ? "QA OK" : "Check QA"}
                      </Badge>
                    )}
                    {isActive && <Badge tone="success">Active</Badge>}
                  </div>
                  <p className="truncate font-medium text-slate-800 dark:text-slate-200">
                    {rev.prompt}
                  </p>
                  <p className="text-[11px] text-slate-500">
                    {new Date(rev.createdAt).toLocaleString()} • {rev.operationsSummary.join(", ")}
                  </p>
                </div>

                <div className="flex shrink-0 items-center gap-1">
                  {!isActive && (
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() => onSelectRevision(rev.revisionId)}
                      className="min-h-[36px] px-2.5 py-1 text-xs"
                    >
                      Restore
                    </Button>
                  )}
                  {!isOriginal && (
                    <Button
                      type="button"
                      variant="ghost"
                      aria-label={`Delete revision ${rev.revisionNumber}`}
                      onClick={() => onDeleteRevision(rev.revisionId)}
                      className="min-h-[36px] px-2 py-1"
                    >
                      <Trash2 className="h-3.5 w-3.5 text-rose-600" aria-hidden="true" />
                    </Button>
                  )}
                </div>
              </div>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}
