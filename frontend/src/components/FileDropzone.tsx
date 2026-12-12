import { useRef, useState } from "react";
import { AlertCircle, FileUp, Loader2 } from "lucide-react";
import { Button } from "./ui";

interface FileDropzoneProps {
  maxUploadMb: number;
  uploading: boolean;
  progress: number;
  error: string | null;
  onFileSelected: (file: File) => Promise<void>;
}

const ALLOWED_EXTENSIONS = [".pdf", ".docx"];

export function FileDropzone({
  maxUploadMb,
  uploading,
  progress,
  error,
  onFileSelected,
}: FileDropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  const validateAndSubmit = async (file: File | undefined) => {
    if (!file) return;
    setLocalError(null);
    const lowerName = file.name.toLowerCase();
    if (!ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext))) {
      setLocalError("Unsupported file format. Please choose a .pdf or .docx file.");
      return;
    }
    const maxBytes = maxUploadMb * 1024 * 1024;
    if (file.size <= 0) {
      setLocalError("Selected file is empty.");
      return;
    }
    if (file.size > maxBytes) {
      setLocalError(`File exceeds the ${maxUploadMb} MB upload limit.`);
      return;
    }
    await onFileSelected(file);
  };

  const activeError = localError || error;

  return (
    <div className="space-y-3">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!uploading) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          if (!uploading) {
            void validateAndSubmit(e.dataTransfer.files?.[0]);
          }
        }}
        className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-6 text-center transition ${
          dragging
            ? "border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/30"
            : "border-slate-300 bg-slate-50/60 dark:border-slate-700 dark:bg-slate-900/50"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          className="sr-only"
          aria-label="Upload PDF or DOCX file"
          disabled={uploading}
          onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            void validateAndSubmit(file);
          }}
        />

        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-100 text-indigo-600 dark:bg-indigo-950 dark:text-indigo-400">
          {uploading ? (
            <Loader2 className="h-6 w-6 animate-spin" aria-hidden="true" />
          ) : (
            <FileUp className="h-6 w-6" aria-hidden="true" />
          )}
        </div>

        <p className="text-sm font-semibold">
          {uploading ? `Analyzing document… ${progress}%` : "Drop your PDF or DOCX here"}
        </p>
        <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
          Lab manuals, assignments, or reports up to {maxUploadMb} MB. Originals stay untouched.
        </p>

        {uploading && (
          <div className="mt-4 w-full max-w-xs overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
            <div
              className="h-2 rounded-full bg-indigo-600 transition-all"
              style={{ width: `${Math.max(progress, 8)}%` }}
            />
          </div>
        )}

        <Button
          type="button"
          variant="secondary"
          disabled={uploading}
          onClick={() => inputRef.current?.click()}
          className="mt-4"
        >
          Browse Device
        </Button>
      </div>

      {activeError && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/60 dark:text-rose-300"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{activeError}</span>
        </div>
      )}
    </div>
  );
}
