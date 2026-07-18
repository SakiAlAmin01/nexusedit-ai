"use client";

const AVAILABLE_TASKS: { value: string; label: string }[] = [
  { value: "background_removal", label: "Remove background" },
  { value: "upscaling", label: "Upscale" },
  { value: "face_restoration", label: "Restore face" },
];

interface TaskSelectorProps {
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
}

/**
 * Task selector for the editor.
 *
 * Only lists tasks with a real registered model in `config/ai_models.yaml`
 * (see backend `core/ai_orchestrator/`). "Remove background" is the only
 * one with a circuit breaker wired up as of Phase 3 -- the others will
 * currently return a failed job (no GPU/weights in this environment), but
 * the request/response contract itself is real and complete end to end.
 */
export function TaskSelector({ value, onChange, disabled }: TaskSelectorProps) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      disabled={disabled}
      className="h-9 rounded-md border border-border bg-transparent px-2 text-body-sm text-neutral-500 disabled:opacity-50"
    >
      {AVAILABLE_TASKS.map((task) => (
        <option key={task.value} value={task.value}>
          {task.label}
        </option>
      ))}
    </select>
  );
}
