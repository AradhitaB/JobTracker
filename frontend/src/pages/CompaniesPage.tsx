import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Company, CompanyCreate } from "../types/api";
import { companiesApi } from "../api/companies";
import { h1bApi } from "../api/h1b";
import { useUIStore } from "../store/uiStore";
import { Button } from "../components/ui/Button";
import { Input } from "../components/ui/Input";
import { Modal } from "../components/ui/Modal";

function CompanyForm({
  initial,
  onSubmit,
  onCancel,
  loading,
}: {
  initial?: Partial<Company>;
  onSubmit: (data: CompanyCreate) => Promise<void>;
  onCancel: () => void;
  loading?: boolean;
}) {
  const [form, setForm] = useState<CompanyCreate>({
    name: initial?.name ?? "",
    industry: initial?.industry ?? "",
    website: initial?.website ?? "",
    notes: initial?.notes ?? "",
  });

  const set = (field: keyof CompanyCreate, value: string) =>
    setForm((f) => ({ ...f, [field]: value }));

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await onSubmit({
      ...form,
      industry: form.industry || null,
      website: form.website || null,
      notes: form.notes || null,
    });
  };

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4">
      <Input label="Name *" value={form.name} onChange={(e) => set("name", e.target.value)} required />
      <div className="grid grid-cols-2 gap-3">
        <Input label="Industry" value={form.industry ?? ""} onChange={(e) => set("industry", e.target.value)} />
        <Input label="Website" type="url" value={form.website ?? ""} onChange={(e) => set("website", e.target.value)} />
      </div>
      <div className="flex flex-col gap-1">
        <label className="text-sm font-medium text-gray-700">Notes</label>
        <textarea
          className="rounded-md border border-gray-300 px-3 py-2 text-sm"
          rows={2}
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

export function CompaniesPage() {
  const [showModal, setShowModal] = useState(false);
  const [editing, setEditing] = useState<Company | null>(null);
  const [refreshingId, setRefreshingId] = useState<string | null>(null);

  const qc = useQueryClient();
  const { addToast } = useUIStore();

  const handleRefreshH1B = async (company: Company) => {
    setRefreshingId(company.id);
    try {
      await h1bApi.refresh(company.id);
      qc.invalidateQueries({ queryKey: ["companies"] });
      addToast(`H1B data refreshed for ${company.name}`, "success");
    } catch {
      addToast(`Failed to refresh H1B for ${company.name}`, "error");
    } finally {
      setRefreshingId(null);
    }
  };

  const { data: companies = [], isLoading } = useQuery({
    queryKey: ["companies"],
    queryFn: companiesApi.list,
  });

  const createMut = useMutation({
    mutationFn: companiesApi.create,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["companies"] });
      setShowModal(false);
      addToast("Company added", "success");
    },
    onError: () => addToast("Failed to add company", "error"),
  });

  const updateMut = useMutation({
    mutationFn: ({ id, data }: { id: string; data: Partial<CompanyCreate> }) =>
      companiesApi.update(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["companies"] });
      setEditing(null);
      setShowModal(false);
      addToast("Company updated", "success");
    },
    onError: () => addToast("Failed to update company", "error"),
  });

  return (
    <div className="flex flex-col gap-4">
      <div className="flex justify-between items-center">
        <p className="text-sm text-gray-500">
          {companies.length} {companies.length !== 1 ? "companies" : "company"}
        </p>
        <Button size="sm" onClick={() => { setEditing(null); setShowModal(true); }}>
          + Add Company
        </Button>
      </div>

      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-gray-200 text-sm">
          <thead className="bg-gray-50">
            <tr>
              {["Name", "Industry", "Website", "H1B Status", "Petitions", "Approval Rate", ""].map((h) => (
                <th key={h} className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {isLoading ? (
              <tr><td colSpan={7} className="px-4 py-8 text-center text-gray-400">Loading…</td></tr>
            ) : companies.length === 0 ? (
              <tr><td colSpan={7} className="px-4 py-8 text-center text-gray-400">No companies yet.</td></tr>
            ) : companies.map((c) => (
              <tr key={c.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 font-medium text-gray-900">{c.name}</td>
                <td className="px-4 py-3 text-gray-500">{c.industry ?? "—"}</td>
                <td className="px-4 py-3 text-gray-500">
                  {c.website
                    ? <a href={c.website} target="_blank" rel="noreferrer" className="text-indigo-600 hover:underline truncate max-w-xs block">{c.website}</a>
                    : "—"}
                </td>
                <td className="px-4 py-3">
                  {c.h1b_status ? (
                    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${
                      c.h1b_status === "sponsors"
                        ? "bg-green-100 text-green-700"
                        : c.h1b_status === "does_not_sponsor"
                        ? "bg-red-100 text-red-700"
                        : "bg-gray-100 text-gray-600"
                    }`}>
                      {c.h1b_status === "sponsors" ? "Sponsors" : c.h1b_status === "does_not_sponsor" ? "No H1B" : "Unknown"}
                    </span>
                  ) : "—"}
                </td>
                <td className="px-4 py-3 text-gray-500 text-right tabular-nums">
                  {c.h1b_count != null ? c.h1b_count.toLocaleString() : "—"}
                </td>
                <td className="px-4 py-3 text-gray-500">
                  {c.h1b_approval_rate ?? "—"}
                </td>
                <td className="px-4 py-3 flex gap-2 justify-end">
                  <Button
                    size="sm" variant="ghost"
                    loading={refreshingId === c.id}
                    onClick={() => handleRefreshH1B(c)}
                    title="Refresh H1B data"
                  >
                    H1B
                  </Button>
                  <Button
                    size="sm" variant="ghost"
                    onClick={() => { setEditing(c); setShowModal(true); }}
                  >
                    Edit
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal
        open={showModal}
        onClose={() => { setShowModal(false); setEditing(null); }}
        title={editing ? "Edit Company" : "Add Company"}
        size="md"
      >
        <CompanyForm
          initial={editing ?? undefined}
          onSubmit={async (data) => {
            if (editing) await updateMut.mutateAsync({ id: editing.id, data });
            else await createMut.mutateAsync(data);
          }}
          onCancel={() => { setShowModal(false); setEditing(null); }}
          loading={createMut.isPending || updateMut.isPending}
        />
      </Modal>
    </div>
  );
}
