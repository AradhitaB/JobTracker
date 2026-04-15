import { useState } from "react";
import { Button } from "../ui/Button";

// All job fields the user can map to
const JOB_FIELDS: Array<{ value: string; label: string }> = [
  { value: "role",               label: "Role / Title" },
  { value: "company_name",       label: "Company Name" },
  { value: "industry",           label: "Industry" },
  { value: "location",           label: "Location" },
  { value: "remote_type",        label: "Remote Type" },
  { value: "website",            label: "Company Website" },
  { value: "job_posting_url",    label: "Job Posting URL" },
  { value: "comp_min",           label: "Comp Min" },
  { value: "comp_max",           label: "Comp Max" },
  { value: "level",              label: "Level / Seniority" },
  { value: "referral",           label: "Referral" },
  { value: "sponsorship_status", label: "Sponsorship Status" },
  { value: "application_date",   label: "Application Date" },
  { value: "job_posting_date",   label: "Posting Date" },
  { value: "phase",              label: "Phase / Status" },
  { value: "notes",              label: "Notes" },
  { value: "job_description",    label: "Job Description" },
];

interface ColumnMappingFormProps {
  headers: string[];
  suggestedMapping: Record<string, string | null>;
  previewRows: Record<string, string>[];
  onConfirm: (mapping: Record<string, string | null>) => void;
  onCancel: () => void;
  loading?: boolean;
}

export function ColumnMappingForm({
  headers,
  suggestedMapping,
  previewRows,
  onConfirm,
  onCancel,
  loading,
}: ColumnMappingFormProps) {
  const [mapping, setMapping] = useState<Record<string, string | null>>(suggestedMapping);

  const usedFields = new Set(Object.values(mapping).filter(Boolean));

  const handleChange = (header: string, field: string | null) => {
    // Clear any existing mapping that was using this field
    if (field) {
      const updated = { ...mapping };
      for (const [h, f] of Object.entries(updated)) {
        if (f === field && h !== header) updated[h] = null;
      }
      updated[header] = field;
      setMapping(updated);
    } else {
      setMapping((m) => ({ ...m, [header]: null }));
    }
  };

  const mappedCount = Object.values(mapping).filter(Boolean).length;
  const unmappedCount = headers.length - mappedCount;

  return (
    <div className="flex flex-col gap-4">
      {unmappedCount > 0 ? (
        <div className="rounded-lg border border-yellow-200 bg-yellow-50 px-4 py-3 text-sm text-yellow-800">
          <strong>{unmappedCount}</strong> column{unmappedCount !== 1 ? "s" : ""} not recognized —
          assign them below or they will be ignored.{" "}
          <strong>{mappedCount}</strong> of {headers.length} mapped.
        </div>
      ) : (
        <div className="rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">
          All <strong>{headers.length}</strong> columns mapped successfully.
        </div>
      )}

      {/* Mapping table */}
      <div className="overflow-hidden rounded-lg border border-gray-200">
        <table className="min-w-full divide-y divide-gray-200 text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase">Your Column</th>
              <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase">Maps To</th>
              <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase">Sample Value</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100 bg-white">
            {headers.map((header) => {
              const sample = previewRows[0]?.[header] ?? "";
              const currentField = mapping[header];
              const isUnmapped = !currentField;
              return (
                <tr key={header} className={isUnmapped ? "bg-yellow-50" : ""}>
                  <td className="px-4 py-2 font-medium text-gray-800">
                    {header}
                    {isUnmapped && (
                      <span className="ml-2 inline-flex items-center rounded-full bg-yellow-100 px-1.5 py-0.5 text-xs font-medium text-yellow-700">
                        unassigned
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-2">
                    <select
                      className="rounded border border-gray-300 px-2 py-1 text-sm w-48"
                      value={currentField ?? ""}
                      onChange={(e) => handleChange(header, e.target.value || null)}
                    >
                      <option value="">— Skip —</option>
                      {JOB_FIELDS.map((f) => (
                        <option
                          key={f.value}
                          value={f.value}
                          disabled={usedFields.has(f.value) && currentField !== f.value}
                        >
                          {f.label}
                          {usedFields.has(f.value) && currentField !== f.value ? " (in use)" : ""}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="px-4 py-2 text-gray-500 max-w-xs truncate">{sample}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onCancel}>Back</Button>
        <Button loading={loading} onClick={() => onConfirm(mapping)}>
          Confirm Mapping & Match
        </Button>
      </div>
    </div>
  );
}
