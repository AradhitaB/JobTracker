import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Contact, ContactCreate, OutreachStatus } from "../types/api";
import { contactsApi } from "../api/contacts";
import { useUIStore } from "../store/uiStore";
import { Button } from "../components/ui/Button";
import { Input } from "../components/ui/Input";
import { Modal } from "../components/ui/Modal";
import { OutreachBadge } from "../components/ui/Badge";

const OUTREACH_STATUSES: OutreachStatus[] = [
  "not_contacted", "messaged", "replied", "met", "referred",
];

function ContactForm({
  initial,
  onSubmit,
  onCancel,
  loading,
}: {
  initial?: Partial<Contact>;
  onSubmit: (data: ContactCreate) => Promise<void>;
  onCancel: () => void;
  loading?: boolean;
}) {
  const [form, setForm] = useState<ContactCreate>({
    name: initial?.name ?? "",
    email: initial?.email ?? "",
    phone: initial?.phone ?? "",
    title: initial?.title ?? "",
    linkedin_url: initial?.linkedin_url ?? "",
    outreach_status: initial?.outreach_status ?? "not_contacted",
    notes: initial?.notes ?? "",
  });

  const set = (field: keyof ContactCreate, value: unknown) =>
    setForm((f) => ({ ...f, [field]: value }));

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await onSubmit(form);
  };

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4">
      <Input label="Name *" value={form.name} onChange={(e) => set("name", e.target.value)} required />
      <div className="grid grid-cols-2 gap-3">
        <Input label="Email" type="email" value={form.email ?? ""} onChange={(e) => set("email", e.target.value)} />
        <Input label="Phone" value={form.phone ?? ""} onChange={(e) => set("phone", e.target.value)} />
      </div>
      <Input label="Title" value={form.title ?? ""} onChange={(e) => set("title", e.target.value)} />
      <Input label="LinkedIn URL" type="url" value={form.linkedin_url ?? ""} onChange={(e) => set("linkedin_url", e.target.value)} />

      <div className="flex flex-col gap-1">
        <label className="text-sm font-medium text-gray-700">Outreach Status</label>
        <select
          className="rounded-md border border-gray-300 px-3 py-2 text-sm"
          value={form.outreach_status}
          onChange={(e) => set("outreach_status", e.target.value as OutreachStatus)}
        >
          {OUTREACH_STATUSES.map((s) => (
            <option key={s} value={s}>{s.replace(/_/g, " ")}</option>
          ))}
        </select>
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

export function ContactsPage() {
  const [showModal, setShowModal] = useState(false);
  const [editing, setEditing] = useState<Contact | null>(null);

  const qc = useQueryClient();
  const { addToast } = useUIStore();

  const { data: contacts = [], isLoading } = useQuery({
    queryKey: ["contacts"],
    queryFn: contactsApi.list,
  });

  const createMut = useMutation({
    mutationFn: contactsApi.create,
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["contacts"] }); setShowModal(false); addToast("Contact added", "success"); },
    onError: () => addToast("Failed to add contact", "error"),
  });

  const updateMut = useMutation({
    mutationFn: ({ id, data }: { id: string; data: Partial<ContactCreate> }) =>
      contactsApi.update(id, data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["contacts"] }); setEditing(null); addToast("Contact updated", "success"); },
  });

  const deleteMut = useMutation({
    mutationFn: contactsApi.delete,
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["contacts"] }); addToast("Contact deleted", "info"); },
  });

  return (
    <div className="flex flex-col gap-4">
      <div className="flex justify-between items-center">
        <p className="text-sm text-gray-500">{contacts.length} contact{contacts.length !== 1 ? "s" : ""}</p>
        <Button size="sm" onClick={() => { setEditing(null); setShowModal(true); }}>+ Add Contact</Button>
      </div>

      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-gray-200 text-sm">
          <thead className="bg-gray-50">
            <tr>
              {["Name", "Title", "Email", "Status", ""].map((h) => (
                <th key={h} className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {isLoading ? (
              <tr><td colSpan={5} className="px-4 py-8 text-center text-gray-400">Loading…</td></tr>
            ) : contacts.length === 0 ? (
              <tr><td colSpan={5} className="px-4 py-8 text-center text-gray-400">No contacts yet.</td></tr>
            ) : contacts.map((c) => (
              <tr key={c.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 font-medium text-gray-900">{c.name}</td>
                <td className="px-4 py-3 text-gray-500">{c.title ?? "—"}</td>
                <td className="px-4 py-3 text-gray-500">{c.email ?? "—"}</td>
                <td className="px-4 py-3">
                  <OutreachBadge status={c.outreach_status} />
                </td>
                <td className="px-4 py-3 flex gap-2 justify-end">
                  <Button size="sm" variant="ghost" onClick={() => { setEditing(c); setShowModal(true); }}>Edit</Button>
                  <Button
                    size="sm" variant="danger"
                    loading={deleteMut.isPending}
                    onClick={() => { if (confirm("Delete contact?")) deleteMut.mutate(c.id); }}
                  >
                    Delete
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
        title={editing ? "Edit Contact" : "Add Contact"}
        size="md"
      >
        <ContactForm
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
