import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { PromptPlanner } from "./PromptPlanner";
import type { DocumentAnalysis } from "../types/document";
import type { EditPlan } from "../types/plan";

const sampleAnalysis: DocumentAnalysis = {
  document_id: "doc-1",
  filename: "lab1.docx",
  format: "docx",
  file_size_bytes: 1024,
  sha256: "abc",
  page_count: 2,
  is_searchable: true,
  is_scanned: false,
  scanned_pages: [],
  metadata: { title: "Lab 1", author: "", subject: "", creator: "" },
  headings: [],
  blocks: [],
  tables: [],
  sections: [],
  warnings: [],
  total_words: 100,
  total_chars: 600,
};

const samplePlan: EditPlan = {
  plan_id: "plan-1",
  document_id: "doc-1",
  document_format: "docx",
  summary: "Replace college name and bold headings",
  operations: [
    {
      operation_id: "op-1",
      operation_type: "replace_text",
      description: "Replace Old College with New College",
      target_scope: "all",
      old_text: "Old College",
      new_text: "New College",
      expected_matches: 3,
      protect_code_and_outputs: true,
      risks: [],
      requires_confirmation: true,
      ambiguous: false,
    },
    {
      operation_id: "op-2",
      operation_type: "format_heading",
      description: "Make experiment headings bold",
      target_scope: "headings",
      formatting: { bold: true },
      expected_matches: 2,
      protect_code_and_outputs: true,
      risks: [],
      requires_confirmation: true,
      ambiguous: false,
    },
  ],
  unsupported_operations: [],
  conflicts: [],
  clarification_questions: [],
  protected_sections_note: "Code blocks remain protected.",
  warnings: [],
  model_used: "gemini-4-hydrogen",
  requires_approval: true,
};

describe("PromptPlanner", () => {
  it("supports prompt submission, per-operation toggling, and plan rejection", async () => {
    const onGeneratePlan = vi.fn().mockResolvedValue(undefined);
    const onRejectPlan = vi.fn();
    const onApplyApproved = vi.fn().mockResolvedValue(undefined);

    const { rerender } = render(
      <PromptPlanner
        analysis={sampleAnalysis}
        geminiConfigured={true}
        planning={false}
        planError={null}
        plan={null}
        onGeneratePlan={onGeneratePlan}
        onRejectPlan={onRejectPlan}
        onApplyApproved={onApplyApproved}
      />
    );

    const input = screen.getByLabelText(/describe one or more edits/i);
    fireEvent.change(input, {
      target: { value: "Replace Old College and bold headings" },
    });
    fireEvent.click(screen.getByRole("button", { name: /generate edit plan/i }));

    await waitFor(() => {
      expect(onGeneratePlan).toHaveBeenCalledWith("Replace Old College and bold headings");
    });

    rerender(
      <PromptPlanner
        analysis={sampleAnalysis}
        geminiConfigured={true}
        planning={false}
        planError={null}
        plan={samplePlan}
        onGeneratePlan={onGeneratePlan}
        onRejectPlan={onRejectPlan}
        onApplyApproved={onApplyApproved}
      />
    );

    expect(screen.getByText(/2 of 2 operation\(s\) approved/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /reject make experiment headings bold/i }));
    expect(screen.getByText(/1 of 2 operation\(s\) approved/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /apply 1 approved edit/i }));
    expect(onApplyApproved).toHaveBeenCalledWith(samplePlan, ["op-1"]);

    fireEvent.click(screen.getByRole("button", { name: /reject plan/i }));
    expect(onRejectPlan).toHaveBeenCalled();
  });

  it("displays fallback notification banner when fallback_occurred is true", () => {
    render(
      <PromptPlanner
        analysis={sampleAnalysis}
        geminiConfigured={true}
        planning={false}
        planError={null}
        plan={{
          ...samplePlan,
          model_used: "gemini-3.6-flash",
          execution_info: {
            selected_model: "gemini-3.8-flash",
            actual_model_used: "gemini-3.6-flash",
            fallback_occurred: true,
            attempts: 2,
            last_http_status: 200,
            execution_duration_ms: 210,
            status_notice:
              "Your preferred AI model was temporarily unavailable. DocuPilot successfully switched to another approved model.",
          },
        }}
        onGeneratePlan={vi.fn()}
        onRejectPlan={vi.fn()}
      />
    );

    expect(
      screen.getByText(/preferred AI model was temporarily unavailable/i)
    ).toBeInTheDocument();
  });
});
