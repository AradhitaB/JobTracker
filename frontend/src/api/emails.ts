import client from "./client";

export interface EmailAccountResponse {
  id: string;
  email_address: string;
  provider: string;
  auth_type: string;
  is_active: boolean;
  last_crawl_at: string | null;
  initial_lookback_days: number;
  created_at: string;
}

export interface CrawlLogResponse {
  id: string;
  email_account_id: string;
  started_at: string;
  completed_at: string | null;
  status: "running" | "done" | "failed";
  emails_processed: number;
  jobs_created: number;
  jobs_updated: number;
  error_message: string | null;
}

export const emailsApi = {
  listAccounts: () =>
    client.get<EmailAccountResponse[]>("/email-accounts").then((r) => r.data),

  getAuthUrl: () =>
    client.get<{ auth_url: string }>("/email-accounts/gmail/auth-url").then((r) => r.data),

  deleteAccount: (id: string) =>
    client.delete(`/email-accounts/${id}`).then((r) => r.data),

  updateSettings: (id: string, patch: { initial_lookback_days?: number; is_active?: boolean }) =>
    client.patch<EmailAccountResponse>(`/email-accounts/${id}`, patch).then((r) => r.data),

  triggerCrawl: (accountId: string) =>
    client
      .post<CrawlLogResponse>("/crawl/trigger", null, { params: { account_id: accountId } })
      .then((r) => r.data),

  listLogs: () =>
    client.get<CrawlLogResponse[]>("/crawl/logs").then((r) => r.data),
};
