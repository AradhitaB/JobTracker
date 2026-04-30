export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface MeResponse {
  email: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export type RemoteType = "remote" | "hybrid" | "onsite";
export type Phase =
  | "saved"
  | "applied"
  | "recruiter_screen"
  | "phone_screen"
  | "technical_screen"
  | "onsite"
  | "offer"
  | "accepted"
  | "rejected"
  | "withdrawn"
  | "ghosted";

export type OutreachStatus =
  | "not_contacted"
  | "messaged"
  | "replied"
  | "met"
  | "referred";

export interface Job {
  id: string;
  user_id: string;
  company_id: string | null;
  role: string;
  industry: string | null;
  location: string | null;
  remote_type: RemoteType | null;
  website: string | null;
  job_posting_url: string | null;
  job_description: string | null;
  comp_min: number | null;
  comp_max: number | null;
  comp_currency: string;
  level: string | null;
  referral: string | null;
  sponsorship_status: string | null;
  application_date: string | null;
  job_posting_date: string | null;
  phase: Phase;
  phase_date: string | null;
  source: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface JobCreate {
  role: string;
  company_id?: string | null;
  industry?: string | null;
  location?: string | null;
  remote_type?: RemoteType | null;
  website?: string | null;
  job_posting_url?: string | null;
  job_description?: string | null;
  comp_min?: number | null;
  comp_max?: number | null;
  comp_currency?: string;
  level?: string | null;
  referral?: string | null;
  sponsorship_status?: string | null;
  application_date?: string | null;
  job_posting_date?: string | null;
  phase?: Phase;
  notes?: string | null;
}

export interface JobUpdate extends Partial<JobCreate> {}

export interface ApplicationEvent {
  id: string;
  job_id: string;
  event_type: string;
  from_phase: string | null;
  to_phase: string | null;
  notes: string | null;
  occurred_at: string;
}

export interface Company {
  id: string;
  name: string;
  industry: string | null;
  website: string | null;
  notes: string | null;
  h1b_status: string | null;
  h1b_count: number | null;
  h1b_approval_rate: string | null;
  h1b_last_scraped: string | null;
  created_at: string;
  updated_at: string;
}

export interface CompanyCreate {
  name: string;
  industry?: string | null;
  website?: string | null;
  notes?: string | null;
}

export interface Contact {
  id: string;
  user_id: string;
  company_id: string | null;
  name: string;
  email: string | null;
  phone: string | null;
  title: string | null;
  linkedin_url: string | null;
  outreach_status: OutreachStatus;
  last_contact_date: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface ContactCreate {
  name: string;
  company_id?: string | null;
  email?: string | null;
  phone?: string | null;
  title?: string | null;
  linkedin_url?: string | null;
  outreach_status?: OutreachStatus;
  last_contact_date?: string | null;
  notes?: string | null;
}

export interface H1BResponse {
  company_id: string;
  company_name: string;
  h1b_status: string | null;
  h1b_count: number | null;
  h1b_approval_rate: string | null;
  h1b_last_scraped: string | null;
  source: string; // "myvisajobs" | "h1bgrader" | "cache" | "error"
}
