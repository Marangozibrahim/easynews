export interface Article {
  id: number;
  title: string;
  url: string;
  feed: string;
  lang: string | null;
  status: string;
  content_source: string | null;
  published_at: string | null;
  fetched_at: string;
  category: string | null;
  summary: string | null;
  sentiment: string | null;
  entities: { name: string; type: string }[];
}

export interface SearchResult {
  id: number;
  title: string;
  url: string;
  feed: string;
  lang: string | null;
  category: string;
  summary: string;
  sentiment: string;
  published_at: string | null;
  similarity: number;
}

export interface TrendsResponse {
  days: number;
  categories: Record<string, number>;
  top_entities: { name: string; type: string; count: number }[];
}

export interface FeedHealth {
  id: number;
  name: string;
  url: string;
  lang: string;
  enabled: boolean;
  last_success_at: string | null;
  consecutive_failures: number;
  last_error: string | null;
}

export interface Metrics {
  articles_total: number;
  articles_by_status: Record<string, number>;
  feeds_total: number;
  llm: {
    calls: number;
    input_tokens: number;
    output_tokens: number;
    cost_usd_total: number;
    cost_usd_today: number;
    cache_hits: number;
    cache_hit_rate: number;
  };
  embeddings_total: number;
  dlq_unresolved: number;
}

export interface DlqEntry {
  id: number;
  task_name: string;
  payload: unknown;
  error: string;
  created_at: string;
}
