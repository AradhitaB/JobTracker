import client from "./client";

export interface MatchQuery {
  role: string;
  company_name?: string | null;
  location?: string | null;
  description?: string | null;
  top_k?: number;
}

export interface MatchResultItem {
  job_id: string;
  role: string;
  company_name: string | null;
  location: string | null;
  phase: string;
  fuzzy_score: number;
  semantic_score: number;
  final_score: number;
}

export interface MatchResponse {
  results: MatchResultItem[];
}

export const matchApi = {
  query: (params: MatchQuery) =>
    client.post<MatchResponse>("/match/query", params).then((r) => r.data),
};
