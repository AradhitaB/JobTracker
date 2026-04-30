import { useEffect, useRef, useState } from "react";

interface ProgressEvent {
  type: "progress" | "done" | "error";
  emails_processed?: number;
  total?: number;
  jobs_created?: number;
  jobs_updated?: number;
  message?: string;
}

interface CrawlProgressBarProps {
  logId: string;
  onDone?: (result: { emails_processed: number; jobs_created: number; jobs_updated: number }) => void;
}

export function CrawlProgressBar({ logId, onDone }: CrawlProgressBarProps) {
  const [state, setState] = useState<ProgressEvent | null>(null);
  const esRef = useRef<EventSource | null>(null);

  useEffect(() => {
    const token = localStorage.getItem("access_token") ?? "";
    // We pass the token via query param since EventSource doesn't support headers
    const es = new EventSource(
      `/api/crawl/${logId}/progress?access_token=${encodeURIComponent(token)}`
    );
    esRef.current = es;

    es.onmessage = (e) => {
      try {
        const event: ProgressEvent = JSON.parse(e.data);
        setState(event);
        if (event.type === "done" || event.type === "error") {
          es.close();
          if (event.type === "done" && onDone) {
            onDone({
              emails_processed: event.emails_processed ?? 0,
              jobs_created: event.jobs_created ?? 0,
              jobs_updated: event.jobs_updated ?? 0,
            });
          }
        }
      } catch {
        // ignore parse errors
      }
    };

    es.onerror = () => es.close();

    return () => es.close();
  }, [logId]);

  if (!state) {
    return (
      <div className="flex items-center gap-2 text-sm text-gray-500">
        <div className="h-2 w-2 rounded-full bg-blue-400 animate-pulse" />
        Connecting…
      </div>
    );
  }

  if (state.type === "error") {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
        Crawl failed: {state.message}
      </div>
    );
  }

  const processed = state.emails_processed ?? 0;
  const total = state.total ?? processed;
  const pct = total > 0 ? Math.round((processed / total) * 100) : 0;
  const isDone = state.type === "done";

  return (
    <div className="flex flex-col gap-2">
      <div className="flex justify-between text-sm text-gray-600">
        <span>
          {isDone ? "Complete" : "Processing"} — {processed}
          {total > 0 ? `/${total}` : ""} emails
        </span>
        <span className="text-gray-400">{pct}%</span>
      </div>
      <div className="h-2 w-full rounded-full bg-gray-200">
        <div
          className={`h-2 rounded-full transition-all ${isDone ? "bg-green-500" : "bg-blue-500"}`}
          style={{ width: `${total > 0 ? pct : 100}%` }}
        />
      </div>
      {(state.jobs_created ?? 0) + (state.jobs_updated ?? 0) > 0 && (
        <div className="flex gap-4 text-xs text-gray-500">
          <span className="text-blue-600 font-medium">{state.jobs_created} new jobs</span>
          <span className="text-green-600 font-medium">{state.jobs_updated} jobs updated</span>
        </div>
      )}
    </div>
  );
}
