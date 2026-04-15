import type { Company, CompanyCreate } from "../types/api";
import client from "./client";

export const companiesApi = {
  list: () => client.get<Company[]>("/companies").then((r) => r.data),

  get: (id: string) => client.get<Company>(`/companies/${id}`).then((r) => r.data),

  create: (data: CompanyCreate) => client.post<Company>("/companies", data).then((r) => r.data),

  update: (id: string, data: Partial<CompanyCreate>) =>
    client.patch<Company>(`/companies/${id}`, data).then((r) => r.data),
};
