import client from "./client";

export interface ImportUploadResponse {
  batch_id: string;
  filename: string;
  file_type: string;
  row_count: number;
  headers: string[];
  suggested_mapping: Record<string, string | null>;
  preview_rows: Record<string, string>[];
}

export interface ImportRowResponse {
  id: string;
  row_index: number;
  raw_data: Record<string, string>;
  mapped_data: Record<string, string> | null;
  matched_job_id: string | null;
  match_score: number | null;
  status: "unmatched" | "matched" | "new" | "skipped";
}

export interface ImportRowsResponse {
  items: ImportRowResponse[];
  total: number;
  page: number;
  page_size: number;
}

export interface ImportApplyResponse {
  jobs_created: number;
  jobs_updated: number;
  rows_skipped: number;
}

export interface ImportBatchResponse {
  id: string;
  filename: string;
  file_type: string;
  row_count: number;
  matched_count: number;
  created_count: number;
  status: string;
  created_at: string;
}

export const importsApi = {
  upload: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return client
      .post<ImportUploadResponse>("/imports/upload", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },

  getBatch: (batchId: string) =>
    client.get<ImportBatchResponse>(`/imports/${batchId}`).then((r) => r.data),

  applyMapping: (batchId: string, mapping: Record<string, string | null>) =>
    client
      .post(`/imports/${batchId}/column-mapping`, { mapping })
      .then((r) => r.data),

  getRows: (batchId: string, page = 1, pageSize = 50) =>
    client
      .get<ImportRowsResponse>(`/imports/${batchId}/rows`, {
        params: { page, page_size: pageSize },
      })
      .then((r) => r.data),

  resolveRow: (batchId: string, rowId: string, action: string, jobId?: string) =>
    client
      .post<ImportRowResponse>(`/imports/${batchId}/rows/${rowId}/resolve`, {
        action,
        job_id: jobId ?? null,
      })
      .then((r) => r.data),

  apply: (batchId: string) =>
    client.post<ImportApplyResponse>(`/imports/${batchId}/apply`).then((r) => r.data),
};
