import { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, ZoomIn, ZoomOut } from "lucide-react";
import * as pdfjsLib from "pdfjs-dist";
import { Button } from "./ui";

pdfjsLib.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url
).toString();

interface PdfPreviewProps {
  blob: Blob;
  title?: string;
}

export function PdfPreview({ blob, title }: PdfPreviewProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [pdfDoc, setPdfDoc] = useState<pdfjsLib.PDFDocumentProxy | null>(null);
  const [pageNumber, setPageNumber] = useState(1);
  const [numPages, setNumPages] = useState(0);
  const [scale, setScale] = useState(1.1);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    let loadedDoc: pdfjsLib.PDFDocumentProxy | null = null;

    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const buffer = await blob.arrayBuffer();
        const task = pdfjsLib.getDocument({ data: new Uint8Array(buffer) });
        loadedDoc = await task.promise;
        if (cancelled) {
          await loadedDoc.destroy();
          return;
        }
        setPdfDoc(loadedDoc);
        setNumPages(loadedDoc.numPages);
        setPageNumber(1);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to render PDF preview.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    void load();
    return () => {
      cancelled = true;
      if (loadedDoc) {
        void loadedDoc.destroy();
      }
    };
  }, [blob]);

  useEffect(() => {
    if (!pdfDoc || !canvasRef.current) return;
    let cancelled = false;
    let renderTask: pdfjsLib.RenderTask | null = null;

    const renderPage = async () => {
      try {
        const page = await pdfDoc.getPage(pageNumber);
        if (cancelled || !canvasRef.current) return;
        const viewport = page.getViewport({ scale });
        const canvas = canvasRef.current;
        const context = canvas.getContext("2d");
        if (!context) return;

        const dpr = Math.min(window.devicePixelRatio || 1, 2);
        canvas.width = Math.floor(viewport.width * dpr);
        canvas.height = Math.floor(viewport.height * dpr);
        canvas.style.width = `${Math.floor(viewport.width)}px`;
        canvas.style.height = `${Math.floor(viewport.height)}px`;

        context.setTransform(dpr, 0, 0, dpr, 0, 0);
        renderTask = page.render({ canvasContext: context, viewport });
        await renderTask.promise;
      } catch (err) {
        if (!cancelled && err instanceof Error && err.name !== "RenderingCancelledException") {
          setError(err.message);
        }
      }
    };

    void renderPage();
    return () => {
      cancelled = true;
      renderTask?.cancel();
    };
  }, [pdfDoc, pageNumber, scale]);

  if (error) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-800 dark:bg-slate-950">
        <div className="flex items-center gap-1.5">
          <Button
            type="button"
            variant="ghost"
            aria-label="Previous page"
            disabled={pageNumber <= 1 || loading}
            onClick={() => setPageNumber((p) => Math.max(1, p - 1))}
          >
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          </Button>
          <span className="text-xs font-medium text-slate-700 dark:text-slate-300">
            Page {numPages ? pageNumber : 0} / {numPages}
          </span>
          <Button
            type="button"
            variant="ghost"
            aria-label="Next page"
            disabled={pageNumber >= numPages || loading}
            onClick={() => setPageNumber((p) => Math.min(numPages, p + 1))}
          >
            <ChevronRight className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>

        <div className="flex items-center gap-1.5">
          <Button
            type="button"
            variant="ghost"
            aria-label="Zoom out"
            disabled={scale <= 0.6}
            onClick={() => setScale((s) => Math.max(0.6, Number((s - 0.15).toFixed(2))))}
          >
            <ZoomOut className="h-4 w-4" aria-hidden="true" />
          </Button>
          <span className="min-w-[44px] text-center text-xs font-medium">
            {Math.round(scale * 100)}%
          </span>
          <Button
            type="button"
            variant="ghost"
            aria-label="Zoom in"
            disabled={scale >= 2.2}
            onClick={() => setScale((s) => Math.min(2.2, Number((s + 0.15).toFixed(2))))}
          >
            <ZoomIn className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      </div>

      <div className="max-h-[65vh] overflow-auto rounded-xl border border-slate-200 bg-slate-200/70 p-3 dark:border-slate-800 dark:bg-slate-950">
        {loading ? (
          <p className="py-12 text-center text-sm text-slate-600 dark:text-slate-400">
            Loading PDF preview…
          </p>
        ) : (
          <div className="flex justify-center">
            <canvas
              ref={canvasRef}
              aria-label={title ? `${title} PDF preview` : "PDF page preview"}
              className="max-w-full rounded bg-white shadow"
            />
          </div>
        )}
      </div>
    </div>
  );
}
