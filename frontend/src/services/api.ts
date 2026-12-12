import type { ApiErrorPayload, HealthStatus, PublicConfig, SessionStatus } from "../types/api";
import type { DocumentAnalysis } from "../types/document";
import type { EditPlan } from "../types/plan";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ?? "";

export class ApiClientError extends Error {
  status: number;
  code: string;

  constructor(message: string, status: number, code = "api_error") {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
  }
}

async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  const response = await fetch(url, {
    credentials: "include",
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init.headers ?? {}),
    },
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let code = "http_error";
    try {
      const payload = (await response.json()) as ApiErrorPayload;
      if (payload.detail) message = payload.detail;
      if (payload.code) code = payload.code;
    } catch {
      // Ignore non-JSON error body
    }
    throw new ApiClientError(message, response.status, code);
  }

  return (await response.json()) as T;
}

export const apiClient = {
  getHealth: () => requestJson<HealthStatus>("/api/health"),
  getConfig: () => requestJson<PublicConfig>("/api/config"),
  getSession: () => requestJson<SessionStatus>("/api/auth/session"),
  login: (password: string) =>
    requestJson<SessionStatus>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ password }),
    }),
  logout: () =>
    requestJson<SessionStatus>("/api/auth/logout", {
      method: "POST",
    }),
  analyzeDocument: (file: File, onProgress?: (percent: number) => void): Promise<DocumentAnalysis> =>
    new Promise((resolve, reject) => {
      const formData = new FormData();
      formData.append("file", file);

      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_BASE_URL}/api/documents/analyze`);
      xhr.withCredentials = true;

      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && onProgress) {
          onProgress(Math.round((event.loaded / event.total) * 100));
        }
      };

      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            resolve(JSON.parse(xhr.responseText) as DocumentAnalysis);
          } catch {
            reject(new ApiClientError("Invalid server response.", xhr.status));
          }
          return;
        }
        let message = `Upload failed (${xhr.status})`;
        try {
          const parsed = JSON.parse(xhr.responseText) as ApiErrorPayload;
          if (parsed.detail) message = parsed.detail;
        } catch {
          // Ignore non-JSON error
        }
        reject(new ApiClientError(message, xhr.status));
      };

      xhr.onerror = () => {
        reject(new ApiClientError("Network error while uploading document.", 0));
      };

      xhr.send(formData);
    }),
  generatePlan: (prompt: string, analysis: DocumentAnalysis) =>
    requestJson<EditPlan>("/api/plans/generate", {
      method: "POST",
      body: JSON.stringify({ prompt, analysis }),
    }),
};
