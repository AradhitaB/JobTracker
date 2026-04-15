import type { Contact, ContactCreate, OutreachStatus } from "../types/api";
import client from "./client";

export const contactsApi = {
  list: () => client.get<Contact[]>("/contacts").then((r) => r.data),

  get: (id: string) => client.get<Contact>(`/contacts/${id}`).then((r) => r.data),

  create: (data: ContactCreate) => client.post<Contact>("/contacts", data).then((r) => r.data),

  update: (id: string, data: Partial<ContactCreate>) =>
    client.patch<Contact>(`/contacts/${id}`, data).then((r) => r.data),

  delete: (id: string) => client.delete(`/contacts/${id}`),

  updateOutreach: (id: string, status: OutreachStatus) =>
    client
      .patch<Contact>(`/contacts/${id}/outreach-status`, { outreach_status: status })
      .then((r) => r.data),
};
