export interface Hit {
  rank: number;
  document_id: number;
  path: string;
  text: string;
  highlights: [number, number][];
  score: number;
  vector_rank: number;
  vector_score: number;
  bm25_rank: number | null;
  bm25_score: number | null;
}

export interface SearchResponse {
  query: string;
  terms: string[];
  bm25_hits: number;
  vector: Hit[];
  hybrid: Hit[];
}

export interface Status {
  documents: number;
  chunks: number;
  model: string;
}

export interface SyncResult {
  added: number;
  updated: number;
  deleted: number;
  unchanged: number;
  errors: { path: string; message: string }[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  if (!res.ok) throw new Error(`APIエラー (HTTP ${res.status})`);
  return (await res.json()) as T;
}

export const getStatus = () => request<Status>("/api/status");
export const reindex = () => request<SyncResult>("/api/reindex", { method: "POST" });
export const getDocument = (id: number) =>
  request<{ path: string; content: string }>(`/api/documents/${id}`);
export const search = (q: string, limit: string, bm25_weight: string) =>
  request<SearchResponse>(`/api/search?${new URLSearchParams({ q, limit, bm25_weight })}`);
