import { useState } from "react";
import { FileText, Lock, ShieldCheck } from "lucide-react";
import { Button, Card } from "../components/ui";
import type { PublicConfig } from "../types/api";

interface LoginPageProps {
  config: PublicConfig | null;
  error: string | null;
  submitting: boolean;
  onLogin: (password: string) => Promise<void>;
}

export function LoginPage({ config, error, submitting, onLogin }: LoginPageProps) {
  const [password, setPassword] = useState("");

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!password.trim()) return;
    await onLogin(password);
  };

  return (
    <main className="flex min-h-screen flex-col items-center justify-center px-4 py-10">
      <div className="w-full max-w-md space-y-6">
        <div className="flex flex-col items-center text-center">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-600 text-white shadow-md">
            <FileText className="h-6 w-6" aria-hidden="true" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight">DocuPilot</h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Mobile-first AI document editor for PDF &amp; DOCX files
          </p>
        </div>

        <Card className="space-y-5">
          <div className="flex items-center gap-2 text-sm font-medium text-slate-700 dark:text-slate-200">
            <Lock className="h-4 w-4 text-indigo-600" aria-hidden="true" />
            <span>Private Workspace Access</span>
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/60 dark:text-rose-300"
            >
              {error}
            </div>
          )}

          {config?.using_dev_default_password && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-800 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-300">
              Development mode active without a configured workspace access password. Use your local
              password or <code>docupilot-dev</code>.
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label
                htmlFor="access-password"
                className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300"
              >
                Access Password
              </label>
              <input
                id="access-password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter workspace password"
                className="min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>

            <Button type="submit" loading={submitting} className="w-full">
              Unlock Workspace
            </Button>
          </form>

          <div className="flex items-start gap-2 border-t border-slate-100 pt-3 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
            <span>
              Documents and revision history stay in your browser&apos;s IndexedDB storage. Nothing
              is persisted permanently on the server.
            </span>
          </div>
        </Card>
      </div>
    </main>
  );
}
