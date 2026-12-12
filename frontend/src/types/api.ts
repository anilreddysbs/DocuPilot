export interface HealthStatus {
  status: string;
  app_name: string;
  version: string;
  environment: string;
  stateless_server: boolean;
}

export interface PublicConfig {
  app_name: string;
  environment: string;
  auth_required: boolean;
  max_upload_mb: number;
  max_document_pages: number;
  gemini_configured: boolean;
  gemini_model: string;
  libreoffice_available: boolean;
  storage_mode: string;
  using_dev_default_password: boolean;
}

export interface SessionStatus {
  authenticated: boolean;
  expires_at: number | null;
  environment: string;
}

export interface ApiErrorPayload {
  detail?: string;
  code?: string;
}
