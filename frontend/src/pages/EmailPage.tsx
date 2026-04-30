import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import type { EmailAccountResponse, CrawlLogResponse } from "../api/emails";
import { emailsApi } from "../api/emails";
import { Button } from "../components/ui/Button";
import { Input } from "../components/ui/Input";
import { Modal } from "../components/ui/Modal";
import { CrawlProgressBar } from "../components/email/CrawlProgressBar";
import { useUIStore } from "../store/uiStore";

// ── Provider badge ────────────────────────────────────────────────────────────

function ProviderBadge({ provider }: { provider: string }) {
  const label = provider === "gmail" ? "Gmail" : provider === "imap_generic" ? "IMAP" : provider;
  const cls =
    provider === "gmail"
      ? "bg-red-100 text-red-700"
      : "bg-gray-100 text-gray-600";
  return (
    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${cls}`}>
      {label}
    </span>
  );
}

// ── Status badge ──────────────────────────────────────────────────────────────

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    running: "bg-blue-100 text-blue-700",
    done: "bg-green-100 text-green-700",
    failed: "bg-red-100 text-red-700",
  };
  return (
    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${map[status] ?? "bg-gray-100 text-gray-600"}`}>
      {status}
    </span>
  );
}

// ── IMAP add modal ────────────────────────────────────────────────────────────

interface ImapFormState {
  email_address: string;
  imap_host: string;
  imap_port: string;
  app_password: string;
  initial_lookback_days: string;
}

function ImapModal({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient();
  const { addToast } = useUIStore();

  const [form, setForm] = useState<ImapFormState>({
    email_address: "",
    imap_host: "",
    imap_port: "993",
    app_password: "",
    initial_lookback_days: "90",
  });

  const set = (field: keyof ImapFormState, value: string) =>
    setForm((f) => ({ ...f, [field]: value }));

  const addMut = useMutation({
    mutationFn: () =>
      emailsApi.addImapAccount({
        email_address: form.email_address,
        imap_host: form.imap_host,
        imap_port: parseInt(form.imap_port, 10) || 993,
        app_password: form.app_password,
        initial_lookback_days: parseInt(form.initial_lookback_days, 10) || 90,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["email-accounts"] });
      addToast("IMAP account connected", "success");
      onClose();
    },
    onError: (e: Error) => addToast(e.message ?? "Failed to connect", "error"),
  });

  return (
    <Modal open onClose={onClose} title="Add IMAP Account">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          addMut.mutate();
        }}
        className="flex flex-col gap-4"
      >
        <Input
          label="Email address"
          type="email"
          value={form.email_address}
          onChange={(e) => set("email_address", e.target.value)}
          required
        />
        <div className="grid grid-cols-3 gap-3">
          <div className="col-span-2">
            <Input
              label="IMAP host"
              placeholder="imap.example.com"
              value={form.imap_host}
              onChange={(e) => set("imap_host", e.target.value)}
              required
            />
          </div>
          <Input
            label="Port"
            type="number"
            value={form.imap_port}
            onChange={(e) => set("imap_port", e.target.value)}
          />
        </div>
        <Input
          label="App password"
          type="password"
          value={form.app_password}
          onChange={(e) => set("app_password", e.target.value)}
          required
          placeholder="Not your regular password — use an app-specific password"
        />
        <Input
          label="Look-back days"
          type="number"
          value={form.initial_lookback_days}
          onChange={(e) => set("initial_lookback_days", e.target.value)}
        />
        <p className="text-xs text-gray-500">
          Credentials are stored encrypted (Fernet/AES-128) and never leave your server.
        </p>
        <div className="flex justify-end gap-2 pt-1">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={addMut.isPending}>Connect</Button>
        </div>
      </form>
    </Modal>
  );
}

// ── Account card ──────────────────────────────────────────────────────────────

