import type { Job } from "../types/api";
import client from "./client";

export interface ScrapedJob {
  url: string;
  role: string | null;
  company_name: string | null;
  location: string | null;
  remote_type: string | null;
  job_description: string | null;
  comp_min: number | null;
  comp_max: number | null;
  comp_currency: string;
  level: string | null;
  job_posting_date: string | null;
  sponsorship_status: string | null;
  industry: string | null;
  scraper_used: string;
}

export interface ScrapeSaveRequest {
  scraped: ScrapedJob;
  company_id?: string | null;
  role?: string | null;
  location?: string | null;
  remote_type?: string | null;
  comp_min?: number | null;
  comp_max?: number | null;
  level?: string | null;
  notes?: string | null;
  phase?: string;
}

export const scraperApi = {
  scrape: (url: string) =>
    client.post<ScrapedJob>("/scraper/url", { url }).then((r) => r.data),

  save: (data: ScrapeSaveRequest) =>
    client.post<Job>("/scraper/url/save", data).then((r) => r.data),
};
