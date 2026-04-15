import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { importsApi, type ImportUploadResponse } from "../api/imports";
import { useUIStore } from "../store/uiStore";
import { FileDropZone } from "../components/import/FileDropZone";
import { ColumnMappingForm } from "../components/import/ColumnMappingForm";
import { MatchReviewTable } from "../components/import/MatchReviewTable";
import { Button } from "../components/ui/Button";

type Step = "upload" | "mapping" | "review" | "done";

export function ImportPage() {
  const [step, setStep] = useState<Step>("upload");
  const [uploadData, setUploadData] = useState<ImportUploadResponse | null>(null);
  const [result, setResult] = useState<{ created: number; updated: number; skipped: number } | null>(null);

  const { addToast } = useUIStore();
  const qc = useQueryClient();

  // Upload file
  const uploadMut = useMutation({
    mutationFn: importsApi.upload,
    onSuccess: (data) => {
      setUploadData(data);
      setStep("mapping");
    },
    onError: (err: any) => {
      addToast(err?.response?.data?.detail ?? "Upload failed", "error");
    },
  });

  // Apply column mapping
  const mappingMut = useMutation({
    mutationFn: ({ mapping }: { mapping: Record<string, string | null> }) =>
      importsApi.applyMapping(uploadData!.batch_id, mapping),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["import-rows", uploadData!.batch_id] });
      setStep("review");
    },
    onError: () => addToast("Failed to apply mapping", "error"),
  });

  // Apply (commit) batch
  const applyMut = useMutation({
    mutationFn: () => importsApi.apply(uploadData!.batch_id),
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      setResult({
        created: data.jobs_created,
        updated: data.jobs_updated,
        skipped: data.rows_skipped,
      });
      setStep("done");
      addToast(`Imported ${data.jobs_created + data.jobs_updated} jobs`, "success");
    },
    onError: () => addToast("Import failed", "error"),
  });

  // Fetch rows for review step
  const { data: rowsData } = useQuery({
    queryKey: ["import-rows", uploadData?.batch_id],
    queryFn: () => importsApi.getRows(uploadData!.batch_id, 1, 200),
    enabled: step === "review" && !!uploadData?.batch_id,
  });

  const reset = () => {
    setStep("upload");
    setUploadData(null);
    setResult(null);
  };

  // ── Step indicator ─────────────────────────────────────────────────────────
  const steps: Array<{ key: Step; label: string }> = [
    { key: "upload",  label: "1. Upload" },
    { key: "mapping", label: "2. Map Columns" },
    { key: "review",  label: "3. Review" },
    { key: "done",    label: "4. Done" },
  ];
  const currentIdx = steps.findIndex((s) => s.key === step);

  return (
    <div className="flex flex-col gap-6 max-w-4xl">
      {/* Step bar */}
      <div className="flex items-center gap-0">
        {steps.map((s, i) => (
          <div key={s.key} className="flex items-center">
            <div
              className={`flex items-center gap-2 rounded-full px-3 py-1 text-sm font-medium ${
                i < currentIdx
                  ? "text-indigo-600"
                  : i === currentIdx
                  ? "bg-indigo-600 text-white"
                  : "text-gray-400"
              }`}
            >
              {s.label}
            </div>
            {i < steps.length - 1 && (
              <div className={`h-0.5 w-8 mx-1 ${i < currentIdx ? "bg-indigo-400" : "bg-gray-200"}`} />
            )}
          </div>
        ))}
      </div>

      {/* ── Step 1: Upload ──────────────────────────────────────────────── */}
      {step === "upload" && (
        <FileDropZone
          onFile={(file) => uploadMut.mutate(file)}
          loading={uploadMut.isPending}
        />
      )}

      {/* ── Step 2: Column Mapping ──────────────────────────────────────── */}
      {step === "mapping" && uploadData && (
        <>
          <div className="rounded-lg border border-gray-200 bg-white px-5 py-3 text-sm text-gray-700">
            <span className="font-medium">{uploadData.filename}</span>
            <span className="text-gray-400 ml-2">· {uploadData.row_count} rows · {uploadData.headers.length} columns</span>
          </div>
          <ColumnMappingForm
            headers={uploadData.headers}
            suggestedMapping={uploadData.suggested_mapping}
            previewRows={uploadData.preview_rows}
            onConfirm={(mapping) => mappingMut.mutate({ mapping })}
            onCancel={reset}
            loading={mappingMut.isPending}
          />
        </>
      )}

      {/* ── Step 3: Review matches ──────────────────────────────────────── */}
      {step === "review" && uploadData && (
        <>
          <div className="rounded-lg border border-gray-200 bg-white px-5 py-3 text-sm text-gray-700">
            <span className="font-medium">{uploadData.filename}</span>
            <span className="text-gray-400 ml-2">· {uploadData.row_count} rows</span>
          </div>
          {rowsData ? (
            <MatchReviewTable
              batchId={uploadData.batch_id}
              rows={rowsData.items}
              onApply={() => applyMut.mutate()}
              applying={applyMut.isPending}
            />
          ) : (
            <p className="text-sm text-gray-400">Loading rows…</p>
          )}
        </>
      )}

      {/* ── Step 4: Done ────────────────────────────────────────────────── */}
      {step === "done" && result && (
        <div className="flex flex-col items-center gap-4 py-12 text-center">
          <div className="text-5xl">✅</div>
          <h2 className="text-xl font-semibold text-gray-900">Import complete</h2>
          <div className="flex gap-6 text-sm">
            <div>
              <p className="text-2xl font-bold text-blue-600">{result.created}</p>
              <p className="text-gray-500">new jobs added</p>
            </div>
            <div>
              <p className="text-2xl font-bold text-green-600">{result.updated}</p>
              <p className="text-gray-500">existing jobs updated</p>
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-400">{result.skipped}</p>
              <p className="text-gray-500">rows skipped</p>
            </div>
          </div>
          <Button onClick={reset} variant="secondary">Import Another File</Button>
        </div>
      )}
    </div>
  );
}