function AccountCard({
  account,
  activeCrawlId,
  onCrawlDone,
}: {
  account: EmailAccountResponse;
  activeCrawlId: string | null;
  onCrawlDone: () => void;
}) {
  const qc = useQueryClient();
  const { addToast } = useUIStore();

  const [lookbackEdit, setLookbackEdit] = useState(false);
  const [lookbackVal, setLookbackVal] = useState(String(account.initial_lookback_days));

  const updateMut = useMutation({
    mutationFn: (patch: { initial_lookback_days?: number; is_active?: boolean }) =>
      emailsApi.updateSettings(account.id, patch),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["email-accounts"] }),
    onError: (e: Error) => addToast(e.message, "error"),
  });

  const deleteMut = useMutation({
    mutationFn: () => emailsApi.deleteAccount(account.id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["email-accounts"] });
      addToast("Account removed", "success");
    },
    onError: (e: Error) => addToast(e.message, "error"),
  });

  const crawlMut = useMutation({
    mutationFn: () => emailsApi.triggerCrawl(account.id),
    onError: (e: Error) => addToast(e.message, "error"),
  });

  const crawlLogId = crawlMut.data?.id ?? activeCrawlId;

  return (
    <div className="rounded-lg border border-gray-200 bg-white p-4 flex flex-col gap-4">
      {/* Header row */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-2">
            <span className="font-medium text-gray-900 text-sm">{account.email_address}</span>
            <ProviderBadge provider={account.provider} />
            {!account.is_active && (
              <span className="text-xs text-gray-400">(paused)</span>
            )}
          </div>
          <span className="text-xs text-gray-500">
            {account.last_crawl_at
              ? `Last crawled ${new Date(account.last_crawl_at).toLocaleString()}`
              : "Never crawled"}
          </span>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {/* Active toggle */}
          <button
            title={account.is_active ? "Pause crawling" : "Resume crawling"}
            onClick={() => updateMut.mutate({ is_active: !account.is_active })}
            className={`relative inline-flex h-5 w-9 cursor-pointer rounded-full transition-colors ${
              account.is_active ? "bg-indigo-600" : "bg-gray-200"
            }`}
          >
            <span
              className={`inline-block h-4 w-4 rounded-full bg-white shadow transform transition-transform mt-0.5 ${
                account.is_active ? "translate-x-4" : "translate-x-0.5"
              }`}
            />
          </button>

          <Button
            size="sm"
            onClick={() => crawlMut.mutate()}
            disabled={crawlMut.isPending || !!crawlLogId || !account.is_active}
            loading={crawlMut.isPending}
          >
            Crawl now
          </Button>

          <Button
            size="sm"
            variant="danger"
            onClick={() => {
              if (confirm(`Remove ${account.email_address}?`)) deleteMut.mutate();
            }}
            loading={deleteMut.isPending}
          >
            Remove
          </Button>
        </div>
      </div>

      {/* Look-back days setting */}
      <div className="flex items-center gap-2 text-sm text-gray-600">
        <span>Look-back:</span>
        {lookbackEdit ? (
          <>
            <input
              type="number"
              className="w-20 rounded border border-gray-300 px-2 py-0.5 text-sm"
              value={lookbackVal}
              onChange={(e) => setLookbackVal(e.target.value)}
            />
            <span>days</span>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => {
                updateMut.mutate({ initial_lookback_days: parseInt(lookbackVal, 10) || 90 });
                setLookbackEdit(false);
              }}
            >
              Save
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setLookbackEdit(false)}>Cancel</Button>
          </>
        ) : (
          <>
            <span className="font-medium">{account.initial_lookback_days} days</span>
            <button
              className="text-xs text-indigo-600 hover:underline"
              onClick={() => setLookbackEdit(true)}
            >
              edit
            </button>
          </>
        )}
      </div>

      {/* Active crawl progress */}
      {crawlLogId && (
        <div className="rounded-md bg-gray-50 p-3">
          <CrawlProgressBar
            logId={crawlLogId}
            onDone={() => {
              onCrawlDone();
              qc.invalidateQueries({ queryKey: ["email-accounts"] });
              qc.invalidateQueries({ queryKey: ["crawl-logs"] });
            }}
          />
        </div>
      )}
    </div>
  );
}

// ── Crawl log row ─────────────────────────────────────────────────────────────

