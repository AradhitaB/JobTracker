import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
  type SortingState,
} from "@tanstack/react-table";
import type { Job, Phase } from "../types/api";
import { jobsApi, type JobFilters } from "../api/jobs";
import { useUIStore } from "../store/uiStore";
import { Button } from "../components/ui/Button";
import { Input } from "../components/ui/Input";
import { PhaseBadge } from "../components/ui/Badge";
import { Modal } from "../components/ui/Modal";
import { JobForm } from "../components/jobs/JobForm";
import { JobDetail } from "../components/jobs/JobDetail";
import { JobUrlInput } from "../components/jobs/JobUrlInput";

const PHASES: Array<{ value: string; label: string }> = [
  { value: "", label: "All Phases" },
  { value: "saved",            label: "Saved" },
  { value: "applied",          label: "Applied" },
  { value: "recruiter_screen", label: "Recruiter Screen" },
  { value: "phone_screen",     label: "Phone Screen" },
  { value: "technical_screen", label: "Technical Screen" },
  { value: "onsite",           label: "Onsite" },
  { value: "offer",            label: "Offer" },
  { value: "accepted",         label: "Accepted" },
  { value: "rejected",         label: "Rejected" },
  { value: "withdrawn",        label: "Withdrawn" },
  { value: "ghosted",          label: "Ghosted" },
];

const col = createColumnHelper<Job>();

const columns = [
  col.accessor("role", {
    header: "Role",
    cell: (info) => <span className="font-medium text-gray-900">{info.getValue()}</span>,
  }),
  col.accessor("phase", {
    header: "Phase",
    cell: (info) => <PhaseBadge phase={info.getValue() as Phase} />,
  }),
  col.accessor("location", {
    header: "Location",
    cell: (info) => info.getValue() ?? "—",
  }),
  col.accessor("comp_min", {
    header: "Comp",
    cell: (info) => {
      const row = info.row.original;
      if (row.comp_min && row.comp_max)
        return `$${(row.comp_min / 1000).toFixed(0)}k – $${(row.comp_max / 1000).toFixed(0)}k`;
      return "—";
    },
  }),
  col.accessor("application_date", {
    header: "Applied",
    cell: (info) => info.getValue() ?? "—",
  }),
  col.accessor("source", {
    header: "Source",
    cell: (info) => <span className="capitalize text-gray-500">{info.getValue()}</span>,
  }),
];

export function JobsPage() {
  const [filters, setFilters] = useState<JobFilters>({ page: 1, page_size: 50 });
  const [search, setSearch] = useState("");
  const [phase, setPhase] = useState("");
  const [sorting, setSorting] = useState<SortingState>([]);
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);
  const [showCreateModal, setShowCreateModal] = useState(false);

  const qc = useQueryClient();
  const { addToast } = useUIStore();

  const { data, isLoading } = useQuery({
    queryKey: ["jobs", filters],
    queryFn: () => jobsApi.list(filters),
  });

  const createMut = useMutation({
    mutationFn: jobsApi.create,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      setShowCreateModal(false);
      addToast("Job added", "success");
    },
    onError: () => addToast("Failed to add job", "error"),
  });

  const applyFilters = () => {
    setFilters((f) => ({ ...f, search: search || undefined, phase: phase || undefined, page: 1 }));
  };

  const table = useReactTable({
    data: data?.items ?? [],
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

  return (
    <div className="flex flex-col gap-4">
      {/* Toolbar */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Input
            placeholder="Search roles…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && applyFilters()}
            className="w-56"
          />
          <select
            className="rounded-md border border-gray-300 px-3 py-2 text-sm"
            value={phase}
            onChange={(e) => { setPhase(e.target.value); setFilters((f) => ({ ...f, phase: e.target.value || undefined, page: 1 })); }}
          >
            {PHASES.map((p) => (
              <option key={p.value} value={p.value}>{p.label}</option>
            ))}
          </select>
          <Button variant="secondary" size="sm" onClick={applyFilters}>Search</Button>
        </div>
        <Button size="sm" onClick={() => setShowCreateModal(true)}>+ Add Job</Button>
      </div>

      {/* URL import */}
      <JobUrlInput />

      {/* Stats bar */}
      {data && (
        <p className="text-sm text-gray-500">{data.total} job{data.total !== 1 ? "s" : ""}</p>
      )}

      {/* Table */}
      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-gray-200 text-sm">
          <thead className="bg-gray-50">
            {table.getHeaderGroups().map((hg) => (
              <tr key={hg.id}>
                {hg.headers.map((header) => (
                  <th
                    key={header.id}
                    className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wide cursor-pointer select-none"
                    onClick={header.column.getToggleSortingHandler()}
                  >
                    {flexRender(header.column.columnDef.header, header.getContext())}
                    {{ asc: " ↑", desc: " ↓" }[header.column.getIsSorted() as string] ?? ""}
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody className="divide-y divide-gray-100">
            {isLoading ? (
              <tr><td colSpan={columns.length} className="px-4 py-8 text-center text-gray-400">Loading…</td></tr>
            ) : table.getRowModel().rows.length === 0 ? (
              <tr><td colSpan={columns.length} className="px-4 py-8 text-center text-gray-400">No jobs yet. Add one!</td></tr>
            ) : (
              table.getRowModel().rows.map((row) => (
                <tr
                  key={row.id}
                  className="hover:bg-gray-50 cursor-pointer"
                  onClick={() => setSelectedJob(row.original)}
                >
                  {row.getVisibleCells().map((cell) => (
                    <td key={cell.id} className="px-4 py-3 text-gray-700">
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {data && data.total > filters.page_size! && (
        <div className="flex justify-center gap-2">
          <Button
            size="sm" variant="secondary"
            disabled={filters.page === 1}
            onClick={() => setFilters((f) => ({ ...f, page: (f.page ?? 1) - 1 }))}
          >
            Previous
          </Button>
          <span className="text-sm text-gray-500 self-center">Page {filters.page}</span>
          <Button
            size="sm" variant="secondary"
            disabled={(filters.page ?? 1) * filters.page_size! >= data.total}
            onClick={() => setFilters((f) => ({ ...f, page: (f.page ?? 1) + 1 }))}
          >
            Next
          </Button>
        </div>
      )}

      {/* Create modal */}
      <Modal open={showCreateModal} onClose={() => setShowCreateModal(false)} title="Add Job" size="lg">
        <JobForm
          onSubmit={async (data) => { await createMut.mutateAsync(data); }}
          onCancel={() => setShowCreateModal(false)}
          loading={createMut.isPending}
        />
      </Modal>

      {/* Detail drawer */}
      {selectedJob && (
        <>
          <div className="fixed inset-0 z-30 bg-black/20" onClick={() => setSelectedJob(null)} />
          <JobDetail job={selectedJob} onClose={() => setSelectedJob(null)} />
        </>
      )}
    </div>
  );
}
