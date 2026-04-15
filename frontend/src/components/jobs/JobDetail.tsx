import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Job, JobUpdate, Phase } from "../../types/api";
import { jobsApi } from "../../api/jobs";
import { useUIStore } from "../../store/uiStore";
import { Button } from "../ui/Button";
import { PhaseBadge } from "../ui/Badge";
import { JobForm } from "./JobForm";

const PHASES: Phase[] = [
  "saved", "applied", "recruiter_screen", "phone_screen",
  "technical_screen", "onsite", "offer", "accepted",
  "rejected", "withdrawn", "ghosted",
];

interface JobDetailProps {
  job: Job;
  onClose: () => void;
}

export function JobDetail({ job, onClose }: JobDetailProps) {
  const [editing, setEditing] = useState(false);
  const qc = useQueryClient();
  const { addToast } = useUIStore();

  const { data: events } = useQuery({
    queryKey: ["jobs", job.id, "events"],
    queryFn: () => jobsApi.getEvents(job.id),
  });

  const updateMut = useMutation({
    mutationFn: (data: JobUpdate) => jobsApi.update(job.id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      setEditing(false);
      addToast("Job updated", "success");
    },
    onError: () => addToast("Failed to update job", "error"),
  });

  const phaseMut = useMutation({
    mutationFn: (phase: Phase) => jobsApi.updatePhase(job.id, phase),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      addToast("Phase updated", "success");
    },
  });

  const deleteMut = useMutation({
    mutationFn: () => jobsApi.delete(job.id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      onClose();
      addToast("Job deleted", "info");
    },
  });

  return (
    <div className="fixed inset-y-0 right-0 z-40 flex w-full max-w-xl flex-col bg-white shadow-2xl">
      {/* Header */}
      <div className="flex items-start justify-between border-b border-gray-200 p-5">
        <div>
          <h2 className="text-lg font-semibold text-gray-900">{job.role}</h2>
          <div className="mt-1 flex items-center gap-2">
            <PhaseBadge phase={job.phase} />
            {job.location && <span className="text-sm text-gray-500">{job.location}</span>}
          </div>
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant="secondary" onClick={() => setEditing((e) => !e)}>
            {editing ? "Cancel" : "Edit"}
          </Button>
          <button
            onClick={onClose}
            className="rounded-md p-1 text-gray-400 hover:text-gray-600"
            aria-label="Close"
          >
            <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-5">
        {editing ? (
          <JobForm
            initial={job}
            onSubmit={async (data) => { await updateMut.mutateAsync(data); }}
            onCancel={() => setEditing(false)}
            loading={updateMut.isPending}
          />
        ) : (
          <>
            {/* Quick phase change */}
            <div className="mb-5">
              <p className="mb-2 text-xs font-medium text-gray-500 uppercase tracking-wide">Move Phase</p>
              <div className="flex flex-wrap gap-1.5">
                {PHASES.map((p) => (
                  <button
                    key={p}
                    disabled={p === job.phase || phaseMut.isPending}
                    onClick={() => phaseMut.mutate(p)}
                    className={`rounded-full px-3 py-1 text-xs font-medium border transition-colors ${
                      p === job.phase
                        ? "border-indigo-400 bg-indigo-50 text-indigo-700"
                        : "border-gray-200 hover:border-gray-300 hover:bg-gray-50 text-gray-600"
                    }`}
                  >
                    {p.replace(/_/g, " ")}
                  </button>
                ))}
              </div>
            </div>

            {/* Details grid */}
            <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
              {[
                ["Industry", job.industry],
                ["Remote", job.remote_type],
                ["Level", job.level],
                ["Referral", job.referral],
                ["Comp", job.comp_min && job.comp_max ? `$${job.comp_min.toLocaleString()} – $${job.comp_max.toLocaleString()}` : null],
                ["Sponsorship", job.sponsorship_status],
                ["Applied", job.application_date],
                ["Posted", job.job_posting_date],
              ].map(([label, val]) => val ? (
                <div key={String(label)}>
                  <dt className="font-medium text-gray-500">{label}</dt>
                  <dd className="text-gray-900">{String(val)}</dd>
                </div>
              ) : null)}
            </dl>

            {job.job_posting_url && (
              <div className="mt-4">
                <a
                  href={job.job_posting_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm text-indigo-600 hover:underline"
                >
                  View Job Posting ↗
                </a>
              </div>
            )}

            {job.notes && (
              <div className="mt-4">
                <p className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-1">Notes</p>
                <p className="text-sm text-gray-700 whitespace-pre-wrap">{job.notes}</p>
              </div>
            )}

            {/* Timeline */}
            {events && events.length > 0 && (
              <div className="mt-5">
                <p className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">Timeline</p>
                <ol className="border-l-2 border-gray-200 pl-4 space-y-3">
                  {events.map((ev) => (
                    <li key={ev.id} className="relative text-sm">
                      <span className="absolute -left-[1.35rem] top-1 h-2.5 w-2.5 rounded-full bg-indigo-400 border-2 border-white" />
                      <p className="font-medium text-gray-800">
                        {ev.to_phase ? `→ ${ev.to_phase.replace(/_/g, " ")}` : ev.event_type}
                      </p>
                      {ev.notes && <p className="text-gray-500">{ev.notes}</p>}
                      <p className="text-xs text-gray-400">{new Date(ev.occurred_at).toLocaleDateString()}</p>
                    </li>
                  ))}
                </ol>
              </div>
            )}
          </>
        )}
      </div>

      {/* Danger zone */}
      {!editing && (
        <div className="border-t border-gray-200 p-4 flex justify-end">
          <Button
            size="sm"
            variant="danger"
            loading={deleteMut.isPending}
            onClick={() => { if (confirm("Delete this job?")) deleteMut.mutate(); }}
          >
            Delete Job
          </Button>
        </div>
      )}
    </div>
  );
}
