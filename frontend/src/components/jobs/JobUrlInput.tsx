import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { scraperApi, type ScrapedJob, type ScrapeSaveRequest } from "../../api/scraper";
import { useUIStore } from "../../store/uiStore";
import { Button } from "../ui/Button";
import { Input } from "../ui/Input";
import { ScrapedPreview } from "./ScrapedPreview";

export function JobUrlInput() {
  const [url, setUrl] = useState("");
  const [scraped, setScraped] = useState<ScrapedJob | null>(null);
  const [showPreview, setShowPreview] = useState(false);

  const { addToast } = useUIStore();
  const qc = useQueryClient();

  const scrapeMut = useMutation({
    mutationFn: scraperApi.scrape,
    onSuccess: (data) => {
      setScraped(data);
      setShowPreview(true);
    },
    onError: (err: any) => {
      const msg = err?.response?.data?.detail ?? "Could not scrape that URL. Try pasting the details manually.";
      addToast(msg, "error");
    },
  });

  const saveMut = useMutation({
    mutationFn: scraperApi.save,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      setShowPreview(false);
      setScraped(null);
      setUrl("");
      addToast("Job added from URL", "success");
    },
    onError: () => addToast("Failed to save job", "error"),
  });

  const handleScrape = () => {
    if (!url.trim()) return;
    scrapeMut.mutate(url.trim());
  };

  const handleSave = (req: ScrapeSaveRequest) => {
    saveMut.mutate(req);
  };

  return (
    <>
      <div className="flex gap-2">
        <Input
          placeholder="Paste job posting URL…"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleScrape()}
          className="flex-1"
        />
        <Button
          variant="secondary"
          size="md"
          loading={scrapeMut.isPending}
          onClick={handleScrape}
          disabled={!url.trim()}
        >
          Import URL
        </Button>
      </div>

      {showPreview && scraped && (
        <ScrapedPreview
          scraped={scraped}
          onSave={handleSave}
          onCancel={() => { setShowPreview(false); setScraped(null); }}
          saving={saveMut.isPending}
        />
      )}
    </>
  );
}
