import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ImportRowResponse } from "../../api/imports";
import { importsApi } from "../../api/imports";
import { useUIStore } from "../../store/uiStore";
import { Button } from "../ui/Button";

interface MatchReviewTableProps {
  batchId: string;
  rows: ImportRowResponse[];
  onApply: () => void;
  applying?: boolean;
}

const statusColors: Record<string, string> = {
  matched:   "bg-green-100 text-green-700",
  new:       "bg-blue-100 text-blue-700",
  unmatched: "bg-yellow-100 text-yellow-700",
  skipped:   "bg-gray-100 text-gray-500",
};

export function MatchReviewTable({ batchId, rows, onApply, applying }: MatchReviewTableProps) {
  const { addToast } = useUIStore();
  const qc = useQueryClient();

  const resolveMut = useMutation({
    mutationFn: ({ rowId, action, jobId }: { rowId: string; action: string; jobId?: string }) =>
      importsApi.resolveRow(batchId, rowId, action, jobId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["import-rows", batchId] }),
    onError: () => addToast("Failed to update row", "error"),
  });

  const newCount   = rows.filter((r) => r.status === "new").length;
  const matchCount = rows.filter((r) => r.status === "matched").length;
  const skipCount  = rows.filter((r) => r.status === "skipped").length;

  return (
    <div className="flex flex-col gap-4">
      {/* Summary */}
      <div className="flex gap-4 rounded-lg border border-gray-200 bg-white px-5 py-3 text-sm">
        <span className="text-blue-700 font-medium">{newCount} new jobs</span>
        <span className="text-green-700 font-medium">{matchCount} matched (updates)</span>
        <span className="text-gray-500">{skipCount} skipped</span>
      </div>

      {/* Table */}
      <div className="overflow-hidden rounded-lg border border-gray-200">
        <table className="min-w-full divide-y divide-gray-200 text-sm">
          <thead className="bg-gray-50">
            <tr>
              {["Role", "Company", "Location", "Match Score", "Status", "Action"].map((h) => (
                <th key={h} className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100 bg-white">
            {rows.map((row) => {
              const data = row.mapped_data ?? row.raw_data;
              const role = data?.role ?? "—";
              const company = data?.company_name ?? row.raw_data?.company ?? row.raw_data?.company_name ?? "—";
              const location = data?.location ?? "—";
              return (
                <tr key={row.id} className={row.status === "skipped" ? "opacity-50" : ""}>
                  <td className="px-4 py-2 font-medium text-gray-900 max-w-xs truncate">{role}</td>
                  <td className="px-4 py-2 text-gray-600 max-w-xs truncate">{company}</td>
                  <td className="px-4 py-2 text-gray-500">{location}</td>
                  <td className="px-4 py-2">
                    {row.match_score != null
                      ? <span className="text-xs text-gray-600">{Math.round(row.match_score * 100)}%</span>
                      : "—"}
                  </td>
                  <td className="px-4 py-2">
                    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${statusColors[row.status] ?? ""}`}>
                      {row.status}
                    </span>
                  </td>
                  <td className="px-4 py-2">
                    <div className="flex gap-1">
                      {row.status !== "new" && (
                        <button
                          className="text-xs text-blue-600 hover:underline"
                          onClick={() => resolveMut.mutate({ rowId: row.id, action: "new" })}
                        >
                          Add New
                        </button>
                      )}
                      {row.status !== "skipped" && (
                        <button
                          className="text-xs text-gray-400 hover:underline"
                          onClick={() => resolveMut.mutate({ rowId: row.id, action: "skip" })}
                        >
                          Skip
                        </button>
                      )}
                      {row.status === "skipped" && (
                        <button
                          className="text-xs text-gray-500 hover:underline"
                          onClick={() => resolveMut.mutate({ rowId: row.id, action: "new" })}
                        >
                          Undo
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="flex justify-end gap-2">
        <Button
          loading={applying}
          onClick={onApply}
          disabled={rows.every((r) => r.status === "skipped")}
        >
          Import {newCount + matchCount} Jobs
        </Button>
      </div>
    </div>
  );
}
