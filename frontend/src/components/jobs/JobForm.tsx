import { useState } from "react";
import type { Job, JobCreate, Phase } from "../../types/api";
import { Button } from "../ui/Button";
import { Input } from "../ui/Input";

const PHASES: Phase[] = [
  "saved", "applied", "recruiter_screen", "phone_screen",
  "technical_screen", "onsite", "offer", "accepted",
  "rejected", "withdrawn", "ghosted",
];

const PHASE_LABELS: Record<Phase, string> = {
  saved: "Saved", applied: "Applied", recruiter_screen: "Recruiter Screen",
  phone_screen: "Phone Screen", technical_screen: "Technical Screen",
  onsite: "Onsite", offer: "Offer", accepted: "Accepted",
  rejected: "Rejected", withdrawn: "Withdrawn", ghosted: "Ghosted",
};

interface JobFormProps {
  initial?: Partial<Job>;
  onSubmit: (data: JobCreate) => Promise<void>;
  onCancel: () => void;
  loading?: boolean;
}

export function JobForm({ initial, onSubmit, onCancel, loading }: JobFormProps) {
  const [form, setForm] = useState<JobCreate>({
    role: initial?.role ?? "",
    industry: initial?.industry ?? "",
    location: initial?.location ?? "",
    remote_type: initial?.remote_type ?? null,
    website: initial?.website ?? "",
    job_posting_url: initial?.job_posting_url ?? "",
    comp_min: initial?.comp_min ?? undefined,
    comp_max: initial?.comp_max ?? undefined,
    level: initial?.level ?? "",
    referral: initial?.referral ?? "",
    sponsorship_status: initial?.sponsorship_status ?? null,
    application_date: initial?.application_date ?? "",
    job_posting_date: initial?.job_posting_date ?? "",
    phase: initial?.phase ?? "applied",
    notes: initial?.notes ?? "",
  });

  const set = (field: keyof JobCreate, value: unknown) =>
    setForm((f) => ({ ...f, [field]: value }));

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned: JobCreate = {
      ...form,
      comp_min: form.comp_min || null,
      comp_max: form.comp_max || null,
      application_date: form.application_date || null,
      job_posting_date: form.job_posting_date || null,
    };
    await onSubmit(cleaned);
  };

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4">
      <Input label="Role *" value={form.role} onChange={(e) => set("role", e.target.value)} required />

      <div className="grid grid-cols-2 gap-3">
        <Input label="Industry" value={form.industry ?? ""} onChange={(e) => set("industry", e.target.value)} />
        <Input label="Location" value={form.location ?? ""} onChange={(e) => set("location", e.target.value)} />
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div className="flex flex-col gap-1">
          <label className="text-sm font-medium text-gray-700">Remote Type</label>
          <select
            className="rounded-md border border-gray-300 px-3 py-2 text-sm"
            value={form.remote_type ?? ""}
            onChange={(e) => set("remote_type", e.target.value || null)}
          >
            <option value="">—</option>
            <option value="remote">Remote</option>
            <option value="hybrid">Hybrid</option>
            <option value="onsite">On-site</option>
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label className="text-sm font-medium text-gray-700">Phase</label>
          <select
            className="rounded-md border border-gray-300 px-3 py-2 text-sm"
            value={form.phase}
            onChange={(e) => set("phase", e.target.value as Phase)}
          >
            {PHASES.map((p) => (
              <option key={p} value={p}>{PHASE_LABELS[p]}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <Input
          label="Comp Min (USD)"
          type="number"
          value={form.comp_min ?? ""}
          onChange={(e) => set("comp_min", e.target.value ? Number(e.target.value) : null)}
        />
        <Input
          label="Comp Max (USD)"
          type="number"
          value={form.comp_max ?? ""}
          onChange={(e) => set("comp_max", e.target.value ? Number(e.target.value) : null)}
        />
      </div>

      <div className="grid grid-cols-2 gap-3">
        <Input label="Level" value={form.level ?? ""} onChange={(e) => set("level", e.target.value)} />
        <Input label="Referral" value={form.referral ?? ""} onChange={(e) => set("referral", e.target.value)} />
      </div>

      <div className="grid grid-cols-2 gap-3">
        <Input label="Application Date" type="date" value={form.application_date ?? ""} onChange={(e) => set("application_date", e.target.value)} />
        <Input label="Posting Date" type="date" value={form.job_posting_date ?? ""} onChange={(e) => set("job_posting_date", e.target.value)} />
      </div>

      <Input label="Job Posting URL" type="url" value={form.job_posting_url ?? ""} onChange={(e) => set("job_posting_url", e.target.value)} />
      <Input label="Company Website" type="url" value={form.website ?? ""} onChange={(e) => set("website", e.target.value)} />

      <div className="flex flex-col gap-1">
        <label className="text-sm font-medium text-gray-700">Sponsorship</label>
        <select
          className="rounded-md border border-gray-300 px-3 py-2 text-sm"
          value={form.sponsorship_status ?? ""}
          onChange={(e) => set("sponsorship_status", e.target.value || null)}
        >
          <option value="">Unknown</option>
          <option value="required">Required</option>
          <option value="not_required">Not Required</option>
          <option value="uncertain">Uncertain</option>
        </select>
      </div>

      <div className="flex flex-col gap-1">
        <label className="text-sm font-medium text-gray-700">Notes</label>
        <textarea
          className="rounded-md border border-gray-300 px-3 py-2 text-sm"
          rows={3}
          value={form.notes ?? ""}
          onChange={(e) => set("notes", e.target.value)}
        />
      </div>

      <div className="flex justify-end gap-2 pt-2">
        <Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button>
        <Button type="submit" loading={loading}>Save</Button>
      </div>
    </form>
  );
}
