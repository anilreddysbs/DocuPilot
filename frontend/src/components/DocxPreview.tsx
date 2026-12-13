import { useEffect, useRef, useState } from "react";
import { ZoomIn, ZoomOut } from "lucide-react";
import { renderAsync } from "docx-preview";
import { Button } from "./ui";

interface DocxPreviewProps {
  blob: Blob;
}

export function DocxPreview({ blob }: DocxPreviewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const render = async () => {
      if (!containerRef.current) return;
      setLoading(true);
      setError(null);
      containerRef.current.innerHTML = "";
      const renderHost = document.createElement("div");
      try {
        await renderAsync(blob, renderHost, undefined, {
          inWrapper: true,
          ignoreWidth: false,
          ignoreHeight: false,
          breakPages: true,
        });
        if (!cancelled && containerRef.current) {
          containerRef.current.replaceChildren(...Array.from(renderHost.childNodes));
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to render DOCX preview.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    void render();
    return () => {
      cancelled = true;
      if (containerRef.current) containerRef.current.replaceChildren();
    };
  }, [blob]);

  if (error) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-800 dark:bg-slate-950">
        <span className="text-xs font-medium text-slate-600 dark:text-slate-400">
          Browser DOCX Preview
        </span>
        <div className="flex items-center gap-1.5">
          <Button
            type="button"
            variant="ghost"
            aria-label="Zoom out DOCX"
            disabled={scale <= 0.6}
            onClick={() => setScale((s) => Math.max(0.6, Number((s - 0.1).toFixed(2))))}
          >
            <ZoomOut className="h-4 w-4" aria-hidden="true" />
          </Button>
          <span className="min-w-[44px] text-center text-xs font-medium">
            {Math.round(scale * 100)}%
          </span>
          <Button
            type="button"
            variant="ghost"
            aria-label="Zoom in DOCX"
            disabled={scale >= 1.5}
            onClick={() => setScale((s) => Math.min(1.5, Number((s + 0.1).toFixed(2))))}
          >
            <ZoomIn className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      </div>

      <div className="max-h-[65vh] overflow-auto rounded-xl border border-slate-200 bg-slate-200/70 p-3 dark:border-slate-800 dark:bg-slate-950">
        {loading && (
          <p className="py-8 text-center text-sm text-slate-600 dark:text-slate-400">
            Rendering DOCX preview…
          </p>
        )}
        <div
          style={{
            transform: `scale(${scale})`,
            transformOrigin: "top left",
            width: `${100 / scale}%`,
          }}
        >
          <div ref={containerRef} className="docx-preview-host text-slate-900" />
        </div>
      </div>
    </div>
  );
}
