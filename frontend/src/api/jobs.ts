import type { ApplicationEvent, Job, JobCreate, JobUpdate, PaginatedResponse } from "../types/api";
import client from "./client";

export interface JobFilters {
  phase?: string;
  search?: string;
  date_from?: string;
  date_to?: string;
  page?: number;
  page_size?: number;
}

export const jobsApi = {
  list: (filters: JobFilters = {}) =>
    client.get<PaginatedResponse<Job>>("/jobs", { params: filters }).then((r) => r.data),

  get: (id: string) => client.get<Job>(`/jobs/${id}`).then((r) => r.data),

  create: (data: JobCreate) => client.post<Job>("/jobs", data).then((r) => r.data),

  update: (id: string, data: JobUpdate) =>
    client.patch<Job>(`/jobs/${id}`, data).then((r) => r.data),

  delete: (id: string) => client.delete(`/jobs/${id}`),

  updatePhase: (id: string, phase: string, notes?: string) =>
    client.post<Job>(`/jobs/${id}/phase`, { phase, notes }).then((r) => r.data),

  getEvents: (id: string) =>
    client.get<ApplicationEvent[]>(`/jobs/${id}/events`).then((r) => r.data),
};
