import { useState } from "react";
import type { ScrapedJob, ScrapeSaveRequest } from "../../api/scraper";
import { Button } from "../ui/Button";
import { Input } from "../ui/Input";

const PHASES = [
  "saved", "applied", "recruiter_screen", "phone_screen",
  "technical_screen", "onsite", "offer",
];

interface ScrapedPreviewProps {
  scraped: ScrapedJob;
  onSave: (req: ScrapeSaveRequest) => void;
  onCancel: () => void;
  saving?: boolean;
}

export function ScrapedPreview({ scraped, onSave, onCancel, saving }: ScrapedPreviewProps) {
  // Allow user to override any field before saving
  const [role, setRole] = useState(scraped.role ?? "");
  const [location, setLocation] = useState(scraped.location ?? "");
  const [remoteType, setRemoteType] = useState(scraped.remote_type ?? "");
  const [compMin, setCompMin] = useState(scraped.comp_min?.toString() ?? "");
  const [compMax, setCompMax] = useState(scraped.comp_max?.toString() ?? "");
  const [level, setLevel] = useState(scraped.level ?? "");
  const [notes, setNotes] = useState("");
  const [phase, setPhase] = useState("applied");

  const handleSave = () => {
    onSave({
      scraped,
      role: role || null,
      location: location || null,
      remote_type: remoteType || null,
      comp_min: compMin ? Number(compMin) : null,
      comp_max: compMax ? Number(compMax) : null,
      level: level || null,
      notes: notes || null,
      phase,
    });
  };

  return (
    <div className="mt-3 rounded-lg border border-indigo-200 bg-indigo-50 p-4">
      <div className="mb-3 flex items-center justify-between">
        <div>
          <p className="text-sm font-semibold text-indigo-800">Scraped from: {scraped.scraper_used}</p>
          <a
            href={scraped.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-xs text-indigo-600 hover:underline truncate block max-w-xs"
          >
            {scraped.url}
          </a>
        </div>
        <button onClick={onCancel} className="text-gray-400 hover:text-gray-600 text-lg leading-none">×</button>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <Input
          label="Role"
          value={role}
          onChange={(e) => setRole(e.target.value)}
          placeholder="e.g. Software Engineer"
        />
        <Input
          label="Location"
          value={location}
          onChange={(e) => setLocation(e.target.value)}
          placeholder="e.g. San Francisco, CA"
        />
        <div className="flex flex-col gap-1">
          <label className="text-sm font-medium text-gray-700">Remote Type</label>
          <select
            className="rounded-md border border-gray-300 px-3 py-2 text-sm"
            value={remoteType}
            onChange={(e) => setRemoteType(e.target.value)}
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
            value={phase}
            onChange={(e) => setPhase(e.target.value)}
          >
            {PHASES.map((p) => (
              <option key={p} value={p}>{p.replace(/_/g, " ")}</option>
            ))}
          </select>
        </div>
        <Input
          label="Comp Min"
          type="number"
          value={compMin}
          onChange={(e) => setCompMin(e.target.value)}
          placeholder="e.g. 120000"
        />
        <Input
          label="Comp Max"
          type="number"
          value={compMax}
          onChange={(e) => setCompMax(e.target.value)}
          placeholder="e.g. 160000"
        />
        <Input
          label="Level"
          value={level}
          onChange={(e) => setLevel(e.target.value)}
          placeholder="e.g. Senior"
        />
      </div>

      {/* Scraped company */}
      {scraped.company_name && (
        <p className="mt-2 text-xs text-gray-500">
          Company detected: <span className="font-medium text-gray-700">{scraped.company_name}</span>
        </p>
      )}

      {/* Sponsorship */}
      {scraped.sponsorship_status && (
        <p className="mt-1 text-xs text-gray-500">
          Sponsorship: <span className="font-medium text-gray-700">{scraped.sponsorship_status.replace(/_/g, " ")}</span>
        </p>
      )}

      {/* Notes */}
      <div className="mt-3 flex flex-col gap-1">
        <label className="text-sm font-medium text-gray-700">Notes</label>
        <textarea
          className="rounded-md border border-gray-300 px-3 py-2 text-sm"
          rows={2}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="Any notes about this role…"
        />
      </div>

      {/* Description preview */}
      {scraped.job_description && (
        <details className="mt-3">
          <summary className="cursor-pointer text-xs font-medium text-indigo-700 hover:text-indigo-900">
            View scraped description
          </summary>
          <pre className="mt-2 max-h-40 overflow-y-auto rounded bg-white p-2 text-xs text-gray-600 whitespace-pre-wrap border border-gray-200">
            {scraped.job_description}
          </pre>
        </details>
      )}

      <div className="mt-4 flex justify-end gap-2">
        <Button variant="secondary" size="sm" onClick={onCancel}>Cancel</Button>
        <Button size="sm" loading={saving} onClick={handleSave}>
          Save Job
        </Button>
      </div>
    </div>
  );
}
