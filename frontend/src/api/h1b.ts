import type { H1BResponse } from "../types/api";
import client from "./client";

export const h1bApi = {
  refresh: (companyId: string) =>
    client
      .post<H1BResponse>(`/companies/${companyId}/h1b/refresh`)
      .then((r) => r.data),

  get: (companyId: string) =>
    client
      .get<H1BResponse>(`/companies/${companyId}/h1b`)
      .then((r) => r.data),
};
