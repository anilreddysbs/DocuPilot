import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { AiStatusCard } from "./AiStatusCard";
import type { AIStatusResponse } from "../types/plan";

const sampleStatus: AIStatusResponse = {
  gemini_configured: true,
  auto_fallback_enabled: true,
  allow_preview_models: false,
  primary_model: "gemini-3.8-flash",
  configured_fallbacks: ["gemini-3.6-flash", "gemini-3.1-flash-lite"],
  allowed_models: ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.1-flash-lite"],
  eligible_models: [
    {
      model_id: "gemini-3.8-flash",
      raw_name: "models/gemini-3.8-flash",
      display_name: "Gemini 3.8 Flash",
      description: "",
      supported_actions: ["generateContent"],
      supports_generate_content: true,
      is_preview_or_experimental: false,
      is_primary: true,
      priority_rank: 0,
    },
    {
      model_id: "gemini-3.6-flash",
      raw_name: "models/gemini-3.6-flash",
      display_name: "Gemini 3.6 Flash",
      description: "",
      supported_actions: ["generateContent"],
      supports_generate_content: true,
      is_preview_or_experimental: false,
      is_primary: false,
      priority_rank: 1,
    },
  ],
  cache_ttl_seconds: 21600,
  discovery_status: "ready",
  discovery_note: "Discovered 2 eligible models.",
  quota_disclaimer: "Discovery confirms visibility, not quota.",
  last_execution: {
    selected_model: "gemini-3.8-flash",
    actual_model_used: "gemini-3.6-flash",
    fallback_occurred: true,
    attempts: 2,
    last_http_status: 200,
    execution_duration_ms: 420,
    status_notice: "Switched to approved fallback.",
  },
};

describe("AiStatusCard", () => {
  it("displays primary, fallback models, fallback status, and triggers manual refresh", () => {
    const onRefresh = vi.fn().mockResolvedValue(undefined);
    render(<AiStatusCard status={sampleStatus} onRefresh={onRefresh} />);

    expect(screen.getByText("gemini-3.8-flash")).toBeInTheDocument();
    expect(screen.getAllByText("gemini-3.6-flash")).toHaveLength(2);
    expect(screen.getByText(/fallback active \(gemini-3\.6-flash\)/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /refresh gemini models/i }));
    expect(onRefresh).toHaveBeenCalledTimes(1);
  });
});