function CrawlLogRow({ log }: { log: CrawlLogResponse }) {
  const started = new Date(log.started_at).toLocaleString();
  const duration =
    log.completed_at
      ? `${Math.round((new Date(log.completed_at).getTime() - new Date(log.started_at).getTime()) / 1000)}s`
      : "—";

  return (
    <tr className="hover:bg-gray-50">
      <td className="px-4 py-2 text-sm text-gray-700 whitespace-nowrap">{started}</td>
      <td className="px-4 py-2"><StatusBadge status={log.status} /></td>
      <td className="px-4 py-2 text-sm text-right text-gray-600">{log.emails_processed}</td>
      <td className="px-4 py-2 text-sm text-right text-blue-600 font-medium">{log.jobs_created}</td>
      <td className="px-4 py-2 text-sm text-right text-green-600 font-medium">{log.jobs_updated}</td>
      <td className="px-4 py-2 text-sm text-right text-gray-500">{duration}</td>
      {log.error_message && (
        <td className="px-4 py-2 text-xs text-red-600 max-w-xs truncate" title={log.error_message}>
          {log.error_message}
        </td>
      )}
    </tr>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export function EmailPage() {
  const { addToast } = useUIStore();
  const [searchParams] = useSearchParams();
  const [showImapModal, setShowImapModal] = useState(false);
  const [activeCrawlIds, setActiveCrawlIds] = useState<Record<string, string>>({});

  // Show success banner after OAuth redirect
  const justConnected = searchParams.get("connected") === "1";

  const accountsQ = useQuery({
    queryKey: ["email-accounts"],
    queryFn: emailsApi.listAccounts,
  });

  const logsQ = useQuery({
    queryKey: ["crawl-logs"],
    queryFn: emailsApi.listLogs,
  });

  const gmailAuthMut = useMutation({
    mutationFn: async () => {
      const { auth_url } = await emailsApi.getAuthUrl();
      window.location.href = auth_url;
    },
    onError: (e: Error) => addToast(e.message, "error"),
  });

  const accounts = accountsQ.data ?? [];
  const logs = logsQ.data ?? [];

  return (
    <div className="flex flex-col gap-8 p-6 max-w-4xl mx-auto">
      {/* Page header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-gray-900">Email Crawling</h1>
          <p className="mt-1 text-sm text-gray-500">
            Connect email accounts to automatically import job applications from your inbox.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            onClick={() => setShowImapModal(true)}
          >
            Add IMAP Account
          </Button>
          <Button
            onClick={() => gmailAuthMut.mutate()}
            loading={gmailAuthMut.isPending}
          >
            Connect Gmail
          </Button>
        </div>
      </div>

      {/* OAuth success banner */}
      {justConnected && (
        <div className="rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-700">
          Gmail account connected successfully. Click "Crawl now" to import your emails.
        </div>
      )}

      {/* Connected accounts */}
      <section className="flex flex-col gap-3">
        <h2 className="text-base font-medium text-gray-800">Connected accounts</h2>

        {accountsQ.isLoading && (
          <div className="text-sm text-gray-400">Loading…</div>
        )}

        {!accountsQ.isLoading && accounts.length === 0 && (
          <div className="rounded-lg border border-dashed border-gray-300 bg-gray-50 px-6 py-10 text-center">
            <p className="text-sm text-gray-500">No email accounts connected yet.</p>
            <p className="mt-1 text-xs text-gray-400">
              Connect Gmail with OAuth or add a custom IMAP account above.
            </p>
          </div>
        )}

        {accounts.map((account) => (
          <AccountCard
            key={account.id}
            account={account}
            activeCrawlId={activeCrawlIds[account.id] ?? null}
            onCrawlDone={() =>
              setActiveCrawlIds((prev) => {
                const next = { ...prev };
                delete next[account.id];
                return next;
              })
            }
          />
        ))}
      </section>

      {/* Crawl history */}
      {logs.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className="text-base font-medium text-gray-800">Crawl history</h2>
          <div className="overflow-x-auto rounded-lg border border-gray-200">
            <table className="min-w-full divide-y divide-gray-200 text-sm">
              <thead className="bg-gray-50">
                <tr>
                  {["Started", "Status", "Emails", "Created", "Updated", "Duration"].map((h) => (
                    <th
                      key={h}
                      className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase tracking-wide last:text-right"
                    >
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100 bg-white">
                {logs.map((log) => (
                  <CrawlLogRow key={log.id} log={log} />
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {showImapModal && <ImapModal onClose={() => setShowImapModal(false)} />}
    </div>
  );
}
